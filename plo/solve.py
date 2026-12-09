"""Solve the preflop tree and keep a checkpoint folder that can be resumed.

    .venv/bin/python -m plo.solve --out data/run-30-s1 --minutes 30 --seed 1

Run it again with the same --out to continue where it stopped.
"""
import argparse
import time
from datetime import datetime
from pathlib import Path

from plo import config, kernel, solver


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--minutes", type=float, default=1e9, help="stop after this long (this session)")
    ap.add_argument("--deals", type=int, help="stop once this many deals are solved in total")
    ap.add_argument("--regret", choices=["plus", "signed"], default="plus",
                    help="plus: regret matching+ (current default); signed: signed cumulative regret")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--depth", type=float, help="stack in bb; default from config.toml")
    ap.add_argument("--batch", type=int, default=2_000_000, help="deals per batch")
    ap.add_argument("--save-every", type=float, default=5, help="minutes between checkpoints")
    args = ap.parse_args()

    overrides = {} if args.depth is None else {"stack_bb": args.depth}
    cfg = config.load(**overrides)
    s = solver.preflop(cfg, seed=args.seed)
    s.opts = kernel.RM_PLUS if args.regret == "plus" else 0
    out = Path(args.out)
    if (out / "meta.json").exists():
        meta = s.load(out)
        print(f"resumed from {out}: {s.iterations:,} deals, seed {meta['seed']}", flush=True)
        s.seed = meta["seed"]
    settings = dict(cfg.__dict__, seats=list(cfg.seats))
    print(f"{datetime.now():%H:%M:%S} {len(cfg.seats)} seats, {cfg.stack_bb:g}bb, "
          f"{s.flat.n_actions:,} actions, {len(s.flat.node_nact):,} decision points", flush=True)

    end = time.time() + args.minutes * 60
    last_save = time.time()
    while time.time() < end and (args.deals is None or s.iterations < args.deals):
        t0 = time.time()
        s.run(args.batch)
        print(f"{datetime.now():%H:%M:%S} batch {s.batches}: {s.iterations:,} deals, "
              f"{args.batch / (time.time() - t0):,.0f} deals/s", flush=True)
        if time.time() - last_save > args.save_every * 60:
            s.save(out, settings)
            last_save = time.time()
    s.save(out, settings)
    print(f"saved {out}", flush=True)


if __name__ == "__main__":
    main()
