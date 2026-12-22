"""M2: what hand groups cost, measured on the M1 games.

    .venv/bin/python tools/m2_groups.py [--sizes 64 256 1024] [--flops "dry rainbow" ...] [--iterations 300]
                                        [--river exact|fast|blockers|play] [--streets flop turn river]

Per flop (the M1 games: same flops, seeds and ranges) and per group count B: every board's groups are built
over all possible hands (as the full solve will), the exact solver plays one strategy per group, and the
exact best response, which still sees every hand, scores the grouped average every 50 iterations. Flop and B
pairs already in the output are skipped, so the script can be rerun after an interruption. `--streets` groups
only the streets named; the others keep one strategy per hand, to show where the loss comes from.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plo import groups, subgame                 # noqa: E402
from plo.exact import Exact                     # noqa: E402

FLOPS = {"dry rainbow": ("Ks 7d 2c", 1), "connected two-tone": ("Jh Th 8c", 2), "monotone": ("9s 6s 3s", 3)}


def occupancy(sub, g):
    """Per street, the share of each player's range weight whose (board, group) holds 2 or more of the
    subgame's hands: with few hands per group the subgame ties fewer hands together than the full game would."""
    out = []
    for p in (0, 1):
        w = sub.weights[p]
        row = []
        for gs in g[p]:
            shared = 0.0
            for k in range(gs.shape[0]):
                live = w > 0
                n = np.bincount(gs[k][live], minlength=gs.max() + 1)
                shared += w[live][n[gs[k][live]] >= 2].sum()
            row.append(shared / gs.shape[0] / w.sum())
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", type=int, nargs="+", default=[64, 256, 1024])
    ap.add_argument("--flops", nargs="+", default=list(FLOPS))
    ap.add_argument("--hands", type=int, default=2000)
    ap.add_argument("--iterations", type=int, default=300)
    ap.add_argument("--river", choices=["exact", "fast", "blockers", "play"], default="exact")
    ap.add_argument("--streets", nargs="+", choices=["flop", "turn", "river"], default=["flop", "turn", "river"])
    ap.add_argument("--out", default="reports/m2_groups.json")
    args = ap.parse_args()
    bb, btn, _ = subgame.btn_vs_bb_ranges()
    out = Path(args.out)
    results = json.loads(out.read_text()) if out.exists() else []
    for name in args.flops:
        flop, seed = FLOPS[name]
        todo = [B for B in args.sizes if not any(r["name"] == name and r["B"] == B and r["river"] == args.river
                                                       and r.get("streets", ["flop", "turn", "river"]) == args.streets
                                                       for r in results)]
        if not todo:
            continue
        sub = subgame.make(flop, [bb, btn], 7.5, (3.5, 3.5), 30.0, size=args.hands, seed=seed)
        cache = {}
        for B in todo:
            t0 = time.time()
            g = groups.for_subgame(sub, B, cache=cache, river=args.river)
            for i, street in enumerate(("flop", "turn", "river")):
                if street not in args.streets:
                    for p in (0, 1):
                        g[p][i] = np.tile(np.arange(sub.size), (g[p][i].shape[0], 1))
            t_groups = time.time() - t0
            occ = occupancy(sub, g)
            print(f"{name} {flop} B={B} river {args.river} streets {'/'.join(args.streets)}: groups {t_groups:.0f}s; range weight sharing a group "
                  f"(flop/turn/river) BB {np.round(occ[0], 2).tolist()} BTN {np.round(occ[1], 2).tolist()}", flush=True)
            x = Exact(sub.tree(), sub, groups=g)
            curve = []
            while x.iterations < args.iterations:
                x.run(50)
                avg = x.grouped()
                nc, gains = x.nash_conv(avg)
                curve.append(dict(iterations=x.iterations, nash_conv=nc, pct_pot=100 * nc / sub.pot, gains=gains,
                                  value0=x.value(0, avg), seconds=time.time() - t0))
                print(f"  {x.iterations} iterations: lossless counter-strategy wins {100 * nc / sub.pot:.2f}% of pot "
                      f"(BB {100 * gains[0]:.1f}, BTN {100 * gains[1]:.1f} bb/100), BB value {curve[-1]['value0']:.4f} "
                      f"({time.time() - t0:.0f}s)", flush=True)
            results.append(dict(name=name, flop=flop, B=B, river=args.river, streets=args.streets, hands=[int(x) for x in (sub.weights > 0).sum(1)],
                                group_seconds=t_groups, occupancy=occ, curve=curve))
            out.write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
