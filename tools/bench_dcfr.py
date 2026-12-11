"""Discounted CFR against the production rule on small games where exploitability is exact.

    .venv/bin/python tools/bench_dcfr.py [--seeds 3] [--out reports/bench_dcfr.json]

Variants: signed regret with the plain average (production) and discounted CFR at a few settings, each
scored on its own average (DCFR: batch t weighted by t^gamma) and on the plain visit-weighted average.
One work unit, so no lost updates. Same games and budgets as tools/bench_cfr.py, 200 batches; one batch
is one DCFR iteration, so Leduc is also run with 50 and 800 batches to see how much that choice matters.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bench_cfr import CHECKPOINTS, GAMES               # noqa: E402
from plo import smallgames                             # noqa: E402
from plo.solver import small_game                     # noqa: E402

VARIANTS = {
    "signed / plain (production)": None,
    "DCFR 1.5 / 0 / 2": (1.5, 0.0, 2.0),
    "DCFR 1.5 / 0.5 / 2": (1.5, 0.5, 2.0),
    "LCFR 1 / 1 / 1": (1.0, 1.0, 1.0),
}


def score(s, deals):
    out = {}
    for name, linear in (("plain", False), ("own", s.dcfr is not None)):
        s.linear = linear
        out[name] = smallgames.nash_conv(s.flat, smallgames.per_node(s.flat, s.average()), deals)
    return out


def bench(game, variant, seed, batches):
    make_flat, code, deals, budget = GAMES[game]
    s = small_game(make_flat(), code, seed=seed)
    s.dcfr = VARIANTS[variant]
    rows, t0 = [], time.time()
    for frac in CHECKPOINTS:
        while s.iterations < int(budget * frac):
            s.run(budget // batches, chunks=1)
        rows.append(dict(deals=s.iterations, batches=s.batches, seconds=time.time() - t0, **score(s, deals)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--out", default="reports/bench_dcfr.json")
    args = ap.parse_args()
    runs = [(g, v, 200) for g in GAMES for v in VARIANTS]
    runs += [("leduc2", v, b) for b in (50, 800) for v in ("signed / plain (production)", "DCFR 1.5 / 0 / 2")]
    results = []
    for game, variant, batches in runs:
        for seed in range(1, args.seeds + 1):
            rows = bench(game, variant, seed, batches)
            results.append(dict(game=game, variant=variant, batches=batches, seed=seed, rows=rows))
            last = rows[-1]
            print(f"{game:7s} {variant:28s} batches {batches:3d} seed {seed}: NashConv own {last['own']:.5f} "
                  f"plain {last['plain']:.5f}  {last['seconds']:.0f}s", flush=True)
    Path(args.out).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
