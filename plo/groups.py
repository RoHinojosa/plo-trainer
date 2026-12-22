"""Hand groups ("buckets") per street (POSTFLOP_PLAN.md 1b, M2).

A hand's group on a street depends only on the board and its own four cards, and is computed over every
possible hand on that board (not just the hands in some range), as the full solve will use it:

- River: the hand's strength, the share of all four-card hands on this board it beats (ties count half),
  cut into B equal-sized levels. Card removal between the two players is ignored.
- Turn and flop: the hand's distribution of river strength over every river (turn) or every turn-and-river
  runout (flop), as a cumulative histogram of LEVELS bins, grouped by k-means into B groups.

A four-card hand's best score with exactly two of its cards is the best of its six two-card pairs, each
scored with its best three board cards; so each board scores its 1,081 or so live pairs once, and every
hand is six lookups.
"""
import itertools

import numpy as np
from numba import njit

from plo.evaluator import BOARD_TRIPLES, HAND_PAIRS, score5

LEVELS = 50


def live_hands(board):
    """All four-card hands avoiding the board, in ascending card order (so their keys are sorted)."""
    live = [c for c in range(52) if c not in set(int(x) for x in board)]
    return np.array(list(itertools.combinations(live, 4)), np.int64)


def keys(hands):
    h = np.sort(np.asarray(hands, np.int64), axis=-1)
    return ((h[..., 0] * 52 + h[..., 1]) * 52 + h[..., 2]) * 52 + h[..., 3]


@njit(cache=True)
def _pair_table(board):
    """(52, 52) best score of each two-card pair with exactly three of the five board cards."""
    used = np.zeros(52, np.bool_)
    for c in board:
        used[c] = True
    t = np.zeros((52, 52), np.int64)
    for a in range(52):
        if used[a]:
            continue
        for b in range(a + 1, 52):
            if used[b]:
                continue
            best = 0
            for k in range(10):
                s = score5(a, b, board[BOARD_TRIPLES[k, 0]], board[BOARD_TRIPLES[k, 1]], board[BOARD_TRIPLES[k, 2]])
                if s > best:
                    best = s
            t[a, b] = best
            t[b, a] = best
    return t


@njit(cache=True)
def _strength(hands, board, out):
    """Strength (0..1) of each hand not touching the board; hands touching it get -1."""
    t = _pair_table(board)
    n = hands.shape[0]
    score = np.full(n, -1, np.int64)
    m = 0
    for i in range(n):
        ok = True
        for q in range(4):
            for c in board:
                if hands[i, q] == c:
                    ok = False
        if not ok:
            continue
        best = 0
        for p in range(6):
            s = t[hands[i, HAND_PAIRS[p, 0]], hands[i, HAND_PAIRS[p, 1]]]
            if s > best:
                best = s
        score[i] = best
        m += 1
    order = np.argsort(score)
    first = n - m                                   # the -1 rows sort first
    i = first
    while i < n:
        j = i
        while j + 1 < n and score[order[j + 1]] == score[order[i]]:
            j += 1
        mid = ((i - first) + (j - first) + 1) / 2.0 / m     # share beaten, ties half
        for k in range(i, j + 1):
            out[order[k]] = mid
        i = j + 1
    for k in range(first):
        out[order[k]] = -1.0


def river_strength(board, hands=None):
    """Strength of each hand on a five-card board; `hands` defaults to every live hand."""
    board = np.asarray(board, np.int64)
    every = live_hands(board)                       # strength is relative to every live hand
    full = np.empty(len(every))
    _strength(every, board, full)
    return full if hands is None else lookup(every, full, hands)


def river_groups(board, hands, B):
    return np.minimum((river_strength(board, hands) * B).astype(np.int64), B - 1)


@njit(cache=True)
def _histograms(hands, board, cards, out, scratch):
    """Add each hand's river-strength level, for every completion of `board` by two of `cards` (flop) or one
    (turn), to out (n, LEVELS)."""
    nb = board.shape[0]
    full = np.empty(5, np.int64)
    full[:nb] = board
    nc = cards.shape[0]
    if nb == 4:
        for i in range(nc):
            full[4] = cards[i]
            _strength(hands, full, scratch)
            for h in range(hands.shape[0]):
                if scratch[h] >= 0:
                    out[h, min(int(scratch[h] * LEVELS), LEVELS - 1)] += 1
    else:
        for i in range(nc):
            for j in range(i + 1, nc):
                full[3] = cards[i]
                full[4] = cards[j]
                _strength(hands, full, scratch)
                for h in range(hands.shape[0]):
                    if scratch[h] >= 0:
                        out[h, min(int(scratch[h] * LEVELS), LEVELS - 1)] += 1


def features(board):
    """Every live hand on a flop or turn, and its cumulative histogram of river strength (n, LEVELS)."""
    board = np.asarray(board, np.int64)
    hands = live_hands(board)
    rest = np.array([c for c in range(52) if c not in set(board.tolist())], np.int64)
    hist = np.zeros((len(hands), LEVELS))
    _histograms(hands, board, rest, hist, np.empty(len(hands)))
    cdf = np.cumsum(hist, axis=1)
    return hands, (cdf / cdf[:, -1:]).astype(np.float32)


def kmeans(x, k, weight=None, iterations=30, seed=0, chunk=16384):
    """Weighted k-means (squared distance), k-means++ start. Returns (labels, centers, within-group sum)."""
    rng = np.random.default_rng(seed)
    n = len(x)
    w = np.ones(n) if weight is None else np.asarray(weight, np.float64)
    k = min(k, n)
    # k-means++ seeding
    centers = np.empty((k, x.shape[1]), np.float32)
    centers[0] = x[rng.choice(n, p=w / w.sum())]
    d2 = ((x - centers[0]) ** 2).sum(axis=1).astype(np.float64)
    for c in range(1, k):
        p = w * d2
        centers[c] = x[rng.choice(n, p=p / p.sum())] if p.sum() > 0 else x[rng.integers(n)]
        d2 = np.minimum(d2, ((x - centers[c]) ** 2).sum(axis=1))
    xx = (x.astype(np.float64) ** 2).sum(axis=1)
    labels = np.zeros(n, np.int64)
    for _ in range(iterations):
        cc = (centers.astype(np.float64) ** 2).sum(axis=1)
        dist = np.empty(n)
        for s in range(0, n, chunk):
            d = cc[None, :] - 2.0 * (x[s:s + chunk] @ centers.T)
            labels[s:s + chunk] = d.argmin(axis=1)
            dist[s:s + chunk] = d[np.arange(len(d)), labels[s:s + chunk]] + xx[s:s + chunk]
        tot = np.bincount(labels, weights=w, minlength=k)
        new = np.stack([np.bincount(labels, weights=w * x[:, j], minlength=k) for j in range(x.shape[1])], axis=1)
        empty = tot == 0
        new[~empty] /= tot[~empty, None]
        if empty.any():                              # restart empty groups at the worst-fitted points
            far = np.argsort(-w * dist)[:empty.sum()]
            new[empty] = x[far]
        moved = np.abs(new - centers).max()
        centers = new.astype(np.float32)
        if moved < 1e-6:
            break
    return labels, centers, float((w * np.maximum(dist, 0)).sum())


def cluster(hands, feats, B, seed=0):
    """Groups for every live hand from their features; identical features (suit-swapped hands) are clustered once."""
    uniq, inverse, counts = np.unique(feats, axis=0, return_inverse=True, return_counts=True)
    labels, _, _ = kmeans(uniq, B, weight=counts, seed=seed)
    return labels[inverse.ravel()]


def lookup(all_hands, labels, hands):
    idx = np.searchsorted(keys(all_hands), keys(hands))
    assert np.array_equal(keys(all_hands)[idx], keys(hands))
    return labels[idx]


def for_subgame(sub, B, seed=0, cache=None, river="exact"):
    """Group ids of a subgame's hands (plo/subgame.py), per player: [flop (1, H), turn (7, H), river (42, H)],
    in the exact solver's chance order. `river`: "exact" (share of four-card hands beaten) or "fast" (the
    cheap measure, `river_strength_fast`). `cache` (a dict) keeps features and strengths between calls."""
    from plo import subgame as sg
    cache = {} if cache is None else cache

    def flop_or_turn(board):
        key = tuple(int(c) for c in board)
        if key not in cache:
            cache[key] = features(board)
        if (key, B, seed) not in cache:
            cache[key, B, seed] = cluster(*cache[key], B, seed)
        return cache[key][0], cache[key, B, seed]

    def river_level(board, hands):
        if river == "fast":
            x = river_strength_fast(board, hands)
        elif river == "play":
            assert B == STRENGTH_LEVELS * BLOCKER_LEVELS
            out = np.empty(len(hands), np.int64)
            river_play(np.asarray(board, np.int64), np.asarray(hands, np.int64), out, np.zeros((52, 52), np.int64))
            return out
        elif river == "blockers":
            key = ("river",) + tuple(int(c) for c in board)
            if key not in cache:
                cache[key] = (live_hands(board), river_strength(board))
            level = np.minimum((lookup(*cache[key], hands) * (B // 4)).astype(np.int64), B // 4 - 1)
            return level * 4 + river_blocker_levels(board, hands)
        else:
            key = ("river",) + tuple(int(c) for c in board)
            if key not in cache:
                cache[key] = (live_hands(board), river_strength(board))
            x = lookup(*cache[key], hands)
        return np.minimum((x * B).astype(np.int64), B - 1)

    flop = np.asarray(sub.flop, np.int64)
    out = []
    for p in (0, 1):
        hands = sub.hands[p]
        turn = [lookup(*flop_or_turn(np.append(flop, sub.runout[t])), hands) for t in range(sg.TURNS)]
        riv = [river_level(sub.board(b), hands) for b in range(sg.BOARDS)]
        out.append([lookup(*flop_or_turn(flop), hands)[None], np.stack(turn), np.stack(riv)])
    return out


@njit(cache=True)
def _fast_strength(hands, board, out):
    """The cheap river measure the full solve computes during play: the share s of the live two-card holdings
    that the hand's best pair beats (ties half), mapped to s ** 6, which is about the share of four-card hands
    beaten if a hand's six pairs were independent. One board costs about 11,000 five-card scores."""
    t = _pair_table(board)
    used = np.zeros(52, np.bool_)
    for c in board:
        used[c] = True
    pairs = np.empty(1081, np.int64)
    m = 0
    for a in range(52):
        for b in range(a + 1, 52):
            if not used[a] and not used[b]:
                pairs[m] = t[a, b]
                m += 1
    pairs = np.sort(pairs[:m])
    for i in range(hands.shape[0]):
        best = 0
        for p in range(6):
            s = t[hands[i, HAND_PAIRS[p, 0]], hands[i, HAND_PAIRS[p, 1]]]
            if s > best:
                best = s
        lo = np.searchsorted(pairs, best, side="left")
        hi = np.searchsorted(pairs, best, side="right")
        out[i] = ((lo + hi) / 2.0 / m) ** 6


def river_strength_fast(board, hands):
    out = np.empty(len(hands))
    _fast_strength(np.asarray(hands, np.int64), np.asarray(board, np.int64), out)
    return out


TOP = 0.05          # the opponent's strongest holdings, for the blocker measure


@njit(cache=True)
def _blockers(hands, board, out):
    """Share of the strongest TOP of the live two-card holdings that hold one of the hand's cards: how much
    of the opponent's best hands this hand removes. Uses the same pair scores as the cheap river measure."""
    t = _pair_table(board)
    used = np.zeros(52, np.bool_)
    for c in board:
        used[c] = True
    scores = np.empty(1081, np.int64)
    m = 0
    for a in range(52):
        for b in range(a + 1, 52):
            if not used[a] and not used[b]:
                scores[m] = t[a, b]
                m += 1
    cut = np.sort(scores[:m])[int(m * (1.0 - TOP))]
    per_card = np.zeros(52)
    n_top = 0
    for a in range(52):
        for b in range(a + 1, 52):
            if not used[a] and not used[b] and t[a, b] >= cut:
                per_card[a] += 1
                per_card[b] += 1
                n_top += 1
    for i in range(hands.shape[0]):
        x = 0.0
        for q in range(4):
            x += per_card[hands[i, q]]
        for p in range(6):                           # a top holding made of two of our cards was counted twice
            a, b = hands[i, HAND_PAIRS[p, 0]], hands[i, HAND_PAIRS[p, 1]]
            if t[a, b] >= cut:
                x -= 1
        out[i] = x / n_top


def river_blocker_levels(board, hands, levels=4):
    """Blocker level 0..levels-1 of each hand: equal shares of all live hands on this board, ties together."""
    board = np.asarray(board, np.int64)
    every = live_hands(board)
    x = np.empty(len(every))
    _blockers(every, board, x)
    s = np.sort(x)
    mine = lookup(every, x, hands)
    mid = (np.searchsorted(s, mine, "left") + np.searchsorted(s, mine, "right")) / 2.0 / len(s)
    return np.minimum((mid * levels).astype(np.int64), levels - 1)


STRENGTH_LEVELS, BLOCKER_LEVELS = 64, 4      # river groups during play: 64 x 4 = 256 (owner, 2026-12-12)


@njit(cache=True)
def river_play(board, hands, out, t):
    """River groups as the full solve computes them during play, for the hands given (any number), into out.
    Group = strength level * 4 + blocker level.
    - Strength: the cheap measure (`_fast_strength`) in 64 equal levels.
    - Blockers: the sum, over the hand's four cards, of how many of the strongest TOP of the live two-card
      holdings use that card, cut into 4 equal shares of all live four-card hands on this board. The share
      is exact: the number of four-card hands with each sum is counted by going through the live cards once.
    `t` is a (52, 52) scratch array for the pair scores. About one pair-score table per board."""
    used = np.zeros(52, np.bool_)
    for c in board:
        used[c] = True
    pairs = np.empty(1081, np.int64)
    m = 0
    for a in range(52):
        if used[a]:
            continue
        for b in range(a + 1, 52):
            if used[b]:
                continue
            best = 0
            for k in range(10):
                s = score5(a, b, board[BOARD_TRIPLES[k, 0]], board[BOARD_TRIPLES[k, 1]], board[BOARD_TRIPLES[k, 2]])
                if s > best:
                    best = s
            t[a, b] = best
            t[b, a] = best
            pairs[m] = best
            m += 1
    srt = np.sort(pairs[:m])
    cut = srt[int(m * (1.0 - TOP))]
    per_card = np.zeros(52, np.int64)
    for a in range(52):
        if used[a]:
            continue
        for b in range(a + 1, 52):
            if not used[b] and t[a, b] >= cut:
                per_card[a] += 1
                per_card[b] += 1
    top = 4 * per_card.max() + 1
    ways = np.zeros((5, top), np.float64)          # ways[k, s]: k-card sets of live cards with blocker sum s
    ways[0, 0] = 1.0
    for c in range(52):
        if used[c]:
            continue
        v = per_card[c]
        for k in range(4, 0, -1):
            for s in range(top - 1, v - 1, -1):
                ways[k, s] += ways[k - 1, s - v]
    below = np.zeros(top + 1)
    for s in range(top):
        below[s + 1] = below[s] + ways[4, s]
    total = below[top]
    for i in range(hands.shape[0]):
        best = 0
        x = 0
        for p in range(6):
            s = t[hands[i, HAND_PAIRS[p, 0]], hands[i, HAND_PAIRS[p, 1]]]
            if s > best:
                best = s
        for q in range(4):
            x += per_card[hands[i, q]]
        lo = np.searchsorted(srt, best, side="left")
        hi = np.searchsorted(srt, best, side="right")
        level = min(int(((lo + hi) / 2.0 / m) ** 6 * STRENGTH_LEVELS), STRENGTH_LEVELS - 1)
        share = (below[x] + ways[4, x] / 2.0) / total
        out[i] = level * BLOCKER_LEVELS + min(int(share * BLOCKER_LEVELS), BLOCKER_LEVELS - 1)
