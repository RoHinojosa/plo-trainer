"""M1: exact heads-up flop subgames from Baseline v2 ranges, solved exactly and by the sampled engine.

    .venv/bin/python tools/m1_subgame.py [--hands 2000] [--deals 300000000] [--out reports/m1_subgame.json]

Per flop: BTN opens, SB folds, BB calls (pot 7.5, 26.5 behind); ranges sampled from data/baseline-v2;
7-card runout deck (42 boards). Steps:
1. Exact full-width DCFR until NashConv is under 0.1% of the pot (or the iteration cap).
2. The sampled engine (signed regret, plain average; and DCFR for comparison) for the same deals budget,
   scored by the exact best response at checkpoints.
3. Our sampled best-response check on the signed-regret result, against the exact best response and the
   exact value of the policy it found.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plo import postflop, solver, subgame        # noqa: E402
from plo.bestresponse import best_response      # noqa: E402
from plo.exact import Exact                     # noqa: E402

FLOPS = {"dry rainbow": ("Ks 7d 2c", 1), "connected two-tone": ("Jh Th 8c", 2), "monotone": ("9s 6s 3s", 3)}
CHECKPOINTS = (10_000_000, 30_000_000, 100_000_000, 300_000_000, 1_000_000_000)


def policy_table(s, avg, pol, seat):
    table = avg.copy()
    f = s.flat
    for node in np.flatnonzero(f.node_player == seat):
        a, n = f.node_first[node], f.node_nact[node]
        cols = np.flatnonzero(pol[node] >= 0)
        table[a:a + n, cols] = 0.0
        table[a + pol[node, cols], cols] = 1.0
    return table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hands", type=int, default=2000)
    ap.add_argument("--deals", type=int, default=300_000_000)
    ap.add_argument("--max-iterations", type=int, default=1500)
    ap.add_argument("--br-deals", type=int, default=40_000_000)
    ap.add_argument("--out", default="reports/m1_subgame.json")
    args = ap.parse_args()
    bb, btn, _ = subgame.btn_vs_bb_ranges()
    out = Path(args.out)
    results = json.loads(out.read_text()) if out.exists() else []        # flops already done are kept, not rerun
    for name, (flop, seed) in FLOPS.items():
        if any(r["name"] == name for r in results):
            continue
        t0 = time.time()
        sub = subgame.make(flop, [bb, btn], 7.5, (3.5, 3.5), 30.0, size=args.hands, seed=seed)
        f = sub.tree()
        row = dict(name=name, flop=flop, runout=[int(c) for c in sub.runout], hands=[int(x) for x in (sub.weights > 0).sum(1)],
                   tree=postflop.size(f), pot=sub.pot)
        print(f"{name} {flop}: hands {row['hands']}, tree {row['tree']}", flush=True)
        x = Exact(f, sub)
        curve = []
        while x.iterations < args.max_iterations:
            x.run(50)
            nc, gains = x.nash_conv()
            curve.append(dict(iterations=x.iterations, nash_conv=nc, pct_pot=100 * nc / sub.pot,
                              seconds=time.time() - t0))
            print(f"  exact {x.iterations} iterations: NashConv {nc:.5f} bb = {100 * nc / sub.pot:.3f}% of pot "
                  f"({time.time() - t0:.0f}s)", flush=True)
            if nc < 0.001 * sub.pot:
                break
        row["exact"] = dict(curve=curve, value=[x.value(p, x.strat) for p in (0, 1)])
        for rule in ("signed", "dcfr"):
            s = solver.subgame(sub, seed=10 + seed)
            if rule == "dcfr":
                s.dcfr, s.linear = (1.5, 0.0, 2.0), True
            pts, t1 = [], time.time()
            for target in [c for c in CHECKPOINTS if c <= args.deals]:
                while s.iterations < target:
                    s.run(2_000_000)
                run_s = time.time() - t1
                avg = s.average()
                nc, gains = x.nash_conv(avg)
                pts.append(dict(deals=s.iterations, nash_conv=nc, pct_pot=100 * nc / sub.pot, gains=gains,
                                value0=x.value(0, avg), solve_seconds=run_s))
                print(f"  sampled {rule} {s.iterations:,} deals: NashConv {100 * nc / sub.pot:.3f}% of pot, "
                      f"value BB {pts[-1]['value0']:.4f} (exact {row['exact']['value'][0]:.4f}), "
                      f"{s.iterations / run_s:,.0f} deals/s", flush=True)
            row[f"sampled_{rule}"] = pts
            if rule == "signed":
                avg = s.average()
                exact_gain = x.nash_conv(avg)[1]
                checks = []
                for seat in (0, 1):
                    pol, r = best_response(s, seat, args.br_deals, args.br_deals, eps=0.3, avg=avg)
                    found = x.value(seat, policy_table(s, avg, pol, seat)) - x.value(seat, avg)
                    checks.append(dict(seat=seat, held_out=r["held_out"], in_sample=r["in_sample"]["gain"],
                                       exact_best_response=100 * exact_gain[seat], exact_policy_gain=100 * found,
                                       priced=r["coverage"]["priced_decision_share"]))
                    print(f"  check seat {seat}: held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} "
                          f"bb/100; exact gain of that policy {100 * found:.2f}; exact best response "
                          f"{100 * exact_gain[seat]:.2f}", flush=True)
                row["check"] = checks
        results.append(row)
        out.write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
