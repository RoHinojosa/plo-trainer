"""Omaha hand strength. A player uses exactly two hole cards and exactly three board cards.

score5 packs category (0 high card .. 8 straight flush) and five tiebreak ranks, so a bigger
number is a better hand.
"""
import numpy as np
from numba import njit

CATEGORIES = ["High card", "Pair", "Two pair", "Three of a kind", "Straight",
              "Flush", "Full house", "Four of a kind", "Straight flush"]

HAND_PAIRS = np.array([(i, j) for i in range(4) for j in range(i + 1, 4)], dtype=np.int64)
BOARD_TRIPLES = np.array([(i, j, k) for i in range(5) for j in range(i + 1, 5)
                          for k in range(j + 1, 5)], dtype=np.int64)


@njit(cache=True)
def score5(a, b, c, d, e):
    flush = (a & 3) == (b & 3) == (c & 3) == (d & 3) == (e & 3)
    r0, r1, r2, r3, r4 = a >> 2, b >> 2, c >> 2, d >> 2, e >> 2
    # sort descending
    if r0 < r1: r0, r1 = r1, r0
    if r3 < r4: r3, r4 = r4, r3
    if r2 < r4: r2, r4 = r4, r2
    if r2 < r3: r2, r3 = r3, r2
    if r1 < r4: r1, r4 = r4, r1
    if r0 < r3: r0, r3 = r3, r0
    if r0 < r2: r0, r2 = r2, r0
    if r1 < r3: r1, r3 = r3, r1
    if r1 < r2: r1, r2 = r2, r1
    e01, e12, e23, e34 = r0 == r1, r1 == r2, r2 == r3, r3 == r4

    if not (e01 or e12 or e23 or e34):
        straight_high = -1
        if r0 - r4 == 4:
            straight_high = r0
        elif r0 == 12 and r1 == 3:      # ace-to-five wheel: five-high
            straight_high = 3
        if straight_high >= 0:
            cat = 8 if flush else 4
            return (cat << 20) | (straight_high << 16)
        cat = 5 if flush else 0
        return (cat << 20) | (r0 << 16) | (r1 << 12) | (r2 << 8) | (r3 << 4) | r4

    if e01 and e12 and e23:
        t0, t1, cat = r0, r4, 7
        t2 = t3 = t4 = 0
    elif e12 and e23 and e34:
        t0, t1, cat = r1, r0, 7
        t2 = t3 = t4 = 0
    elif e01 and e12 and e34:
        t0, t1, cat = r0, r3, 6
        t2 = t3 = t4 = 0
    elif e01 and e23 and e34:
        t0, t1, cat = r2, r0, 6
        t2 = t3 = t4 = 0
    elif e01 and e12:
        t0, t1, t2, cat = r0, r3, r4, 3
        t3 = t4 = 0
    elif e12 and e23:
        t0, t1, t2, cat = r1, r0, r4, 3
        t3 = t4 = 0
    elif e23 and e34:
        t0, t1, t2, cat = r2, r0, r1, 3
        t3 = t4 = 0
    elif e01 and e23:
        t0, t1, t2, cat = r0, r2, r4, 2
        t3 = t4 = 0
    elif e01 and e34:
        t0, t1, t2, cat = r0, r3, r2, 2
        t3 = t4 = 0
    elif e12 and e34:
        t0, t1, t2, cat = r1, r3, r0, 2
        t3 = t4 = 0
    elif e01:
        t0, t1, t2, t3, cat = r0, r2, r3, r4, 1
        t4 = 0
    elif e12:
        t0, t1, t2, t3, cat = r1, r0, r3, r4, 1
        t4 = 0
    elif e23:
        t0, t1, t2, t3, cat = r2, r0, r1, r4, 1
        t4 = 0
    else:
        t0, t1, t2, t3, cat = r3, r0, r1, r2, 1
        t4 = 0
    return (cat << 20) | (t0 << 16) | (t1 << 12) | (t2 << 8) | (t3 << 4) | t4


@njit(cache=True)
def omaha_score(hand, board):
    """Best score using exactly 2 of the 4 hole cards and exactly 3 of the 5 board cards."""
    best = 0
    for p in range(6):
        h0 = hand[HAND_PAIRS[p, 0]]
        h1 = hand[HAND_PAIRS[p, 1]]
        for t in range(10):
            s = score5(h0, h1, board[BOARD_TRIPLES[t, 0]], board[BOARD_TRIPLES[t, 1]],
                       board[BOARD_TRIPLES[t, 2]])
            if s > best:
                best = s
    return best


def category_counts():
    """How many of the 2,598,960 five-card hands fall in each category."""
    return _category_counts()


@njit(cache=True)
def _category_counts():
    counts = np.zeros(9, dtype=np.int64)
    for a in range(52):
        for b in range(a + 1, 52):
            for c in range(b + 1, 52):
                for d in range(c + 1, 52):
                    for e in range(d + 1, 52):
                        counts[score5(a, b, c, d, e) >> 20] += 1
    return counts
