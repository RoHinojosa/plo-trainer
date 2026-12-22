"""Best-response validation of a solved preflop folder, every seat.

    .venv/bin/python -m plo.validate data/run --out reports/validation/run.json
    .venv/bin/python -m plo.validate data/run --plant blinds-fold-to-btn      # planted leak, BTN only

Primary figure per seat: the held-out gain (a lower bound on the best-response gain) with its 95%
interval. The in-sample gain is reported beside it and is biased upward. See plo/bestresponse.py.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from plo import config, solver
from plo.bestresponse import best_response
from plo.hands import classes


def load(folder, average=None):
    """`average`: "plain" or "linear"; by default the plain average, or DCFR's own weighted one for a DCFR folder."""
    cfg = config.load()
    s = solver.preflop(cfg)
    meta = s.load(folder)
    average = average or ("linear" if s.dcfr else "plain")
    s.linear = average == "linear" and (Path(folder) / "strat_lin.npy").exists()
    return cfg, s, meta


def plant_blinds_fold_to_btn(s, avg):
    """SB and BB fold every hand to a BTN open with everyone else folded: a known, large leak."""
    flat = s.flat
    btn_open = next(l for l in flat.labels[flat.node_first[flat.paths[("fold",) * 3]]:][:3] if l.startswith("raise"))
    for path in (("fold",) * 3 + (btn_open,), ("fold",) * 3 + (btn_open, "fold")):
        f, k = flat.node_first[flat.paths[path]], flat.node_nact[flat.paths[path]]
        avg[f:f + k] = 0.0
        avg[f] = 1.0                                  # first action is fold
    return avg


def open_share(s, avg, path, pol=None):
    """Share of hands that raise first in at `path`, under avg or under a best-response policy."""
    flat, w = s.flat, classes()[1].astype(np.float64)
    node = flat.paths[path]
    f, k = flat.node_first[node], flat.node_nact[node]
    raise_j = [j for j in range(k) if flat.labels[f + j].startswith("raise")][0]
    share = avg[f + raise_j].astype(np.float64)
    if pol is not None:
        p = pol[node]
        share = np.where(p >= 0, (p == raise_j).astype(np.float64), share)
    return float((share * w).sum() / w.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--train", type=int, default=40_000_000, help="training deals per pass, per seat")
    ap.add_argument("--eval", type=int, default=40_000_000, help="fresh held-out deals per seat")
    ap.add_argument("--eps", type=float, default=0.3, help="share of uniform mixed into others' actions")
    ap.add_argument("--z", type=float, default=2.0)
    ap.add_argument("--z-rare", type=float, default=3.0, help="bar for switching to an action avg plays under 5%%")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--average", choices=["plain", "linear"],
                    help="which average to check; default: plain, or DCFR's own for a DCFR folder")
    ap.add_argument("--seats", default="all")
    ap.add_argument("--plant", choices=["blinds-fold-to-btn"])
    ap.add_argument("--out")
    args = ap.parse_args()

    cfg, s, meta = load(args.folder, args.average)
    avg = s.average()
    seats = range(len(cfg.seats)) if args.seats == "all" else [cfg.seats.index(x) for x in args.seats.split(",")]
    extra = {}
    if args.plant:
        avg = plant_blinds_fold_to_btn(s, avg.copy())
        seats = [cfg.seats.index("BTN")]
    results = []
    for k in seats:
        pol, r = best_response(s, k, args.train, args.eval, eps=args.eps, z=args.z, z_rare=args.z_rare,
                               seed=args.seed, avg=avg)
        r["seat_name"] = cfg.seats[k]
        if args.plant:
            path = ("fold",) * 3
            extra = dict(btn_open_avg=open_share(s, avg, path), btn_open_best_response=open_share(s, avg, path, pol))
        results.append(r)
        h, i = r["held_out"], r["in_sample"]
        print(f"{cfg.seats[k]:4s} held-out {h['gain']:6.2f} +/- {h['ci95']:.2f}   in-sample (biased up) {i['gain']:6.2f}   "
              f"priced {100 * r['coverage']['priced_decision_share']:5.1f}%   switched "
              f"{100 * r['coverage']['switched_decision_share']:5.1f}%   rare-branch part {r['rare_branch']['gain']:5.2f}",
              flush=True)
    report = dict(folder=args.folder, solution_deals=meta["iterations"], opts=meta.get("opts", 1),
                  average="linear" if s.linear else "plain", dcfr=meta.get("dcfr"), plant=args.plant, **extra,
                  units="bb per 100 hands", results=results)
    if extra:
        print(f"BTN raise first in: strategy {100 * extra['btn_open_avg']:.1f}%, best response "
              f"{100 * extra['btn_open_best_response']:.1f}%")
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
