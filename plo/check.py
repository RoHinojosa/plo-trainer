"""The Phase 2 checks on two finished runs with different seeds.

    .venv/bin/python -m plo.check data/run-a data/run-b
"""
import sys

from plo import config, report, solver

AGREE_POINTS = 1.0


def main(folder_a, folder_b):
    cfg = config.load()
    results = []
    for folder in (folder_a, folder_b):
        s = solver.preflop(cfg)
        meta = s.load(folder)
        print(f"{folder}: {meta['iterations']:,} deals, seed {meta['seed']}")
        results.append(report.tables(s, cfg.seats)[0])
    a, b = results
    ok = True
    print(f"\n{'seat':5s} {'raise A/B':>14s} {'raise+limp A/B':>16s}   difference (points)")
    for seat in a:
        ra, rb = a[seat]["raise"] * 100, b[seat]["raise"] * 100
        va, vb = ra + a[seat]["call"] * 100, rb + b[seat]["call"] * 100
        agree = abs(ra - rb) <= AGREE_POINTS and abs(va - vb) <= AGREE_POINTS
        ok &= agree
        print(f"{seat:5s} {ra:6.1f}/{rb:5.1f} {va:8.1f}/{vb:6.1f}   {abs(ra - rb):4.1f} {abs(va - vb):4.1f}  "
              f"{'ok' if agree else 'MORE THAN 1 POINT APART'}")
    print(f"\nTwo seeds agree within {AGREE_POINTS:g} point on every seat: {'PASS' if ok else 'FAIL'}")
    seats = list(a)[:-1]                                  # UTG .. BTN; the small blind faces one player only
    widening = all(a[x]["raise"] < a[y]["raise"] and b[x]["raise"] < b[y]["raise"]
                   for x, y in zip(seats, seats[1:]))
    print(f"Raising range widens from {seats[0]} to {seats[-1]} in both runs: {'PASS' if widening else 'FAIL'}")
    return ok and widening


if __name__ == "__main__":
    sys.exit(0 if main(*sys.argv[1:3]) else 1)
