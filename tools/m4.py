"""M4: the 3-way line (POSTFLOP_PLAN.md). BTN opens, SB calls, BB calls: pot 10.5, 26.5 behind (SPR 2.5),
pot-only menu, at most 2 raises per street. Board memory as locked for M5 (owner, 2026-12-12): 128 flop
textures, 16 turn textures, river remembers the hand's own turn strength (16 levels).

    .venv/bin/python tools/m4.py kuhn [--cards 13] [--deals 100000000]   # exact three-player check, 3-way tree
    .venv/bin/python tools/m4.py solve --deals N [--folder data/m4-line]   # resumable
    .venv/bin/python tools/m4.py check [--deals 40000000]      # sampled best response per seat

Results are added to reports/m4.json.
"""
import argparse
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import kernel, postflop, smallgames, solver, subgame, tables    # noqa: E402
from plo.bestresponse import best_response                                # noqa: E402
import m3b                                                                # noqa: E402

OUT = Path("reports/m4.json")
BATCH = 20_000_000
POT, INVESTED, STACK = 10.5, (3.5, 3.5, 3.5), 30.0
SEATS = ("SB", "BB", "BTN")                     # order of play after the flop


def peak_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6


def record(key, value):
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    data[key] = value
    OUT.write_text(json.dumps(data, indent=1))


def kuhn(args):
    """Three-player Kuhn cards (one card each from a deck of `--cards`, highest wins, same card on every
    street) on the real 3-way postflop tree. The engine's average is scored by the exact best response of
    each seat (every deal enumerated); our sampled best-response check is compared with it at the end."""
    m = args.cards
    f = postflop.flat(POT, list(INVESTED), STACK, m, **postflop.MULTIWAY)
    s = solver.small_game(f, kernel.KUHN, seed=7)
    s.ctab = kernel.card_data(np.zeros(m, np.int16))            # deck size for the Kuhn deal
    deals = lambda: smallgames.kuhn_deals(3, m)                 # noqa: E731
    rows = []
    for target in (1_000_000, 10_000_000, args.deals):
        t0 = time.time()
        while s.iterations < target - solver.CHUNKS:
            s.run(min(BATCH, target - s.iterations))
        avg = s.average()
        pn = smallgames.per_node(f, avg)
        gains = [smallgames.best_response_gain(f, pn, deals, p) for p in range(3)]
        values = [smallgames.exact_value(f, pn, deals, p) for p in range(3)]
        rows.append(dict(deals=s.iterations, gains=gains, values=values, pct_pot=100 * sum(gains) / POT,
                         seconds=time.time() - t0))
        print(f"Kuhn cards ({m}) on the 3-way tree, {s.iterations:,} deals: best responses gain "
              + ", ".join(f"{n} {g:.4f}" for n, g in zip(SEATS, gains))
              + f" bb (sum {100 * sum(gains) / POT:.2f}% of pot); values "
              + ", ".join(f"{v:.3f}" for v in values), flush=True)
    sampled = []
    avg = s.average()
    for seat in range(3):
        _, r = best_response(s, seat, 4_000_000, 4_000_000, eps=0.3, avg=avg)
        sampled.append(dict(seat=SEATS[seat], held_out=r["held_out"]["gain"], ci95=r["held_out"]["ci95"],
                            exact=100 * rows[-1]["gains"][seat]))
        print(f"  sampled check {SEATS[seat]}: held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} "
              f"bb/100, exact best-response gain {100 * rows[-1]['gains'][seat]:.2f} bb/100", flush=True)
    record(f"kuhn{m}", dict(cards=m, tree=postflop.size(f), curve=rows, sampled=sampled))


def make(seed=1):
    sb, bb, btn, open_label = subgame.three_way_ranges()
    t0 = time.time()
    flop, turn = tables.load("flop"), tables.load("turn")
    memory = m3b.line_memory("c128", "t16", "hand", len(flop[0]))
    s = solver.line(np.stack([sb, bb, btn]), flop, turn, seed=seed, pot=POT, invested=INVESTED, stack=STACK,
                    memory=memory)
    print(f"tables loaded in {time.time() - t0:.0f}s; tree {postflop.size(s.flat)}, {s.flat.n_columns:,} columns, "
          f"strategy tables {s.regret.nbytes * 5 / 1e9:.2f} GB, peak memory {peak_gb():.1f} GB", flush=True)
    return s, open_label


def solve(args):
    s, open_label = make()
    folder = Path(args.folder)
    if (folder / "meta.json").exists():
        s.load(folder)
        print(f"resumed at {s.iterations:,} deals", flush=True)
    log = []
    while s.iterations < args.deals - solver.CHUNKS:
        t0, r0, d0 = time.time(), s.rivers, s.iterations
        s.run(min(BATCH, args.deals - s.iterations))
        dt, d = time.time() - t0, s.iterations - d0
        row = dict(deals=s.iterations, deals_per_s=d / dt, river_share=(s.rivers - r0) / d, peak_gb=peak_gb())
        log.append(row)
        print(f"{s.iterations:,} deals: {row['deals_per_s']:,.0f} deals/s, river group needed on "
              f"{100 * row['river_share']:.1f}% of deals, peak memory {row['peak_gb']:.1f} GB", flush=True)
        s.save(folder, dict(line=f"BTN {open_label}, SB call, BB call", pot=POT, stack=STACK, groups=tables.B,
                            memory="128 flop textures, 16 turn textures, river: hand's turn strength (16)",
                            ranges="data/baseline-v2"))
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    record("solve", data.get("solve", []) + log)


def check(args):
    s, _ = make()
    s.load(args.folder)
    avg = s.average()
    rows = []
    for seat in range(3):
        t0 = time.time()
        _, r = best_response(s, seat, args.deals, args.deals, eps=0.3, avg=avg)
        rows.append(dict(seat=SEATS[seat], held_out=r["held_out"], in_sample=r["in_sample"]["gain"],
                         priced=r["coverage"]["priced_decision_share"], seconds=time.time() - t0, peak_gb=peak_gb()))
        print(f"{SEATS[seat]}: held-out {r['held_out']['gain']:.2f} ± {r['held_out']['ci95']:.2f} bb/100, in-sample "
              f"{r['in_sample']['gain']:.2f}, priced {100 * r['coverage']['priced_decision_share']:.0f}% "
              f"({time.time() - t0:.0f}s)", flush=True)
    record("check", dict(deals=s.iterations, check_deals=args.deals, seats=rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["kuhn", "solve", "check"])
    ap.add_argument("--deals", type=int, default=None)
    ap.add_argument("--folder", default="data/m4-line")
    ap.add_argument("--cards", type=int, default=13, help="kuhn: deck size")
    args = ap.parse_args()
    if args.deals is None:
        args.deals = {"kuhn": 100_000_000, "check": 40_000_000}.get(args.step, 100_000_000)
    {"kuhn": kuhn, "solve": solve, "check": check}[args.step](args)


if __name__ == "__main__":
    main()
