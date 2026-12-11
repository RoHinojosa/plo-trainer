"""Deal hands and play them out with a solved strategy, printed as hand histories.

    .venv/bin/python tools/hand_history.py data/cmp-signed-s11 [--hands 5] [--seed 1] [--contested]

Every seat plays the average strategy for its own hand; each action shows the hand's full mix at that
point. The model is preflop-only: when two or more players see a flop, the hand ends there and the pot
is shared by the flop value (equity over random boards times the realization factor), exactly as the
solver scores it. The board printed after that is one example runout, for illustration only.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from plo import config, solver                       # noqa: E402
from plo.cards import show                            # noqa: E402
from plo.evaluator import omaha_score                 # noqa: E402
from plo.hands import class_table                     # noqa: E402

BOARDS = 4000          # random boards for the equity behind the flop value


def mix_of(strat, flat, node, c):
    f, k = flat.node_first[node], flat.node_nact[node]
    col = np.asarray(strat[f:f + k, c], np.float64)
    return col / col.sum() if col.sum() > 0 else np.full(k, 1.0 / k)


def equities(hands, live, dead, rng):
    eq = np.zeros(len(hands))
    rest = np.setdiff1d(np.arange(52), dead)
    for _ in range(BOARDS):
        board = rng.choice(rest, 5, replace=False)
        s = {p: omaha_score(hands[p], board) for p in live}
        best = max(s.values())
        win = [p for p in live if s[p] == best]
        for p in win:
            eq[p] += 1.0 / len(win)
    return eq / BOARDS


def flop_values(t, flat, val, eq, cls):
    """What each live seat collects from the pot under the flop value (same formula as the kernel)."""
    _, stack, spr_ref, post_rank, factor = val
    live = np.flatnonzero(flat.term_live[t])
    pot = flat.term_pot[t]
    if flat.term_kind[t] == 1:
        return {p: pot * eq[p] for p in live}
    top = max(post_rank[p] for p in live)
    out = {}
    for trav in live:
        fade = min(1.0, (stack - flat.term_inv[t, trav]) / pot / spr_ref)
        w = {p: (1.0 + (factor[int(post_rank[p] == top), cls[p]] - 1.0) * fade) * eq[p] for p in live}
        out[trav] = pot * w[trav] / sum(w.values())
    return out


def play(flat, val, strat, seats, ctab, rng):
    deck = rng.permutation(52)
    hands = [np.sort(deck[4 * i:4 * i + 4]).astype(np.int64) for i in range(len(seats))]
    cls = [int(ctab[((h[0] * 52 + h[1]) * 52 + h[2]) * 52 + h[3]]) for h in hands]
    lines = ["Seats and hands:"] + [f"  {s:3s}  {show(h)}" for s, h in zip(seats, hands)]
    lines.append("Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.")
    node = 0
    while True:
        p = flat.node_player[node]
        f = flat.node_first[node]
        mix = mix_of(strat, flat, node, cls[p])
        j = rng.choice(len(mix), p=mix)
        labels = flat.labels[f:f + len(mix)]
        shown = ", ".join(f"{l} {100 * m:.0f}%" for l, m in zip(labels, mix) if m >= 0.005)
        lines.append(f"  {seats[p]:3s} {labels[j]:12s} (this hand's mix: {shown})")
        child = flat.act_child[f + j]
        if child >= 0:
            node = child
            continue
        t = -child - 1
        break
    live = np.flatnonzero(flat.term_live[t])
    pot = flat.term_pot[t]
    inv = flat.term_inv[t]
    if flat.term_kind[t] == 0:
        w = live[0]
        lines.append(f"Result: {seats[w]} wins {pot:g}bb uncontested (net {pot - inv[w]:+g}bb).")
        return lines, False
    eq = equities(hands, live, np.concatenate([hands[p] for p in range(len(seats))]), rng)
    got = flop_values(t, flat, val, eq, cls)
    kind = "all-in, no betting left" if flat.term_kind[t] == 1 else "betting still to come"
    lines.append(f"Flop reached with {pot:g}bb in the pot ({kind}). The model stops here: no postflop play.")
    lines.append("Pot shared by the flop value:")
    for p in live:
        lines.append(f"  {seats[p]:3s} equity {100 * eq[p]:5.1f}%   collects {got[p]:5.2f}bb   net {got[p] - inv[p]:+6.2f}bb")
    rest = np.setdiff1d(np.arange(52), np.concatenate(hands))
    board = rng.choice(rest, 5, replace=False)
    best = max(omaha_score(hands[p], board) for p in live)
    winners = [seats[p] for p in live if omaha_score(hands[p], board) == best]
    lines.append(f"Example runout (illustration only, not used by the model): {show(board[:3])} | "
                 f"{show(board[3:4])} | {show(board[4:])}  -> best hand at showdown: {', '.join(winners)}")
    return lines, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--hands", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--contested", action="store_true", help="only print hands that reach a flop")
    args = ap.parse_args()
    cfg = config.load()
    s = solver.preflop(cfg)
    s.val = s.val[:4] + (solver.folder_factor(args.folder),)
    strat = np.load(Path(args.folder) / "strat.npy", mmap_mode="r")
    rng = np.random.default_rng(args.seed)
    ctab = class_table()
    shown = played = 0
    while shown < args.hands:
        played += 1
        lines, contested = play(s.flat, s.val, strat, list(cfg.seats), ctab, rng)
        if args.contested and not contested:
            continue
        shown += 1
        print(f"Hand {played} (strategy: {args.folder}, plain average)")
        print("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
