"""M5: preflop and postflop solved as one game (reports/m5_plan.md, approved by the owner 2026-12-13).

    .venv/bin/python tools/m5.py solve --deals N [--folder data/m5-trial] [--every 50000000] [--keep-every 500000000]
    .venv/bin/python tools/m5.py check --folder F [--seats 0,1,...] [--deals 4000000]

The 112 kept lines come from reports/m5_budget.json (tools/m5_budget.py reach). Board memory as locked:
128 flop textures, 16 turn textures, river remembers the hand's own turn strength (16 levels); 256 groups.
Results are added to reports/m5.json under --key (default: the folder name).
"""
import argparse
import json
import resource
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import config, joint, solver, tables    # noqa: E402
from plo.bestresponse import best_response, heights    # noqa: E402
import m3b                                       # noqa: E402

OUT = Path("reports/m5.json")
BUDGET = Path("reports/m5_budget.json")
BATCH = 5_000_000


def peak_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6


def record(key, field, value):
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    data.setdefault(key, {})[field] = value
    OUT.write_text(json.dumps(data, indent=1))


def kept_lines():
    kept = json.loads(BUDGET.read_text())["reach"]["kept"]
    return {r["term"]: i for i, r in enumerate(kept)}, kept


def make(seed=1):
    t0 = time.time()
    cfg = config.load()
    kept, _ = kept_lines()
    flop, turn = tables.load("flop"), tables.load("turn")
    memory = m3b.line_memory("c128", "t16", "hand", len(flop[0]))
    s = solver.joint(cfg, kept, flop, turn, memory, seed=seed)
    print(f"built in {time.time() - t0:.0f}s: {joint.size(s.flat)}; tables {s.regret.nbytes / 1e9:.2f} GB regret + "
          f"{s.strat.nbytes / 1e9:.2f} GB average; peak memory {peak_gb():.1f} GB", flush=True)
    return cfg, s


def visit_table(s, kept):
    """Walks into each kept line per seat per deal, beside the rates measured from Baseline v2."""
    rows = []
    for i, r in enumerate(kept):
        got = s.line_visits[i, r["seats"]] / max(s.iterations, 1)
        rows.append(dict(line="/".join(r["names"]), pot=r["pot"], measured=r["visits"], solve=got.tolist()))
    return rows


def solve(args):
    cfg, s = make()
    folder = Path(args.folder)
    key = args.key or folder.name
    if (folder / "meta.json").exists():
        s.load(folder)
        print(f"resumed at {s.iterations:,} deals", flush=True)
    _, kept = kept_lines()
    log = []
    next_save = s.iterations + args.every
    # the next multiple of --keep-every after the current count, rounded: a run resumed a few thousand deals
    # short of a multiple (saves land just short of or past round numbers) does not keep a copy at once
    next_keep = (round(s.iterations / args.keep_every) + 1) * args.keep_every if args.keep_every else None
    while args.deals - s.iterations >= max(solver.CHUNKS, BATCH // 100):     # skip a tiny last batch
        t0, r0, d0 = time.time(), s.rivers, s.iterations
        s.run(min(BATCH, args.deals - s.iterations))
        dt, d = time.time() - t0, s.iterations - d0
        row = dict(deals=s.iterations, deals_per_s=d / dt, river_share=(s.rivers - r0) / d, peak_gb=peak_gb())
        log.append(row)
        print(f"{s.iterations:,} deals: {row['deals_per_s']:,.0f} deals/s, river group on "
              f"{100 * row['river_share']:.1f}% of deals, peak memory {row['peak_gb']:.1f} GB", flush=True)
        last = args.deals - s.iterations < max(solver.CHUNKS, BATCH // 100)
        if s.iterations >= next_save or last:
            t1 = time.time()
            s.save(folder, dict(game="preflop with the 112 kept lines' postflop trees", lines=len(kept),
                                groups=tables.B, memory="128 flop textures, 16 turn textures, river: hand's turn "
                                "strength (16)", other_lines="Baseline v2 frozen flop value", stack=cfg.stack_bb))
            print(f"saved in {time.time() - t1:.0f}s", flush=True)
            next_save = s.iterations + args.every
            if next_keep and (s.iterations >= next_keep or last):     # the final tables are always kept
                keep(folder)
                next_keep = (round(s.iterations / args.keep_every) + 1) * args.keep_every
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    record(key, "solve", data.get(key, {}).get("solve", []) + log)
    record(key, "visits", visit_table(s, kept))
    big = visit_table(s, kept)[:8]
    for r in big:
        print(f"  {r['line']:12s} pot {r['pot']:5.1f}: walks per deal "
              + " ".join(f"{100 * a:5.1f}%/{100 * b:5.1f}%" for a, b in zip(r["solve"], r["measured"]))
              + "  (this solve / Baseline v2)", flush=True)


def keep(folder):
    """A full copy of the saved tables in checkpoints/<deals>, so later checkpoints can be compared with it."""
    meta = json.loads((folder / "meta.json").read_text())
    dest = folder / "checkpoints" / f"{meta['iterations']:013d}"
    dest.mkdir(parents=True, exist_ok=True)
    for f in folder.iterdir():
        if f.is_file():
            shutil.copy2(f, dest / f.name)
    print(f"kept a copy in {dest}", flush=True)


def check(args):
    cfg, s = make()
    folder = Path(args.folder)
    key = args.key or folder.name
    meta = json.loads((folder / "meta.json").read_text())
    s.regret = None
    s.strat = np.load(folder / "strat.npy")
    avg = s.average(np.float32)                   # the check needs only the average, in single precision
    s.strat = None
    s.iterations = meta["iterations"]
    print(f"average ready, peak memory {peak_gb():.1f} GB", flush=True)
    rows = []
    for seat in [int(x) for x in args.seats.split(",")]:
        t0 = time.time()
        h = heights(s.flat, seat)
        _, r = best_response(s, seat, args.deals, args.deals, eps=0.3, avg=avg)
        rows.append(dict(seat=cfg.seats[seat], held_out=r["held_out"], in_sample=r["in_sample"]["gain"],
                         priced=r["coverage"]["priced_decision_share"], levels=int(h.max()) + 1,
                         seconds=time.time() - t0, peak_gb=peak_gb()))
        print(f"{cfg.seats[seat]}: held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} bb/100, in-sample "
              f"{r['in_sample']['gain']:.2f}, priced {100 * r['coverage']['priced_decision_share']:.0f}%, "
              f"{int(h.max()) + 1} levels, {time.time() - t0:.0f}s, peak memory {peak_gb():.1f} GB", flush=True)
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    record(key, "check", data.get(key, {}).get("check", []) + [dict(deals=s.iterations, check_deals=args.deals,
                                                                   seats=rows)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["solve", "check"])
    ap.add_argument("--deals", type=int, default=None)
    ap.add_argument("--folder", default="data/m5-trial")
    ap.add_argument("--key", default=None)
    ap.add_argument("--every", type=int, default=50_000_000, help="solve: save every this many deals")
    ap.add_argument("--keep-every", type=int, default=None,
                    help="solve: also keep a full copy of the tables in checkpoints/ every this many deals")
    ap.add_argument("--seats", default="0,1,2,3,4,5")
    args = ap.parse_args()
    if args.deals is None:
        args.deals = {"check": 4_000_000}.get(args.step, 300_000_000)
    {"solve": solve, "check": check}[args.step](args)


if __name__ == "__main__":
    main()
