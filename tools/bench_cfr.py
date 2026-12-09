"""Benchmark solver variants on small games where exploitability is exact.

    .venv/bin/python tools/bench_cfr.py [--seeds 3] [--out reports/bench_cfr.json]

Variants: regret rule (regret matching+ vs signed regret) x averaging (visit-weighted at others' nodes
vs own-reach-weighted at the traveller's nodes) x threads (one work unit vs 24 in parallel).
Games: Kuhn (2 players), Kuhn (3 players), Leduc (2 players). Score: NashConv, the sum over players of
the exact best-response gain against the average strategy (plain and linear-weighted), in chips per hand.
Also reports the share of visit-count updates lost when work units share the tables.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plo import kernel, smallgames                     # noqa: E402
from plo.solver import small_game                     # noqa: E402

GAMES = {
    "kuhn2": (lambda: smallgames.kuhn_flat(2), kernel.KUHN, lambda: smallgames.kuhn_deals(2), 2_000_000),
    "kuhn3": (lambda: smallgames.kuhn_flat(3), kernel.KUHN, lambda: smallgames.kuhn_deals(3), 2_000_000),
    "leduc2": (smallgames.leduc_flat, kernel.LEDUC, smallgames.leduc_deals, 4_000_000),
}
VARIANTS = {
    "RM+ / visit avg (current)": kernel.RM_PLUS,
    "signed / visit avg": 0,
    "RM+ / own-reach avg": kernel.RM_PLUS | kernel.REACH_AVG,
    "signed / own-reach avg": kernel.REACH_AVG,
}
CHECKPOINTS = (0.05, 0.2, 1.0)        # fractions of the game's deal budget
BATCHES = 200                         # equal-size batches; linear weighting steps once per batch


def score(s, deals):
    out = {}
    for name, linear in (("plain", False), ("linear", True)):
        s.linear = linear
        out[name] = smallgames.nash_conv(s.flat, smallgames.per_node(s.flat, s.average()), deals)
    return out


def bench(game, variant, chunks, seed):
    make_flat, code, deals, budget = GAMES[game]
    s = small_game(make_flat(), code, seed=seed, opts=VARIANTS[variant] | kernel.COUNT)
    rows, done, t0 = [], 0, time.time()
    for frac in CHECKPOINTS:
        target = int(budget * frac)
        per_batch = max(chunks, budget // BATCHES)
        while done < target:
            s.run(per_batch, chunks=chunks)
            done = s.iterations
        lost = s.lost_updates()
        rows.append(dict(deals=done, lost_updates=float(lost), seconds=time.time() - t0, **score(s, deals)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--out", default="reports/bench_cfr.json")
    args = ap.parse_args()
    results = []
    for game in GAMES:
        for variant in VARIANTS:
            for chunks in (1, 24):
                for seed in range(1, args.seeds + 1):
                    rows = bench(game, variant, chunks, seed)
                    results.append(dict(game=game, variant=variant, threads=chunks, seed=seed, rows=rows))
                    last = rows[-1]
                    print(f"{game:7s} {variant:28s} units {chunks:2d} seed {seed}: NashConv plain {last['plain']:.5f} "
                          f"linear {last['linear']:.5f}  lost {100 * last['lost_updates']:.1f}%", flush=True)
    Path(args.out).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
