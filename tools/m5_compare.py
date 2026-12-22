"""M5 trial against Baseline v2: preflop frequencies and where hands end (reports/m5_plan.md, step C).

    .venv/bin/python tools/m5_compare.py [--trial data/m5-trial] [--deals 2000000]

Three preflop strategies are compared, all as their plain average:
  - the trial (preflop with the 112 kept lines played out after the flop);
  - Baseline v2 at its saved 302M-deal checkpoint (the same deal count as the trial);
  - Baseline v2 at 1.8B deals (the published baseline).
For each: first-in raise and limp shares by seat, the answers to a first raise, and, from 2M sampled deals
walked with the strategy, where hands end (everyone folds, all-in preflop, flop by number of players, kept
lines against the others). Results are added to reports/m5_compare.json; the baselines are measured once.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from numba import njit, prange

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import config, joint, solver, texture    # noqa: E402
from plo.hands import class_table, classes         # noqa: E402
from plo.report import action_shares               # noqa: E402
from plo.tree import build                         # noqa: E402
import m5                                          # noqa: E402

OUT = Path("reports/m5_compare.json")
BASELINE = Path("data/baseline-v2")
CHECKPOINT = BASELINE / "checkpoints" / "0000301995168"


def normalize(flat, strat):
    """Plain average of a dense (actions, columns) table; unvisited columns uniform."""
    out = np.empty(strat.shape)
    for node in range(len(flat.node_nact)):
        a, n = flat.node_first[node], flat.node_nact[node]
        block = strat[a:a + n]
        total = block.sum(axis=0)
        seen = total > 0
        out[a:a + n, seen] = block[:, seen] / total[seen]
        out[a:a + n, ~seen] = 1.0 / n
    return out


def dense_preflop(folder):
    cfg = config.load()
    flat = solver.preflop(cfg).flat
    return cfg, flat, normalize(flat, np.load(Path(folder) / "strat.npy", mmap_mode="r"))


def trial_preflop(folder):
    """The trial's preflop average as a dense table over the plain preflop tree (nodes matched by path)."""
    cfg = config.load()
    pre = solver.preflop(cfg).flat
    kept, _ = m5.kept_lines()
    widths = (16432, texture.GROUPS * 128, texture.GROUPS * 16, texture.GROUPS * 16)
    jf = joint.flatten(build(cfg), len(cfg.seats), kept, float(cfg.stack_bb), widths)
    strat = np.load(Path(folder) / "strat.npy", mmap_mode="r")
    dense = np.empty((pre.n_actions, pre.n_columns))
    for path, node in pre.paths.items():
        q = jf.paths[path]
        assert jf.node_use2[q] == 0 and jf.node_nact[q] == pre.node_nact[node]
        a = pre.node_first[node]
        dense[a:a + pre.node_nact[node]] = jf.block(strat, q)
    return cfg, pre, normalize(pre, dense)


@njit
def _walk(node, r, cls, player, first, nact, child, avg, R, ch):
    p = player[node]
    off = first[node]
    keep = r[p]
    for j in range(nact[node]):
        r[p] = keep * avg[off + j, cls[p]]
        tot = 1.0
        for q in range(r.shape[0]):
            tot *= r[q]
        if tot > 0.0:
            c = child[off + j]
            if c >= 0:
                _walk(c, r, cls, player, first, nact, child, avg, R, ch)
            else:
                R[ch, -c - 1] += tot
    r[p] = keep


@njit(parallel=True)
def _reach(n, player, first, nact, child, avg, ctab, chunks, iters, seed, R):
    for ch in prange(chunks):
        np.random.seed(seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        tmp = np.zeros(4, np.int64)
        r = np.ones(n)
        for _ in range(iters):
            for i in range(4 * n):
                j = i + np.random.randint(52 - i)
                deck[i], deck[j] = deck[j], deck[i]
            for p in range(n):
                for q in range(4):
                    tmp[q] = deck[4 * p + q]
                tmp.sort()
                cls[p] = ctab[((tmp[0] * 52 + tmp[1]) * 52 + tmp[2]) * 52 + tmp[3]]
            for q in range(n):
                r[q] = 1.0
            _walk(0, r, cls, player, first, nact, child, avg, R, ch)


def endings(flat, avg, deals, kept_terms):
    chunks = 96
    per = max(1, deals // chunks)
    R = np.zeros((chunks, len(flat.term_kind)))
    _reach(flat.n_players, flat.node_player, flat.node_first, flat.node_nact, flat.act_child, avg, class_table(),
           chunks, per, 2026, R)
    R = R.sum(0) / (per * chunks)
    live = flat.term_live.sum(axis=1)
    flop = flat.term_kind == 2
    kept = np.zeros(len(R), bool)
    kept[list(kept_terms)] = True
    out = dict(folds=float(R[flat.term_kind == 0].sum()), all_in=float(R[flat.term_kind == 1].sum()),
               flop=float(R[flop].sum()), heads_up=float(R[flop & (live == 2)].sum()),
               three_way=float(R[flop & (live == 3)].sum()), four_plus=float(R[flop & (live >= 4)].sum()),
               kept_lines=float(R[kept].sum()), other_lines=float(R[flop & ~kept].sum()))
    return out, R


def frequencies(flat, avg, seats):
    w = classes()[1].astype(np.float64)
    open_label = next(l for l in flat.labels[:4] if l.startswith("raise"))
    rfi = {seat: action_shares(flat, avg, w, ("fold",) * i) for i, seat in enumerate(seats[:-1])}
    vs_open = {}
    for o in range(len(seats) - 1):
        for d in range(o + 1, len(seats)):
            path = ("fold",) * o + (open_label,) + ("fold",) * (d - o - 1)
            if path in flat.paths:
                vs_open[f"{seats[d]} vs {seats[o]}"] = action_shares(flat, avg, w, path)
    return dict(first_in=rfi, vs_open=vs_open)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trial", default="data/m5-trial")
    ap.add_argument("--deals", type=int, default=2_000_000)
    args = ap.parse_args()
    kept_terms, kept = m5.kept_lines()
    meta = json.loads((Path(args.trial) / "meta.json").read_text())
    sources = [(f"trial, {meta['iterations'] / 1e6:.0f}M deals", lambda: trial_preflop(args.trial)),
               ("Baseline v2, 302M deals", lambda: dense_preflop(CHECKPOINT)),
               ("Baseline v2, 1.8B deals", lambda: dense_preflop(BASELINE))]
    result = json.loads(OUT.read_text()) if OUT.exists() else {}    # earlier trial checkpoints are kept
    for name, load in sources:
        if name.startswith("Baseline") and name in result:
            continue                                                  # the baselines do not change
        t0 = time.time()
        cfg, flat, avg = load()
        freq = frequencies(flat, avg, cfg.seats)
        ends, R = endings(flat, avg, args.deals, kept_terms)
        top = [dict(line="/".join(r["names"]), pot=r["pot"], reach=float(R[r["term"]])) for r in kept[:15]]
        others = sorted(((float(R[t]), t, path, node) for t, path, node in joint.flop_endings(build(cfg))
                         if t not in kept_terms), reverse=True)[:12]
        other_top = [dict(seats=[cfg.seats[s] for s in joint.order_after_flop(node.live, len(cfg.seats))],
                          pot=node.pot, reach=r, preflop=" / ".join(path)) for r, t, path, node in others]
        result[name] = dict(endings=ends, top_lines=top, other_top=other_top, **freq)
        for o in other_top[:6]:
            print(f"  outside kept: {'/'.join(o['seats']):22s} pot {o['pot']:5.1f} reach {100 * o['reach']:.2f}%  "
                  f"({o['preflop']})", flush=True)
        print(f"{name} ({time.time() - t0:.0f}s): " + ", ".join(f"{k} {100 * v:.1f}%" for k, v in ends.items()),
              flush=True)
        print("  first in, raise / limp: " + ", ".join(
            f"{s} {100 * v['raise']:.1f}/{100 * v['call']:.1f}" for s, v in freq["first_in"].items()), flush=True)
        del avg
        OUT.write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
