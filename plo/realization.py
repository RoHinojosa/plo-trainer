"""The realization factor of the flop value: how often each hand class makes (or nearly makes) the nuts.

A hand "makes the nuts" on a board when its score is in the top 1% of all four-card hands that
could be held on that board. The factor for each class comes from a row of config.toml:

- three values (flop value v0, Baseline v1): classes are split into three tiers (low / mid / high)
  by that frequency on 400 boards, weighted by how many hands each class stands for, and each tier
  gets one value. Hands near a cut-off can jump a whole tier with a different set of boards.
- four values (flop value v0.1): the factor is a straight line between the four values, placed at
  nut percentile 0, 1/3, 2/3 and 1, from 100,000 boards. No steps, so a better frequency estimate
  only nudges a hand's factor.
"""
import itertools
from functools import cache
from pathlib import Path

import numpy as np
from numba import njit, prange

from plo.evaluator import omaha_score
from plo.hands import classes

TOP_SHARE = 0.01
SEED = 2026
BOARDS = 400                 # v0 tiers
BOARDS_SMOOTH = 100_000      # v0.1 percentiles (about 5 minutes once, then cached)
DATA = Path(__file__).resolve().parent.parent / "data"
# The file names carry the settings, so changing one makes a new file instead of reusing a stale one.
# Flop value v0 (Baseline v1) is 400 boards, top 1%, seed 2026 (the same tiers as the older nut_tiers.npy).
CACHE = DATA / f"nut_tiers-{BOARDS}boards-top{TOP_SHARE:g}-seed{SEED}.npy"
KNOTS = np.array([0.0, 1 / 3, 2 / 3, 1.0])


def freq_file(boards=BOARDS_SMOOTH, seed=SEED):
    return DATA / f"nut_freq-{boards}boards-top{TOP_SHARE:g}-seed{seed}.npy"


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


def _nut_frequency(n_boards, seed):
    rng = np.random.default_rng(seed)
    boards = np.array([rng.choice(52, 5, replace=False) for _ in range(n_boards)], dtype=np.int64)
    all_hands = np.array(list(itertools.combinations(range(52), 4)), dtype=np.int64)
    reps, _ = classes()
    return _strong_share(reps.astype(np.int64), boards, _thresholds(boards, all_hands, TOP_SHARE))


def nut_frequency(boards=BOARDS_SMOOTH, seed=SEED):
    """Share of boards on which each of the 16,432 hand classes makes a top-1% hand (cached on disk)."""
    path = freq_file(boards, seed)
    if path.exists():
        return np.load(path)
    freq = _nut_frequency(boards, seed)
    path.parent.mkdir(exist_ok=True)
    np.save(path, freq)
    return freq


def nut_percentile(freq):
    """Weighted mid-rank of each class's nut frequency, in [0, 1]. Classes with equal frequency share one value."""
    _, weights = classes()
    w = weights.astype(np.float64) / weights.sum()
    values, group = np.unique(freq, return_inverse=True)
    group_w = np.bincount(group, weights=w, minlength=len(values))
    below = np.cumsum(group_w) - group_w
    return (below + group_w / 2)[group]


@cache
def nut_tiers():
    """Tier 0, 1 or 2 for each of the 16,432 hand classes (int8), flop value v0."""
    if CACHE.exists():
        return np.load(CACHE)
    freq = _nut_frequency(BOARDS, SEED)
    _, weights = classes()
    order = np.argsort(freq, kind="stable")
    cum = np.cumsum(weights[order]) / weights.sum()
    tiers = np.zeros(len(freq), np.int8)
    tiers[order[cum > 1 / 3]] = 1
    tiers[order[cum > 2 / 3]] = 2
    CACHE.parent.mkdir(exist_ok=True)
    np.save(CACHE, tiers)
    return tiers


def version(oop, ip):
    if len(oop) == len(ip) == 3:
        return "v0"
    if len(oop) == len(ip) == len(KNOTS):
        return "v0.1"
    raise SystemExit(f"realization rows need 3 values (v0 tiers) or 4 (v0.1 straight lines), got {oop} and {ip}")


def factors(oop, ip):
    """Realization factor per hand class, shape (2, 16432): row 0 out of position, row 1 in position."""
    if version(oop, ip) == "v0":
        return np.array([oop, ip], np.float64)[:, nut_tiers()]
    p = nut_percentile(nut_frequency())
    return np.array([np.interp(p, KNOTS, oop), np.interp(p, KNOTS, ip)])


def source(oop, ip):
    """What the factors were built from, for a solve's provenance."""
    v = version(oop, ip)
    boards, path = (BOARDS, CACHE) if v == "v0" else (BOARDS_SMOOTH, freq_file())
    return dict(version=v, oop=list(oop), ip=list(ip), boards=boards, top_share=TOP_SHARE, seed=SEED,
                file=path.name)
