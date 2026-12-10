"""Flop value v0: how often each hand class makes (or nearly makes) the nuts.

A hand "makes the nuts" on a board when its score is in the top 1% of all four-card hands that
could be held on that board. Classes are split into three tiers (low / mid / high) by that
frequency, weighted by how many hands each class stands for. The tier picks a column of the
realization table in config.toml.
"""
import itertools
from functools import cache
from pathlib import Path

import numpy as np
from numba import njit, prange

from plo.evaluator import omaha_score
from plo.hands import classes

BOARDS = 400
TOP_SHARE = 0.01
SEED = 2026
# The file name carries the settings, so changing one makes a new file instead of reusing stale tiers.
# Flop value v0 (Baseline v1) is 400 boards, top 1%, seed 2026 (the same tiers as the older nut_tiers.npy).
CACHE = Path(__file__).resolve().parent.parent / "data" / f"nut_tiers-{BOARDS}boards-top{TOP_SHARE:g}-seed{SEED}.npy"


@njit(parallel=True, cache=True)
def _thresholds(boards, all_hands, share):
    """For each board, the score a hand needs to be in the top `share` of hands that fit the board."""
    out = np.zeros(len(boards), np.int64)
    for b in prange(len(boards)):
        board = boards[b]
        scores = np.empty(len(all_hands), np.int64)
        m = 0
        for h in range(len(all_hands)):
            hand = all_hands[h]
            clash = False
            for c in hand:
                for d in board:
                    if c == d:
                        clash = True
            if not clash:
                scores[m] = omaha_score(hand, board)
                m += 1
        top = np.sort(scores[:m])
        out[b] = top[m - max(1, int(m * share))]
    return out


@njit(parallel=True, cache=True)
def _strong_share(reps, boards, thr):
    out = np.zeros(len(reps))
    for i in prange(len(reps)):
        hits = 0
        seen = 0
        for b in range(len(boards)):
            clash = False
            for c in reps[i]:
                for d in boards[b]:
                    if c == d:
                        clash = True
            if not clash:
                seen += 1
                if omaha_score(reps[i], boards[b]) >= thr[b]:
                    hits += 1
        out[i] = hits / max(seen, 1)
    return out


@cache
def nut_tiers():
    """Tier 0, 1 or 2 for each of the 16,432 hand classes (int8)."""
    if CACHE.exists():
        return np.load(CACHE)
    rng = np.random.default_rng(SEED)
    boards = np.array([rng.choice(52, 5, replace=False) for _ in range(BOARDS)], dtype=np.int64)
    all_hands = np.array(list(itertools.combinations(range(52), 4)), dtype=np.int64)
    reps, weights = classes()
    freq = _strong_share(reps.astype(np.int64), boards, _thresholds(boards, all_hands, TOP_SHARE))
    order = np.argsort(freq, kind="stable")
    cum = np.cumsum(weights[order]) / weights.sum()
    tiers = np.zeros(len(reps), np.int8)
    tiers[order[cum > 1 / 3]] = 1
    tiers[order[cum > 2 / 3]] = 2
    CACHE.parent.mkdir(exist_ok=True)
    np.save(CACHE, tiers)
    return tiers
