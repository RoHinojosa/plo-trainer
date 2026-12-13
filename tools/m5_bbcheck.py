"""M5: the BB's best response at 1B deals, with the gain from limped pots measured on its own.

    .venv/bin/python tools/m5_bbcheck.py [--folder data/m5-trial] [--deals 40000000] [--seat 5]

The best-response check of tools/m5.py check (same settings) is run for one seat. Its policy is then played
again on the same held-out deals with the seat's changes kept only in one part of the game and the
average everywhere else:
  - preflop decisions only;
  - postflop decisions in limped kept lines (no raise before the flop), and among them the heads-up pots
    where the BB checks behind one limper;
  - postflop decisions in raised kept lines.
Each part's held-out gain is a lower bound on what the seat could win by changing its play there alone
(values per 100 hands, 95% intervals; statistical confidence). The parts need not add up to the whole:
changes in one part alter how often the others are reached. Results are added to reports/m5_bbcheck.json.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import joint                              # noqa: E402
from plo.bestresponse import best_response, heights, part_gain    # noqa: E402
from plo.tree import build                         # noqa: E402
import m5                                          # noqa: E402

OUT = Path("reports/m5_bbcheck.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default="data/m5-trial")
    ap.add_argument("--deals", type=int, default=40_000_000)
    ap.add_argument("--seat", type=int, default=5)
    args = ap.parse_args()
    cfg, s = m5.make()
    _, kept = m5.kept_lines()
    paths = {t: path for t, path, _ in joint.flop_endings(build(cfg))}
    folder = Path(args.folder)
    meta = json.loads((folder / "meta.json").read_text())
    s.regret = None
    s.strat = np.load(folder / "strat.npy")
    avg = s.average(np.float32).reshape(-1)
    s.strat = None
    s.iterations = meta["iterations"]
    print(f"average ready ({meta['iterations']:,} deals), peak memory {m5.peak_gb():.1f} GB", flush=True)
    seat, flat = args.seat, s.flat
    t0 = time.time()
    h = heights(flat, seat)
    pol, r = best_response(s, seat, args.deals, args.deals, eps=0.3, avg=avg)
    print(f"{cfg.seats[seat]}: held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} bb/100, in-sample "
          f"{r['in_sample']['gain']:.2f}, priced {100 * r['coverage']['priced_decision_share']:.0f}%, "
          f"{int(h.max()) + 1} levels, {time.time() - t0:.0f}s, peak memory {m5.peak_gb():.1f} GB", flush=True)

    owner = joint.line_of_node(flat)
    mine = flat.node_player == seat
    limped = np.array([not any(a.startswith(("raise", "all")) for a in paths[k["term"]]) for k in kept])
    behind_one = np.array([lim and len(k["seats"]) == 2 and seat in k["seats"]
                           and paths[k["term"]][-1] == "check" for k, lim in zip(kept, limped)])
    post = owner >= 0
    parts = {
        "preflop": np.flatnonzero(mine & ~post),
        "postflop, limped pots": np.flatnonzero(mine & post & limped[np.maximum(owner, 0)]),
        "postflop, limped heads-up, checked behind one limper": np.flatnonzero(mine & post &
                                                                              behind_one[np.maximum(owner, 0)]),
        "postflop, raised pots": np.flatnonzero(mine & post & ~limped[np.maximum(owner, 0)]),
    }
    split = {}
    for name, nodes in parts.items():
        t1 = time.time()
        split[name] = part_gain(s, avg, pol, nodes, seat, args.deals)
        split[name]["nodes"] = int(len(nodes))
        g = split[name]
        print(f"  {name}: held-out {g['gain']:.3f} ± {g['ci95']:.3f} bb/100 ({g['changed_info_sets']:,} information "
              f"sets changed, {time.time() - t1:.0f}s)", flush=True)
    row = dict(deals=meta["iterations"], seat=cfg.seats[seat], check_deals=args.deals, held_out=r["held_out"],
               in_sample=r["in_sample"]["gain"], priced=r["coverage"]["priced_decision_share"],
               rare_branch=r["rare_branch"], levels=int(h.max()) + 1, changed_info_sets=int((pol >= 0).sum()),
               split=split, limped_lines=["/".join(k["names"]) + " (" + " / ".join(paths[k["term"]]) + ")"
                                          for k, lim in zip(kept, limped) if lim],
               seconds=time.time() - t0, peak_gb=m5.peak_gb())
    data = json.loads(OUT.read_text()) if OUT.exists() else []
    OUT.write_text(json.dumps(data + [row], indent=1))
    print(f"done in {time.time() - t0:.0f}s, peak memory {m5.peak_gb():.1f} GB", flush=True)


if __name__ == "__main__":
    main()
