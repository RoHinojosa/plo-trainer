"""M5 planning: measured inputs for the end-to-end solve (POSTFLOP_PLAN.md, M5).

    .venv/bin/python tools/m5_budget.py reach [--deals 2000000]   # Baseline v2: reach of every flop line
    .venv/bin/python tools/m5_budget.py speed [--deals 1000000]   # time each kept line's grouped tree

`reach`: deals are sampled (with card removal) and the preflop tree is walked with Baseline v2's average
strategy. For every flop with betting left it records
  - reach: the share of deals that end there;
  - visits per seat: the chance that seat's training walk passes through it (everyone else's probabilities
    multiplied, the seat's own left out). In external sampling the traveller tries every action of its
    own, so this is how often that seat's tables in the line are updated, per deal.
Kept lines: heads-up and 3-way lines, largest reach first, until they hold 99% of that reach (as in
POSTFLOP_PLAN.md section 0). Each kept line's postflop tree is built and counted exactly.

`speed`: each kept line's tree is run alone in the line solver (hands dealt uniformly, groups and board
memory as locked for M5) and timed: the cost of one seat's walk through that line.

Results go to reports/m5_budget.json.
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
from plo import config, postflop, solver, tables    # noqa: E402
from plo.hands import class_table                   # noqa: E402

OUT = Path("reports/m5_budget.json")
FOLDER = Path("data/baseline-v2")
FLOP_CLASSES, TURN_CLASSES, RIVER_CLASSES = 128, 16, 16     # locked for M5 (owner, 2026-12-12)
CELL_BYTES = 12                                              # regret float32 + plain average float64


def record(key, value):
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    data[key] = value
    OUT.write_text(json.dumps(data, indent=1))


@njit
def _walk(node, r, cls, player, first, nact, child, kind, live, avg, R, CF, ch):
    p = player[node]
    off = first[node]
    keep = r[p]
    for j in range(nact[node]):
        s = avg[off + j, cls[p]]
        r[p] = keep * s
        zeros = 0
        for q in range(r.shape[0]):
            if r[q] == 0.0:
                zeros += 1
        if zeros < 2:                       # with two players at zero, nothing below can be reached or visited
            c = child[off + j]
            if c >= 0:
                _walk(c, r, cls, player, first, nact, child, kind, live, avg, R, CF, ch)
            else:
                t = -c - 1
                if kind[t] == 2:
                    tot = 1.0
                    for q in range(r.shape[0]):
                        tot *= r[q]
                    R[ch, t] += tot
                    for q in range(r.shape[0]):
                        if live[t, q] == 1:
                            o = 1.0
                            for x in range(r.shape[0]):
                                if x != q:
                                    o *= r[x]
                            CF[ch, t, q] += o
    r[p] = keep


@njit(parallel=True)
def _reach(n, player, first, nact, child, kind, live, avg, ctab, chunks, iters, seed, R, CF):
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
            _walk(0, r, cls, player, first, nact, child, kind, live, avg, R, CF, ch)


def preflop_tables():
    cfg = config.load()
    s = solver.preflop(cfg)
    s.strat = np.load(FOLDER / "strat.npy")          # only the plain average is needed
    avg = s.average()
    s.strat = s.strat_lin = s.regret = None
    return cfg, s.flat, avg


def lines(cfg, f):
    """Every flop with betting left: terminal id, seats still in (in order of play after the flop), pot,
    amount each put in."""
    n = len(cfg.seats)
    rank = [(s - (n - 2)) % n for s in range(n)]     # SB first after the flop, BTN last
    out = []
    for t in np.flatnonzero(f.term_kind == 2):
        seats = sorted(np.flatnonzero(f.term_live[t] == 1).tolist(), key=lambda s: rank[s])
        out.append(dict(term=int(t), seats=seats, names=[cfg.seats[s] for s in seats],
                        pot=float(f.term_pot[t]), invested=[float(f.term_inv[t][s]) for s in seats]))
    return out


def tree_size(line, stack):
    k = len(line["seats"])
    menu = postflop.HEADS_UP if k == 2 else postflop.MULTIWAY
    return postflop.size(postflop.flat(line["pot"], line["invested"], stack, 1, **menu))


def reach(args):
    cfg, f, avg = preflop_tables()
    n = len(cfg.seats)
    ctab = class_table()
    chunks = 96
    per = max(1, args.deals // chunks)
    R = np.zeros((chunks, len(f.term_kind)))
    CF = np.zeros((chunks, len(f.term_kind), n))
    t0 = time.time()
    _reach(n, f.node_player, f.node_first, f.node_nact, f.act_child, f.term_kind, f.term_live, avg, ctab,
           chunks, per, 2026, R, CF)
    deals = per * chunks
    R, CF = R.sum(0) / deals, CF.sum(0) / deals
    print(f"{deals:,} deals walked in {time.time() - t0:.0f}s", flush=True)
    rows = lines(cfg, f)
    for row in rows:
        row["reach"] = float(R[row["term"]])
        row["visits"] = [float(CF[row["term"], s]) for s in row["seats"]]
    rows.sort(key=lambda r: -r["reach"])
    small = [r for r in rows if len(r["seats"]) <= 3]
    total = sum(r["reach"] for r in small)
    acc, kept = 0.0, []
    for r in small:
        if acc >= 0.99 * total:
            break
        acc += r["reach"]
        kept.append(r)
    actions = np.zeros(3, np.int64)
    for r in kept:
        r["tree"] = tree_size(r, cfg.stack_bb)
        actions += r["tree"]["actions"]
    cells = int(actions[0]) * FLOP_CLASSES + int(actions[1]) * TURN_CLASSES + int(actions[2]) * RIVER_CLASSES
    summary = dict(
        deals=deals, flop_reach=float(R.sum()),
        reach_by_players={str(k): float(sum(r["reach"] for r in rows if len(r["seats"]) == k)) for k in range(2, 7)},
        kept=len(kept), kept_reach=float(acc), other_lines=len(rows) - len(kept),
        other_reach=float(R.sum() - acc), kept_actions=actions.tolist(),
        postflop_gb=cells * tables.B * CELL_BYTES / 1e9,
        preflop_gb=f.n_actions * f.n_columns * CELL_BYTES / 1e9,
        walks_per_deal=float(sum(sum(r["visits"]) for r in kept)),
        walks_per_deal_all_lines=float(sum(sum(r["visits"]) for r in rows)))
    print(json.dumps(summary, indent=1), flush=True)
    for i, r in enumerate(kept[:15]):
        print(f"{i + 1:3d} {'/'.join(r['names']):14s} pot {r['pot']:5.1f} reach {100 * r['reach']:5.2f}% visits "
              + " ".join(f"{100 * v:5.1f}%" for v in r["visits"]) + f"  actions {r['tree']['actions']}")
    record("reach", dict(summary=summary, kept=kept, other=[r for r in rows if r not in kept]))


def speed(args):
    import m3b
    data = json.loads(OUT.read_text())
    kept = data["reach"]["kept"]
    flop, turn = tables.load("flop"), tables.load("turn")
    memory = m3b.line_memory("c128", "t16", "hand", len(flop[0]))
    cfg = config.load()
    seen, rows = {}, []
    for i, r in enumerate(kept):
        key = (len(r["seats"]), r["pot"], tuple(r["invested"]))
        if key not in seen:
            k = len(r["seats"])
            s = solver.line(np.ones((k, 16432)), flop, turn, seed=3, pot=r["pot"], invested=tuple(r["invested"]),
                            stack=cfg.stack_bb, memory=memory)
            s.run(200_000)                            # compile and warm up
            t0 = time.time()
            s.run(args.deals)
            dt = time.time() - t0
            seen[key] = dict(deals_per_s=args.deals / dt, walk_us=1e6 * dt / (args.deals * k))
            del s
            print(f"{'/'.join(r['names']):14s} pot {r['pot']:5.1f}: {seen[key]['deals_per_s']:,.0f} deals/s, "
                  f"{seen[key]['walk_us']:.2f} us per seat walk", flush=True)
        rows.append(dict(term=r["term"], **seen[key]))
    walk_s = sum(sum(r["visits"]) * row["walk_us"] * 1e-6 for r, row in zip(kept, rows))
    record("speed", dict(deals=args.deals, lines=rows, postflop_seconds_per_deal=walk_s))
    print(f"postflop walk time per full-game deal: {1e6 * walk_s:.2f} us", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["reach", "speed"])
    ap.add_argument("--deals", type=int, default=None)
    args = ap.parse_args()
    if args.deals is None:
        args.deals = {"reach": 2_000_000, "speed": 1_000_000}[args.step]
    {"reach": reach, "speed": speed}[args.step](args)


if __name__ == "__main__":
    main()
