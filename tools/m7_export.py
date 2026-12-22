"""M7: write the trainer's file from Postflop Baseline v1 (reports/trainer_export_plan.md).

    .venv/bin/python tools/m7_export.py                       # the full export: 100M deals per seat, about 2 h
    .venv/bin/python tools/m7_export.py --deals 2000000 --pool-deals 200000 --hands 4000 \
        --out data/trainer-postflop-dry.npz                   # a short dry run, a few minutes

Run it under the memory cap (the solution's average in float32, the hand-group tables and the column map
come to about 8 GB):

    systemd-run --user --pipe --quiet -p MemoryMax=17G -p MemorySwapMax=0 --working-directory=$PWD \
        .venv/bin/python tools/m7_export.py

Only the solution's average (strat.npy) is read; the regret table is not needed.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import config, export, solver, tables                # noqa: E402
from plo.spots import caution, spots                           # noqa: E402
import m3b                                                     # noqa: E402
import m5                                                      # noqa: E402

BASELINE = Path("data/m5-trial/checkpoints/0003999974400")
NAME = "Postflop Baseline v1"

# Least-trusted spots of this solution (reports/postflop_baseline_v1.md, known limitations and labels)
PRE_CAUTIONS = {
    "open:UTG": "UTG is the only seat the check still exploits (0.10 bb/100, a lower bound)",
    "open:SB": "the SB's limp/raise split was still moving by 1-2 points when the solve stopped",
    "vs_open:BTN>BB": "the BB's calls were still moving by 1-2 points when the solve stopped",
}
BB_CAUTION = "big blind spots are the least checked part of the solution"
LAST_CAUTION = "your last decision in the hand, the least checked kind"


def average32(flat, strat):
    """The plain average as float32, one node at a time (the float64 one would need 4.9 GB more)."""
    out = np.empty(flat.n_cells, np.float32)
    for node in range(len(flat.node_nact)):
        block = np.asarray(flat.block(strat, node))
        total = block.sum(axis=0)
        seen = total > 0
        o = flat.block(out, node)
        o[:, seen] = block[:, seen] / total[seen]
        o[:, ~seen] = 1.0 / flat.node_nact[node]
    return out


def joined(*parts):
    return "; ".join(p for p in parts if p)


def pre_caution(spot, group, hero, n):
    """A preflop spot's flags in the full game: the general rule (plo.spots.caution) and this solve's own."""
    return joined(caution(group, hero, n, full_game=True), PRE_CAUTIONS.get(spot, ""))


def post_caution(info, bb):
    return joined(BB_CAUTION if info["hero"] == bb else "", LAST_CAUTION if info["street"] == "river" else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default=str(BASELINE))
    ap.add_argument("--out", default="data/trainer-postflop-v1-hands.npz")
    ap.add_argument("--deals", type=int, default=100_000_000, help="deals per seat in the value pass")
    ap.add_argument("--pool-deals", type=int, default=2_000_000)
    ap.add_argument("--hands", type=int, default=40_000, help="whole hands kept, flop to showdown")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    t0 = time.time()
    log = lambda *a: print(f"[{(time.time() - t0) / 60:5.1f} min]", *a, flush=True)   # noqa: E731
    cfg = config.load()
    kept, _ = m5.kept_lines()
    flop, turn = tables.load("flop"), tables.load("turn")
    memory = m3b.line_memory("c128", "t16", "hand", len(flop[0]))
    s = solver.joint(cfg, kept, flop, turn, memory)       # its regret and average tables stay unallocated
    folder = Path(args.folder)
    meta = json.loads((folder / "meta.json").read_text())
    s.iterations = meta["iterations"]
    avg = average32(s.flat, np.load(folder / "strat.npy", mmap_mode="r"))
    log(f"{folder}: {s.iterations:,} deals, average ready; peak memory {m5.peak_gb():.1f} GB")
    seats, n = list(cfg.seats), len(cfg.seats)
    blinds = [0.0] * n
    blinds[n - 2], blinds[n - 1] = cfg.small_blind, cfg.big_blind
    listing = [sp.__class__(**{**sp.__dict__, "caution": pre_caution(sp.id, sp.group, sp.hero, n)})
               for sp in spots(s.flat, cfg.seats, cfg.small_blind, cfg.big_blind)]
    export.build_full(s, avg, args.out, args.deals, name=NAME, listing=listing, seats=seats, blinds=blinds,
                      stack=float(cfg.stack_bb), pool_deals=args.pool_deals, hands=args.hands,
                      seed=args.seed, post_caution=lambda info: post_caution(info, n - 1), log=log,
                      extra_meta=dict(source=str(folder), solve_settings=meta.get("settings", {})))
    log(f"done; peak memory {m5.peak_gb():.1f} GB")


if __name__ == "__main__":
    main()
