"""Solve the preflop tree and keep a checkpoint folder that can be resumed.

    .venv/bin/python -m plo.solve --out data/run-30-s1 --minutes 30 --seed 1

Run it again with the same --out to continue where it stopped. Production default: signed cumulative
regret with the plain visit-weighted average; `--regret plus` (regret matching+), `--regret dcfr`
(discounted CFR, with its own batch-weighted average) and `--average linear` are kept as experimental options. Every save records the source commit, versions and solver settings in
meta.json; `--keep-every` also leaves a full copy of the tables at regular deal counts in checkpoints/.
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numba
import numpy as np

from plo import config, kernel, realization, report, solver


def source():
    """Commit the code runs from, and whether tracked files differ from it."""
    root = Path(__file__).resolve().parent.parent
    git = lambda *a: subprocess.run(["git", *a], cwd=root, capture_output=True, text=True).stdout.rstrip()
    changed = git("status", "--porcelain", "--untracked-files=no")
    return dict(commit=git("rev-parse", "HEAD"), branch=git("branch", "--show-current"),
                uncommitted_changes=changed.splitlines())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--minutes", type=float, default=1e9, help="stop after this long (this session)")
    ap.add_argument("--deals", type=int, help="stop once this many deals are solved in total")
    ap.add_argument("--regret", choices=["signed", "plus", "dcfr"], default="signed",
                    help="signed: signed cumulative regret (production); plus: regret matching+; dcfr: discounted "
                         "CFR, which also uses its own batch-weighted average (both experimental)")
    ap.add_argument("--dcfr", type=float, nargs=3, default=[1.5, 0.0, 2.0], metavar=("ALPHA", "BETA", "GAMMA"),
                    help="discounted CFR settings, with --regret dcfr")
    ap.add_argument("--average", choices=["plain", "linear"], default="plain",
                    help="plain: visit-weighted average (production); linear: later batches weighted more")
    ap.add_argument("--name", help="what this solution is called, stored in meta.json")
    ap.add_argument("--keep-every", type=int, help="also keep a full copy of the tables every this many deals")
    ap.add_argument("--track-every", type=int, help="log first-in frequencies to track.jsonl every this many deals")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--depth", type=float, help="stack in bb; default from config.toml")
    ap.add_argument("--batch", type=int, default=2_000_000, help="deals per batch")
    ap.add_argument("--save-every", type=float, default=5, help="minutes between checkpoints")
    args = ap.parse_args()

    overrides = {} if args.depth is None else {"stack_bb": args.depth}
    cfg = config.load(**overrides)
    s = solver.preflop(cfg, seed=args.seed)
    s.opts = kernel.RM_PLUS if args.regret == "plus" else 0
    s.linear = args.average == "linear"
    if args.regret == "dcfr":
        s.dcfr, s.linear = tuple(args.dcfr), True
    out = Path(args.out)
    if (out / "meta.json").exists():
        meta = s.load(out)
        print(f"resumed from {out}: {s.iterations:,} deals, seed {meta['seed']}", flush=True)
        s.seed = meta["seed"]
    settings = dict(cfg.__dict__, seats=list(cfg.seats))
    provenance = dict(
        name=args.name, source=source(), command=sys.argv, started=f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        regret="dcfr" if s.dcfr else "plus" if s.opts & kernel.RM_PLUS else "signed",
        average="linear" if s.linear else "plain", dcfr=list(s.dcfr) if s.dcfr else None,
        deals_per_batch=args.batch, work_units_per_batch=solver.CHUNKS, boards_per_deal=int(s.val[0]),
        deal_seeds=f"batch b (from 0), work unit u: seed * 1,000,000 + b * 1,000 + u (seed {s.seed})",
        flop_value=dict(realization.source(*cfg.realization), spr_reference=cfg.spr_reference,
                        factor_sha256=hashlib.sha256(s.val[4].tobytes()).hexdigest()),
        versions=dict(python=platform.python_version(), numpy=np.__version__, numba=numba.__version__),
        host=platform.node())
    if (out / "meta.json").exists():
        provenance["resumed_from"] = meta.get("provenance")
    if provenance["source"]["uncommitted_changes"]:
        print("warning: tracked files differ from the recorded commit", flush=True)
    next_keep = None if not args.keep_every else (s.iterations // args.keep_every + 1) * args.keep_every
    next_track = None if not args.track_every else (s.iterations // args.track_every + 1) * args.track_every
    print(f"{datetime.now():%H:%M:%S} {len(cfg.seats)} seats, {cfg.stack_bb:g}bb, "
          f"{s.flat.n_actions:,} actions, {len(s.flat.node_nact):,} decision points", flush=True)

    end = time.time() + args.minutes * 60
    last_save = time.time()
    while time.time() < end and (args.deals is None or s.iterations < args.deals):
        t0 = time.time()
        s.run(args.batch)
        print(f"{datetime.now():%H:%M:%S} batch {s.batches}: {s.iterations:,} deals, "
              f"{args.batch / (time.time() - t0):,.0f} deals/s", flush=True)
        if next_keep and s.iterations >= next_keep:
            s.save(out / "checkpoints" / f"{s.iterations:013d}", settings, provenance)
            next_keep += args.keep_every
        if next_track and s.iterations >= next_track:
            row = dict(deals=s.iterations, plain=report.first_in(s, cfg.seats, False))
            if s.linear:
                row["weighted"] = report.first_in(s, cfg.seats, True)
            out.mkdir(parents=True, exist_ok=True)
            with open(out / "track.jsonl", "a") as f:
                f.write(json.dumps(row) + "\n")
            next_track += args.track_every
        if time.time() - last_save > args.save_every * 60:
            s.save(out, settings, provenance)
            last_save = time.time()
    provenance["finished"] = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    s.save(out, settings, provenance)
    print(f"saved {out}", flush=True)


if __name__ == "__main__":
    main()
