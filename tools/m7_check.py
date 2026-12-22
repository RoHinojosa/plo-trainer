"""M7 step E5: check the trainer's file against the solution itself (reports/m7_trainer_export.md).

For random drills, work out from the cards alone, without the export code or the solver kernel's deal, the
column the solution sees there: the flop and turn groups from the group tables, the remembered flop and
turn textures, and on the river the river group (strength x blockers) with the hand's own turn strength.
Then compare the drill's frequencies with the solution's average at that node and column. Also sums up
how many drills are priced in bb, per street, and the spots' noise figures. For files of whole hands
(format 3) the drills are the hands' decisions: those on the hand as the solution plays it ("as played"),
and those reached only after another answer ("other answers").

    .venv/bin/python tools/m7_check.py --data data/trainer-postflop-v1-hands.npz --drills 20
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from plo import config, groups, joint, tables, texture       # noqa: E402
from plo.cards import name                                    # noqa: E402
from plo.tree import build                                    # noqa: E402
import m3b                                                    # noqa: E402
import m5                                                     # noqa: E402
from m7_export import BASELINE                                # noqa: E402

GROUPS = texture.GROUPS


def column(street, hand, board, flop, turn, memory):
    """The column of a four-card hand on a board, as the solution's deal works it out."""
    fclass, tclass, rinfo = memory[0], memory[1], memory[2]
    fb, ftab = flop
    cid, idx = fb.place(board[:3], [hand])
    if street == "flop":
        return int(fclass[cid]) * GROUPS + int(ftab[cid, idx[0]])
    tb, ttab = turn
    cid, idx = tb.place(board[:4], [hand])
    tc, tg = int(tclass[cid]), int(ttab[cid, idx[0]])
    if street == "turn":
        return tc * GROUPS + tg
    rc = texture.river_class(int(rinfo[0]), np.asarray(board, np.int64), tc, tg, np.asarray(rinfo[1:], np.int64))
    out = np.zeros(1, np.int64)
    groups.river_play(np.asarray(board, np.int64), np.asarray([hand], np.int64), out, np.zeros((52, 52), np.int64))
    return int(rc) * GROUPS + int(out[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/trainer-postflop-v1-hands.npz")
    ap.add_argument("--folder", default=str(BASELINE))
    ap.add_argument("--drills", type=int, default=20)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default="reports/m7_check.json")
    args = ap.parse_args()
    z = np.load(args.data)
    meta = json.loads(str(z["meta"]))
    cfg = config.load()
    kept, _ = m5.kept_lines()
    widths = (16432, GROUPS * 128, GROUPS * 16, GROUPS * 16)
    flat = joint.flatten(build(cfg), len(cfg.seats), kept, float(cfg.stack_bb), widths)
    flop, turn = tables.load("flop"), tables.load("turn")
    memory = m3b.line_memory("c128", "t16", "hand", len(flop[0]))
    strat = np.load(Path(args.folder) / "strat.npy", mmap_mode="r")
    spot, slot, col = z["post_spot"], z["post_slot"], z["post_col"]
    hands = "hand_cards" in z.files
    if hands:
        dec = np.flatnonzero(z["post_kind"] == 0)
        hero = np.array([s["hero"] for s in meta["post_spots"]])[spot[dec]]
        dealt = z["hand_cards"][z["post_hand"][dec]]
        cards = np.concatenate([dealt[np.arange(len(dec))[:, None], 4 * hero[:, None] + np.arange(4)], dealt[:, -5:]], 1)
        main = z["post_main"][dec]
        spot, slot, col = spot[dec], slot[dec], col[dec]
    else:
        cards, main = z["post_cards"], np.ones(len(spot), bool)
    rng = np.random.default_rng(args.seed)
    rows, bad = [], 0
    for i in rng.choice(len(spot), args.drills, replace=False):
        sp = meta["post_spots"][spot[i]]
        node = flat.paths[tuple(sp["id"][5:].split("/"))]
        hand, board = [int(c) for c in cards[i][:4]], [int(c) for c in cards[i][4:]]
        assert len(set(hand) | set(board)) == 9
        mine = column(sp["street"], hand, board, flop, turn, memory)
        block = np.asarray(flat.block(strat, node))[:, mine]
        want = block / block.sum() if block.sum() > 0 else np.full(len(block), 1 / len(block))
        k = len(sp["actions"])
        got = z["post_freq"][slot[i], :k]
        ok = mine == int(col[i]) and np.allclose(got, want, atol=1e-6)
        bad += not ok
        n = int(z["post_n"][slot[i]])
        ev = z["post_ev"][slot[i], :k]
        rows.append(dict(
            drill=int(i), as_played=bool(main[i]), spot=sp["title"], history=sp["history"],
            hand=" ".join(name(c) for c in sorted(hand, reverse=True)),
            board=" ".join(name(c) for c in board[:{"flop": 3, "turn": 4, "river": 5}[sp["street"]]]),
            column_ok=mine == int(col[i]), freq_ok=bool(np.allclose(got, want, atol=1e-6)),
            mix={t: round(float(x), 3) for t, x in zip(sp["texts"], got)},
            ev={t: round(float(v), 2) for t, v in zip(sp["texts"], ev)} if n >= 30 else None, deals=n))
        print(f"{'ok ' if ok else 'BAD'} {sp['title']}: {rows[-1]['hand']} on {rows[-1]['board']}; "
              f"{rows[-1]['mix']}; {n} deals", flush=True)
    st = np.array([meta["post_spots"][s]["street"] for s in spot])
    priced = z["post_n"][slot] >= 30
    pre_w, pre_ok = 0.0, 0.0
    for j in range(len(meta["spots"])):
        w = z["weights"] * (z[f"reach{j}"] if f"reach{j}" in z.files else 1.0)
        pre_w += w.sum()
        pre_ok += w[z[f"n{j}"] >= 30].sum()
    se_post = [s["ev_se"] for s in meta["post_spots"] if s["ev_se"] is not None]
    summary = dict(
        file_mb=round(Path(args.data).stat().st_size / 1e6, 1), drills=len(spot), postflop_spots=len(meta["post_spots"]),
        preflop_spots=len(meta["spots"]), deals_per_seat=meta["deals_per_seat"],
        priced_share={s: round(float(priced[main & (st == s)].mean()), 3) for s in ("flop", "turn", "river")} |
                     {"all drills": round(float(priced[main].mean()), 3), "preflop hands": round(pre_ok / pre_w, 3)} |
                     ({"other answers": round(float(priced[~main].mean()), 3)} if (~main).any() else {}),
        drills_by_street={s: int((main & (st == s)).sum()) for s in ("flop", "turn", "river")},
        preflop_noise={s["id"]: round(s["ev_se"], 3) if s["ev_se"] is not None else None for s in meta["spots"]},
        postflop_noise=dict(spots_with_figure=len(se_post),
                            median=round(float(np.median(se_post)), 3) if se_post else None,
                            p90=round(float(np.percentile(se_post, 90)), 3) if se_post else None),
        checked=len(rows), mismatches=bad)
    if hands:
        kind, res = z["post_kind"], z["post_result"]
        show = np.array([e["showdown"] for e in meta["post_ends"]])[z["post_spot"][kind == 1]]
        summary["hands"] = dict(hands=meta["hands"], out_of_room=meta["hands_out_of_room"],
                                decisions=int((kind == 0).sum()), other_answers=int((~main).sum()),
                                ends=int((kind == 1).sum()), showdown_share=round(float(show.mean()), 3),
                                records_per_hand=round(len(kind) / meta["hands"], 1), end_kinds=len(meta["post_ends"]))
    print(json.dumps(summary, indent=1))
    Path(args.out).write_text(json.dumps(dict(summary=summary, drills=rows), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
