"""Runs the kernel on a flat tree, keeps the tables, saves and resumes checkpoints."""
import json
import time
from pathlib import Path

import numpy as np

from plo import kernel
from plo.config import Config
from plo.flat import Flat, flatten
from plo.hands import class_table
from plo import realization
from plo.tree import build

VERSION = "v0"
CHUNKS = 96            # work units per batch; the thread pool picks them up


class Solver:
    def __init__(self, flat: Flat, game, val, seed=1, opts=0):
        self.flat, self.game, self.val, self.seed = flat, game, val, seed
        self.opts = opts                          # 0 = signed regret (production); kernel.RM_PLUS / REACH_AVG / COUNT bits
        self.vis = np.zeros(1, np.int32)          # shared visit counts, only with kernel.COUNT
        self.tally = np.zeros(1)                  # private visit counts per chunk, only with kernel.COUNT
        self.counted = np.zeros(2)                # running totals with kernel.COUNT: (shared table, private counts)
        # Dense trees keep (actions, columns) tables; trees with street-sized nodes keep one-dimensional
        # ones (plo/flat.py). The kernel sees both flat.
        shape = (flat.n_actions, flat.n_columns) if flat.dense else (flat.n_cells,)
        self.regret = np.zeros(shape, np.float32)
        # The averages grow past 10^5 per cell on long solves, where float32 drops small additions; float64
        # costs about 1% speed (measured 2026-12-10). Regret stays float32: its updates are large.
        self.strat = np.zeros(shape, np.float64)
        # Same average, later batches weighted more (batch number). Not kept with kernel.NO_LIN (M5, owner).
        self.strat_lin = np.zeros(1) if opts & kernel.NO_LIN else np.zeros(shape, np.float64)   # untouched pages stay free
        self.n_lines = int(flat.node_line.max()) + 1
        self.line_visits = np.zeros((max(self.n_lines, 1), flat.n_players))   # walks into each kept line, per seat
        self.linear = False                       # which average() returns: plain visit-weighted (production) or linear
        # Discounted CFR (alpha, beta, gamma), or None. After batch t, positive regrets are scaled by
        # t^alpha / (t^alpha + 1) and negative ones by t^beta / (t^beta + 1); the linear average weights
        # batch t by t^gamma instead of t. One batch counts as one iteration.
        self.dcfr = None
        self.iterations = 0                       # deals completed (each deal walks once per player)
        self.rivers = 0                           # deals that worked out a river group (game LINE)
        self.batches = 0
        self.ctab = kernel.card_data(class_table()) if game == kernel.OMAHA else kernel.card_data()

    def run(self, deals, chunks=CHUNKS):
        per = max(1, deals // chunks)
        base = self.seed * 1_000_000 + self.batches * 1_000
        if self.opts & kernel.COUNT:
            self.vis = np.zeros(self.flat.n_node_cells, np.int32)
            self.tally = np.zeros(chunks)
        t = float(self.batches + 1)
        w = t ** self.dcfr[2] if self.dcfr else t
        lvis = np.zeros((chunks,) + self.line_visits.shape)
        self.rivers += kernel.run(self.game, self.flat.n_players, self.flat.tree_arrays(), self.val,
                                  self.regret.reshape(-1), self.strat.reshape(-1), self.strat_lin.reshape(-1), w,
                                  self.opts, self.vis, self.tally, self.ctab, chunks, per, base, lvis)
        self.line_visits += lvis.sum(axis=0)
        self.iterations += per * chunks
        self.batches += 1
        if self.dcfr:
            a, b = t ** self.dcfr[0], t ** self.dcfr[1]
            kernel.discount(self.regret.reshape(-1), a / (a + 1.0), b / (b + 1.0))
        if self.opts & kernel.COUNT:
            self.counted += (self.vis.sum(dtype=np.int64), self.tally.sum())

    def lost_updates(self):
        """Share of visit-count updates lost to threads writing the same cell at once (needs kernel.COUNT)."""
        return 1.0 - self.counted[0] / self.counted[1] if self.counted[1] else 0.0

    def average(self, dtype=np.float64):
        """Average strategy, same shape as the tables; columns never visited stay uniform."""
        if not self.flat.dense:
            f = self.flat
            out = np.empty(self.strat.shape, dtype)
            for node in range(len(f.node_nact)):
                block = f.block(self.strat, node)
                total = block.sum(axis=0)
                seen = total > 0
                o = f.block(out, node)
                o[:, seen] = block[:, seen] / total[seen]
                o[:, ~seen] = 1.0 / f.node_nact[node]
            return out
        out = np.zeros_like(self.strat)
        for node in range(len(self.flat.node_nact)):
            a, n = self.flat.node_first[node], self.flat.node_nact[node]
            block = (self.strat_lin if self.linear else self.strat)[a:a + n]
            total = block.sum(axis=0)
            seen = total > 0
            out[a:a + n, seen] = block[:, seen] / total[seen]
            out[a:a + n, ~seen] = 1.0 / n
        return out

    def save(self, folder, settings, provenance=None):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "regret.npy", self.regret)
        np.save(folder / "strat.npy", self.strat)
        if not self.opts & kernel.NO_LIN:
            np.save(folder / "strat_lin.npy", self.strat_lin)
        if self.n_lines:
            np.save(folder / "line_visits.npy", self.line_visits)
        if self.game == kernel.OMAHA:
            np.save(folder / "flop_factor.npy", self.val[4])    # the realization factors this solution was solved with
        meta = dict(version=VERSION, iterations=self.iterations, batches=self.batches,
                    seed=self.seed, opts=int(self.opts), average="linear" if self.linear else "plain",
                    dcfr=list(self.dcfr) if self.dcfr else None, settings=settings)
        if provenance:
            meta["provenance"] = provenance
        (folder / "meta.json").write_text(json.dumps(meta, indent=1))

    def load(self, folder):
        folder = Path(folder)
        self.regret = np.load(folder / "regret.npy")
        self.strat = np.load(folder / "strat.npy").astype(np.float64, copy=False)    # older folders: float32
        meta = json.loads((folder / "meta.json").read_text())
        self.opts = meta.get("opts", kernel.RM_PLUS)
        lin = folder / "strat_lin.npy"
        self.strat_lin = (np.load(lin).astype(np.float64, copy=False) if lin.exists()
                          else np.zeros(1) if self.opts & kernel.NO_LIN else np.zeros_like(self.strat))
        if (folder / "line_visits.npy").exists():
            self.line_visits = np.load(folder / "line_visits.npy")
        self.linear = meta["average"] == "linear" if "average" in meta else lin.exists()    # older folders: as saved then
        self.iterations, self.batches = meta["iterations"], meta["batches"]
        self.dcfr = tuple(meta["dcfr"]) if meta.get("dcfr") else None
        if self.game == kernel.OMAHA:
            self.val = self.val[:4] + (folder_factor(folder),)
        return meta


def folder_factor(folder):
    """The realization factors a solution folder was solved with, whatever config.toml says now."""
    folder = Path(folder)
    if (folder / "flop_factor.npy").exists():
        return np.load(folder / "flop_factor.npy")
    oop, ip = json.loads((folder / "meta.json").read_text())["settings"]["realization"]    # older folders: v0
    return realization.factors(oop, ip)


def preflop(cfg: Config, seed=1, boards_per_deal=4) -> Solver:
    n = len(cfg.seats)
    flat = flatten(build(cfg), n, 16432)
    return Solver(flat, kernel.OMAHA, preflop_val(cfg, flat, boards_per_deal), seed)


def preflop_val(cfg: Config, flat, boards_per_deal=4):
    """Terminal settings of the preflop game: boards per deal, stack, the flop value's realization factors."""
    n = len(cfg.seats)
    if cfg.realization is None:
        raise SystemExit(f"config.toml has no [realization.{int(cfg.stack_bb)}] table for this depth")
    # The flop value fades by the stack left behind (stack - money in) for the player being scored. That is
    # only right if everyone still in at the flop has put in the same amount; unequal stacks would need
    # the effective stack, the same for every player.
    for t in np.flatnonzero(flat.term_kind == 2):
        inv = flat.term_inv[t][flat.term_live[t] == 1]
        if not np.allclose(inv, inv[0]):
            raise SystemExit(f"flop reached with unequal amounts put in ({inv}); the flop value needs the effective stack")
    rank = np.array([(s - (n - 2)) % n for s in range(n)], np.int64)    # SB first after the flop, BTN last
    return (boards_per_deal, float(cfg.stack_bb), float(cfg.spr_reference), rank,
            realization.factors(*cfg.realization))


def joint(cfg: Config, kept, flop=None, turn=None, memory=None, seed=1, opts=kernel.NO_LIN, widths=None) -> Solver:
    """Preflop with the kept lines' postflop trees attached (M5, plo/joint.py). `kept`: {preflop terminal index:
    line number}. `flop`, `turn`: (tables.Boards, group table) pairs as tables.load gives them; `memory`: board
    memory as for line(). `widths` (tests only): columns per betting round instead of those of the memory.
    The second average is not kept unless `opts` leaves out kernel.NO_LIN."""
    from plo import joint as joint_tree, tables, texture
    n = len(cfg.seats)
    if widths is None:
        fc = int(np.max(memory[0])) + 1 if len(memory[0]) else 1
        tc = int(np.max(memory[1])) + 1 if len(memory[1]) else 1
        rc = texture.river_classes(int(memory[2][0]), tc)
        widths = (16432, texture.GROUPS * fc, texture.GROUPS * tc, texture.GROUPS * rc)
    flat = joint_tree.flatten(build(cfg), n, kept, float(cfg.stack_bb), widths)
    s = Solver(flat, kernel.JOINT, preflop_val(cfg, flat), seed, opts)
    line = tables.line_data(np.ones((n, 16432)), flop, turn) if flop is not None else None
    s.ctab = kernel.card_data(class_table(), line=line, memory=memory)
    return s


def subgame(sub, seed=1, maps=None, **menu) -> Solver:
    """The sampled engine on a heads-up postflop subgame (plo/subgame.py); same tables as plo/exact.py.
    `maps`: optional grouped strategies, see kernel.card_data."""
    flat = sub.tree(**menu)
    val = (1, 0.0, 1.0, np.zeros(2, np.int64), np.ones((2, 1)))     # one board per deal: the real one
    s = Solver(flat, kernel.SUBGAME, val, seed)
    s.ctab = sub.card_data(maps)
    return s


def line(ranges, flop, turn, seed=1, pot=7.5, invested=(3.5, 3.5), stack=30.0, memory=None, **menu) -> Solver:
    """The sampled engine on one heads-up postflop line over every flop, with hand groups (POSTFLOP_PLAN.md M3).
    `ranges` (n, 16432): the chance each hand class is in the range of each player, in order of play after
    the flop (player 0 first); n = len(invested). `flop`, `turn`: (tables.Boards, group table) pairs, as tables.load gives them. `memory`:
    optional board memory (M3b), see kernel.card_data and plo/texture.py."""
    from plo import postflop, tables, texture
    classes = 1
    if memory is not None:
        fc = int(np.max(memory[0])) + 1 if len(memory[0]) else 1
        tc = int(np.max(memory[1])) + 1 if len(memory[1]) else 1
        classes = max(fc, tc, texture.river_classes(int(memory[2][0]), tc))
    n = len(invested)
    flat = postflop.flat(pot, list(invested), stack, tables.B * classes,
                         **(menu or (postflop.HEADS_UP if n == 2 else postflop.MULTIWAY)))
    val = (1, 0.0, 1.0, np.zeros(n, np.int64), np.ones((2, 1)))
    s = Solver(flat, kernel.LINE, val, seed)
    s.ctab = kernel.card_data(class_table(), line=tables.line_data(ranges, flop, turn), memory=memory)
    return s


def small_game(flat, game, seed=1, opts=0) -> Solver:
    val = (1, 0.0, 1.0, np.zeros(2, np.int64), np.ones((2, flat.n_columns)))
    return Solver(flat, game, val, seed, opts)


def solve_for(solver, seconds, deals_per_batch, log=print):
    """Run batches until the time is up. Returns when done; callers save checkpoints."""
    start = time.time()
    while time.time() - start < seconds:
        t0 = time.time()
        solver.run(deals_per_batch)
        log(f"batch {solver.batches}: {solver.iterations:,} deals, {deals_per_batch / (time.time() - t0):,.0f} deals/s")


MIN_VISITS = 30


def deviation_gain(s: Solver, seat, train_deals=20_000_000, eval_deals=20_000_000, chunks=CHUNKS):
    """How much `seat` gains per hand (bb) by switching, at every spot it has seen often enough, to the
    action that looked best against everyone else's average strategy. The switch is chosen on one set of
    deals and scored on fresh ones, so this is an honest lower bound on the most the seat could gain.
    Returns (gain in bb/100, standard error in bb/100)."""
    flat = s.flat
    avg = s.average().reshape(-1)
    qsum = np.zeros_like(avg)
    qcnt = np.zeros(flat.n_node_cells, np.int32)
    pol = np.full(flat.n_node_cells, -1, np.int8)
    out = np.zeros((chunks, 2))
    tree = flat.tree_arrays()
    per = max(1, train_deals // chunks)
    base = (s.seed + 500) * 1_000_000
    kernel.run_dev(s.game, flat.n_players, tree, s.val, avg, s.ctab, seat, chunks, per, base, 0,
                   qsum, qcnt, pol, out)
    for node in np.flatnonzero(flat.node_player == seat):
        n_seen = flat.cells(qcnt, node)
        q = flat.block(qsum, node) / np.maximum(n_seen, 1)
        base_value = (flat.block(avg, node) * q).sum(axis=0)
        best = q.argmax(axis=0)
        better = (n_seen >= MIN_VISITS) & (q.max(axis=0) > base_value)
        flat.cells(pol, node)[better] = best[better]
    per = max(1, eval_deals // chunks)
    kernel.run_dev(s.game, flat.n_players, tree, s.val, avg, s.ctab, seat, chunks, per, base + 7_000, 1,
                   qsum, qcnt, pol, out)
    total = per * chunks
    mean = out[:, 0].sum() / total
    var = out[:, 1].sum() / total - mean ** 2
    return mean * 100, (var / total) ** 0.5 * 100
