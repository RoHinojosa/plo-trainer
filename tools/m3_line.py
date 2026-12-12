"""M3: one heads-up line at scale (POSTFLOP_PLAN.md). BTN opens, SB folds, BB calls (pot 7.5, 26.5 behind),
every flop, 256 hand groups per street (flop and turn from the tables, river worked out during play), ranges
frozen from Baseline v2.

    .venv/bin/python tools/m3_line.py solve --deals N [--folder data/m3-btn-bb]   # resumable
    .venv/bin/python tools/m3_line.py check [--deals 40000000]                    # best response per seat
    .venv/bin/python tools/m3_line.py m1                                          # exact score in the M1 games

Results are added to reports/m3_line.json.
"""
import argparse
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plo import groups, kernel, solver, subgame, tables      # noqa: E402
from plo.bestresponse import best_response                   # noqa: E402
from plo.exact import Exact                                  # noqa: E402

OUT = Path("reports/m3_line.json")
BATCH = 20_000_000
M1_FLOPS = {"dry rainbow": ("Ks 7d 2c", 1), "connected two-tone": ("Jh Th 8c", 2), "monotone": ("9s 6s 3s", 3)}


def peak_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6


def record(key, value):
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    data[key] = value
    OUT.write_text(json.dumps(data, indent=1))


def make(seed=1):
    bb, btn, open_label = subgame.btn_vs_bb_ranges()
    t0 = time.time()
    flop, turn = tables.load("flop"), tables.load("turn")
    print(f"tables loaded in {time.time() - t0:.0f}s, peak memory {peak_gb():.1f} GB", flush=True)
    return solver.line(np.stack([bb, btn]), flop, turn, seed=seed), flop, turn, open_label


def solve(args):
    s, _, _, open_label = make()
    folder = Path(args.folder)
    if (folder / "meta.json").exists():
        s.load(folder)
        print(f"resumed at {s.iterations:,} deals", flush=True)
    log = []
    while s.iterations < args.deals - solver.CHUNKS:              # batches are rounded down to whole chunks
        t0, r0, d0 = time.time(), s.rivers, s.iterations
        s.run(min(BATCH, args.deals - s.iterations))
        dt, d = time.time() - t0, s.iterations - d0
        row = dict(deals=s.iterations, deals_per_s=d / dt, river_share=(s.rivers - r0) / d, peak_gb=peak_gb())
        log.append(row)
        print(f"{s.iterations:,} deals: {row['deals_per_s']:,.0f} deals/s, river group needed on "
              f"{100 * row['river_share']:.1f}% of deals, peak memory {row['peak_gb']:.1f} GB", flush=True)
        s.save(folder, dict(line=f"BTN {open_label}, SB fold, BB call", pot=7.5, stack=30.0, groups=tables.B,
                            river="64 strength x 4 blockers", ranges="data/baseline-v2"))
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    record("solve", data.get("solve", []) + log)


def check(args):
    s, _, _, _ = make()
    s.load(args.folder)
    avg = s.average()
    rows = []
    for seat, name in ((0, "BB"), (1, "BTN")):
        t0 = time.time()
        _, r = best_response(s, seat, args.deals, args.deals, eps=0.3, avg=avg)
        rows.append(dict(seat=name, held_out=r["held_out"], in_sample=r["in_sample"]["gain"],
                         priced=r["coverage"]["priced_decision_share"], seconds=time.time() - t0, peak_gb=peak_gb()))
        print(f"{name}: held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} bb/100, in-sample "
              f"{r['in_sample']['gain']:.2f}, priced {100 * r['coverage']['priced_decision_share']:.0f}%", flush=True)
    record("check", dict(deals=s.iterations, check_deals=args.deals, seats=rows))


def m1(args):
    """Play the line's grouped strategy in the M1 games (7-card runout deck, sampled ranges) and score it
    with the exact best response there."""
    s, (fb, ft), (tb, tt), _ = make()
    s.load(args.folder)
    avg = s.average()
    bb, btn, _ = subgame.btn_vs_bb_ranges()
    rows = []
    for name, (flop_str, seed) in M1_FLOPS.items():
        sub = subgame.make(flop_str, [bb, btn], 7.5, (3.5, 3.5), 30.0, size=2000, seed=seed)
        x = Exact(sub.tree(), sub)
        H, f = sub.size, x.f
        g = []
        for p in (0, 1):
            hands = sub.hands[p]
            cid, idx = fb.place(sub.flop, hands)
            flop_g = ft[cid, idx][None]
            turn_g = []
            for t in range(subgame.TURNS):
                cid, idx = tb.place(np.append(sub.flop, sub.runout[t]), hands)
                turn_g.append(tt[cid, idx])
            river_g = []
            for b in range(subgame.BOARDS):
                out = np.empty(H, np.int64)
                groups.river_play(sub.board(b), hands, out, np.zeros((52, 52), np.int64))
                river_g.append(out)
            g.append([flop_g, np.stack(turn_g), np.stack(river_g)])
        table = np.zeros((f.n_actions, f.n_columns))
        for node in range(len(f.node_nact)):
            a, n, q, rnd = f.node_first[node], f.node_nact[node], f.node_player[node], x.round[node]
            gk = g[q][rnd]                                         # (K, H) group of each hand per chance state
            x._view(table, node)[...] = avg[a:a + n][:, gk]
        nc, gains = x.nash_conv(table)
        rows.append(dict(name=name, flop=flop_str, pct_pot=100 * nc / sub.pot, gains=gains,
                         value0=x.value(0, table)))
        print(f"{name} {flop_str}: exact best response wins {100 * nc / sub.pot:.2f}% of pot "
              f"(BB {100 * gains[0]:.1f}, BTN {100 * gains[1]:.1f} bb/100), BB value {rows[-1]['value0']:.3f}", flush=True)
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    record("m1", [r for r in data.get("m1", []) if r["deals"] != s.iterations] + [dict(deals=s.iterations, flops=rows)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["solve", "check", "m1"])
    ap.add_argument("--deals", type=int, default=None)
    ap.add_argument("--folder", default="data/m3-btn-bb")
    args = ap.parse_args()
    if args.step == "check" and args.deals is None:
        args.deals = 40_000_000
    {"solve": solve, "check": check, "m1": m1}[args.step](args)


if __name__ == "__main__":
    main()
