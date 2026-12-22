"""Board memory for grouped strategies (POSTFLOP_PLAN.md M3b).

A grouped strategy on its own knows only the hand's group on the current street. Board memory adds a class
of the board, so a decision's column is class * GROUPS + group:

- flop: a texture class per stored flop (k-means over each flop's share of hands in each shared flop group),
  or a weighted subset of representative flops (the flop nearest each class centre, weighted by how many
  real flops its class holds; the solve then deals only those flops);
- turn: a texture class per stored four-card board, built the same way from the turn table;
- river: computed from the five cards during play, see `river_class`.
"""
import numpy as np
from numba import njit

GROUPS = 256
FLUSH, PAIRS, STRAIGHT = 4, 4, 3
RIVER_TEXTURES = FLUSH * PAIRS * STRAIGHT        # 48

RIVER_COARSE_TEXTURES = 12
HAND_LEVELS = 16
RIVER_NONE, RIVER_TURN, RIVER_TEXTURE, RIVER_BOTH, RIVER_COARSE, RIVER_HAND = 0, 1, 2, 3, 4, 5
RIVER_MODES = {"none": RIVER_NONE, "turn": RIVER_TURN, "texture": RIVER_TEXTURE, "both": RIVER_BOTH,
               "coarse": RIVER_COARSE, "hand": RIVER_HAND}


@njit(cache=True)
def river_texture(board):
    """0..47 from the five board cards: flush (most of one suit: 2 or fewer / 3 / 4 / 5), pairing (none /
    one pair / two pair / trips or more), straight (most distinct ranks in any five-rank window, ace low
    too: 2 or fewer / 3 / 4 or more). Cards are rank * 4 + suit, rank 0 = deuce."""
    suits = np.zeros(4, np.int64)
    ranks = np.zeros(13, np.int64)
    for c in board:
        suits[c & 3] += 1
        ranks[c >> 2] += 1
    m = suits.max()
    fl = 0 if m <= 2 else min(m - 2, 3)
    pairs, trips = 0, 0
    for r in range(13):
        if ranks[r] == 2:
            pairs += 1
        elif ranks[r] >= 3:
            trips += 1
    pa = 3 if trips > 0 else min(pairs, 2)
    best = 0
    for lo in range(-1, 9):                          # windows A-5 (lo = -1, ace low) .. T-A
        k = 0
        for r in range(lo, lo + 5):
            rr = 12 if r == -1 else r
            if ranks[rr] > 0:
                k += 1
        best = max(best, k)
    st = 0 if best <= 2 else min(best - 2, 2)
    return (fl * PAIRS + pa) * STRAIGHT + st


@njit(cache=True)
def river_coarse(board):
    """0..11, a coarser river texture: flush (2 or fewer of a suit / 3 / 4 or more) × paired or not ×
    straight possible (3 or more distinct ranks in a five-rank window) or not."""
    t = river_texture(board)
    fl, pa, st = t // (PAIRS * STRAIGHT), (t // STRAIGHT) % PAIRS, t % STRAIGHT
    return (min(fl, 2) * 2 + (1 if pa > 0 else 0)) * 2 + (1 if st > 0 else 0)


@njit(cache=True)
def river_class(mode, board, turn_class, turn_group, hand_levels):
    """The river's class: none (0), the turn's board class, the river texture, turn class × texture, the
    coarse texture, or the hand's own strength on the turn (hand_levels[turn group], 16 levels)."""
    if mode == RIVER_NONE:
        return 0
    if mode == RIVER_HAND:
        return hand_levels[turn_group]
    if mode == RIVER_TURN:
        return turn_class
    if mode == RIVER_COARSE:
        return river_coarse(board)
    t = river_texture(board)
    if mode == RIVER_TEXTURE:
        return t
    return turn_class * RIVER_TEXTURES + t


def river_classes(mode, turn_classes):
    """How many river classes a mode gives, with `turn_classes` turn classes."""
    return {RIVER_NONE: 1, RIVER_TURN: turn_classes, RIVER_TEXTURE: RIVER_TEXTURES,
            RIVER_BOTH: turn_classes * RIVER_TEXTURES, RIVER_COARSE: RIVER_COARSE_TEXTURES,
            RIVER_HAND: HAND_LEVELS}[mode]


def histograms(table, chunk=256):
    """(boards, GROUPS) share of each stored board's hands in each shared group."""
    out = np.zeros((table.shape[0], GROUPS), np.float32)
    for i in range(0, table.shape[0], chunk):
        rows = np.asarray(table[i:i + chunk])
        for j, row in enumerate(rows):
            out[i + j] = np.bincount(row, minlength=GROUPS) / row.shape[0]
    return out


def classes(boards, table, k, seed=0):
    """Texture classes of a street's stored boards: (class of each stored board, representative stored board
    of each class, raw boards each class holds). Weighted by how many real boards each stored board stands for."""
    from plo import groups
    x = histograms(table)
    mult = np.bincount(boards.canon, minlength=len(boards)).astype(np.float64)
    labels, centers, _ = groups.kmeans(x, k, mult, seed=seed)
    reps = np.zeros(k, np.int64)
    for c in range(k):
        members = np.flatnonzero(labels == c)
        d = ((x[members] - centers[c]) ** 2).sum(1)
        reps[c] = members[np.argmin(d)]
    weight = np.bincount(labels, weights=mult, minlength=k)
    return labels.astype(np.int32), reps, weight


def hand_levels(local, shared, centers, counts, mult, levels=HAND_LEVELS):
    """Each shared group's level (0 = weakest) of expected river strength, cut into `levels` equal shares of
    all hands. local, shared: a street's per-board and shared group tables; centers, counts: each board's
    per-board group features and sizes (plo/tables.share); mult: real boards per stored board."""
    from plo import groups
    strength = 1.0 - centers.mean(axis=2)                     # (boards, B) mean river strength per local group
    num, den = np.zeros(GROUPS), np.zeros(GROUPS)
    for i in range(local.shape[0]):
        pair = np.unique(np.asarray(local[i]).astype(np.int64) * GROUPS + np.asarray(shared[i]))
        loc, sh = pair // GROUPS, pair % GROUPS
        w = mult[i] * counts[i, loc]
        np.add.at(num, sh, w * strength[i, loc])
        np.add.at(den, sh, w)
    s = num / np.maximum(den, 1e-12)
    order = np.argsort(s)
    cum = np.cumsum(den[order]) / den.sum()
    out = np.zeros(GROUPS, np.int64)
    out[order] = np.minimum((cum * levels - 1e-9).astype(np.int64), levels - 1)
    return out, s
