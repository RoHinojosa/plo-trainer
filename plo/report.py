"""Read a solved checkpoint: opening and 3-bet percentages by seat.

    .venv/bin/python -m plo.report data/run-30-s1
"""
import sys

import numpy as np

from plo import config, solver
from plo.hands import classes


def action_shares(flat, avg, weights, path):
    """Share of hands that fold / call (or limp) / raise at the node reached by `path` (class-weighted)."""
    node = flat.paths[path]
    first, n = flat.node_first[node], flat.node_nact[node]
    share = {"fold": 0.0, "call": 0.0, "raise": 0.0}
    for j in range(n):
        label = flat.labels[first + j]
        key = "fold" if label == "fold" else "raise" if label.startswith(("raise", "all-in")) else "call"
        share[key] += float((avg[first + j] * weights).sum() / weights.sum())
    return share


def first_in(s, seats, linear):
    """First-in raise / limp % per seat and HJ's 3-bet % vs a UTG open, averaging only the nodes needed (cheap
    enough to log during a solve). `linear`: the batch-weighted average instead of the plain one."""
    flat, weights = s.flat, classes()[1].astype(np.float64)
    table = s.strat_lin if linear else s.strat

    def shares(path):
        node = flat.paths[path]
        a, n = flat.node_first[node], flat.node_nact[node]
        block = np.zeros((a + n, flat.n_columns))
        total = table[a:a + n].sum(axis=0)
        block[a:a + n] = np.where(total > 0, table[a:a + n] / np.where(total > 0, total, 1.0), 1.0 / n)
        return action_shares(flat, block, weights, path)

    out = {}
    for i, seat in enumerate(seats[:-1]):
        sh = shares(("fold",) * i)
        out[seat] = [round(100 * sh["raise"], 2), round(100 * sh["call"], 2)]
    open_label = next(l for l in flat.labels[:4] if l.startswith("raise"))
    out["HJ 3-bet vs UTG"] = round(100 * shares((open_label,))["raise"], 2)
    return out


def tables(s, seats):
    avg, weights = s.average(), classes()[1].astype(np.float64)
    open_label = next(l for l in s.flat.labels[:4] if l.startswith("raise"))
    rfi = {seat: action_shares(s.flat, avg, weights, ("fold",) * i)
           for i, seat in enumerate(seats[:-1])}
    vs_open = {}
    for o in range(len(seats) - 1):
        for d in range(o + 1, len(seats)):
            path = ("fold",) * o + (open_label,) + ("fold",) * (d - o - 1)
            if path in s.flat.paths:
                vs_open[(seats[o], seats[d])] = action_shares(s.flat, avg, weights, path)
    return rfi, vs_open


def main(folder):
    cfg = config.load()
    s = solver.preflop(cfg)
    meta = s.load(folder)
    flop = meta.get("provenance", {}).get("flop_value", {}).get("version", "v0")
    print(f"{folder}: {meta['iterations']:,} deals, seed {meta['seed']}, solver {meta['version']}, flop value {flop}")
    rfi, vs_open = tables(s, cfg.seats)
    print("\nFirst in (everyone folded to the seat): raise %, limp %")
    for seat, sh in rfi.items():
        print(f"  {seat:4s} raise {sh['raise']*100:5.1f}  limp {sh['call']*100:5.1f}")
    print("\n3-bet % when a seat faces the first raise with only folds in between")
    for (o, d), sh in vs_open.items():
        print(f"  {d:4s} vs {o:4s} open: 3-bet {sh['raise']*100:5.1f}  call {sh['call']*100:5.1f}  fold {sh['fold']*100:5.1f}")


if __name__ == "__main__":
    main(sys.argv[1])
