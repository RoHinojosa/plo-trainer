"""A small, exactly solvable heads-up postflop subgame (POSTFLOP_PLAN.md, M1).

- One flop. The turn and river come from a fixed deck of 7 other cards (7 turns x 6 rivers = 42 boards).
  No hand may hold one of those 7 cards, so the runout never depends on the players' hands. That keeps the
  exact solver exact: every hand pair sees the same 42 boards with the same chance.
- Each player's range is a weighted list of up to H hands, sampled from a preflop strategy's range for the
  line (for M1: BTN opens, the blinds fold or call, BB calls, from Baseline v2). Hand pairs that share a
  card never happen.
- Player 0 acts first after the flop (the BB), player 1 last (the BTN).
"""
import itertools
from dataclasses import dataclass

import numpy as np
from numba import njit

from plo import cards, kernel, postflop
from plo.evaluator import omaha_score
from plo.flat import Flat
from plo.hands import class_table

TURNS = kernel.SUB_TURNS
RIVERS = TURNS - 1
BOARDS = TURNS * RIVERS


@dataclass
class Subgame:
    flop: np.ndarray            # 3 cards
    runout: np.ndarray          # the 7 cards the turn and river come from
    hands: np.ndarray           # (2, H, 4) cards; rows past a player's range are padding with weight 0
    weights: np.ndarray         # (2, H) prior weight of each hand, padding 0
    valid: np.ndarray           # (H, H) float32: 1 if the two hands share no card
    scores: np.ndarray          # (2, H, 42) showdown score of each hand on each board
    pot: float
    invested: tuple
    stack: float
    removal: bool = False       # hands may hold runout cards; each board's chance then depends on both hands

    @property
    def size(self):
        return self.hands.shape[1]

    @property
    def turns(self):
        return len(self.runout)

    @property
    def boards(self):
        return self.turns * (self.turns - 1)

    def board(self, b):
        t, r = divmod(b, self.turns - 1)
        rivers = [c for i, c in enumerate(self.runout) if i != t]
        return np.array(list(self.flop) + [self.runout[t], rivers[r]], np.int64)

    def pair_cdf(self):
        w = self.weights[0][:, None] * self.weights[1][None, :] * self.valid
        return np.cumsum(w.ravel().astype(np.float64))

    def card_data(self, maps=None):
        return kernel.card_data(pair_cdf=self.pair_cdf(), score_tab=self.scores, maps=maps)

    def tree(self, **menu) -> Flat:
        return postflop.flat(self.pot, list(self.invested), self.stack, self.size * self.boards,
                             **(menu or postflop.HEADS_UP))


@njit(cache=True)
def _scores(hands, boards):
    out = np.zeros((hands.shape[0], hands.shape[1], boards.shape[0]), np.int64)
    for p in range(hands.shape[0]):
        for h in range(hands.shape[1]):
            for b in range(boards.shape[0]):
                out[p, h, b] = omaha_score(hands[p, h], boards[b])
    return out


def _sample(class_prob, dead, size, rng):
    """Sample `size` hands (with replacement) from all four-card hands avoiding `dead`, each weighted by its
    class's probability; return the distinct hands and how often each was drawn."""
    live = [c for c in range(52) if c not in set(dead)]
    hands = np.array(list(itertools.combinations(live, 4)), np.int64)
    ctab = class_table()
    cls = ctab[((hands[:, 0] * 52 + hands[:, 1]) * 52 + hands[:, 2]) * 52 + hands[:, 3]]
    w = class_prob[cls]
    pick = rng.choice(len(hands), size=size, p=w / w.sum())
    idx, count = np.unique(pick, return_counts=True)
    return hands[idx], count.astype(np.float64) / size


def make(flop, ranges, pot, invested, stack, size=2000, seed=0, turns=TURNS, removal=False):
    """`flop`: e.g. "Ks 7d 2c". `ranges`: per player, the probability that each of the 16,432 hand classes
    is in the range (player 0 acts first after the flop). `turns`: size of the runout deck. `removal`: hands
    may hold runout cards (the exact scorer then weights each board by its chance given both hands; the
    sampled engine does not support it); otherwise no hand holds one."""
    rng = np.random.default_rng(seed)
    flop = np.array(cards.parse(flop), np.int64)
    rest = np.array([c for c in range(52) if c not in set(flop)])
    runout = np.sort(rng.choice(rest, turns, replace=False))
    dead = list(flop) + ([] if removal else list(runout))
    picked = [_sample(r, dead, size, rng) for r in ranges]
    H = max(len(h) for h, _ in picked)
    hands = np.zeros((2, H, 4), np.int64)
    weights = np.zeros((2, H))
    for p, (h, w) in enumerate(picked):
        hands[p, :len(h)] = h
        hands[p, len(h):] = h[0]                     # padding: any real hand, weight 0
        weights[p, :len(h)] = w
    mask = np.zeros((2, H), np.uint64)
    for q in range(4):
        mask |= np.left_shift(np.uint64(1), hands[:, :, q].astype(np.uint64))
    valid = ((mask[0][:, None] & mask[1][None, :]) == 0).astype(np.float32)
    sub = Subgame(flop, runout, hands, weights, valid, None, pot, tuple(invested), stack, removal)
    boards = np.array([sub.board(b) for b in range(sub.boards)])
    sub.scores = _scores(hands, boards)
    return sub


def btn_vs_bb_ranges(folder="data/baseline-v2"):
    """BB's and BTN's ranges when BTN opens and BB calls (SB folds), from a solved preflop folder."""
    from plo import config, solver
    cfg = config.load()
    s = solver.preflop(cfg)
    s.load(folder)
    avg, f = s.average(), s.flat
    btn_node = f.paths[("fold",) * 3]
    j_open = next(j for j in range(f.node_nact[btn_node]) if f.labels[f.node_first[btn_node] + j].startswith("raise"))
    open_label = f.labels[f.node_first[btn_node] + j_open]
    bb_node = f.paths[("fold",) * 3 + (open_label, "fold")]
    j_call = f.labels[f.node_first[bb_node]:f.node_first[bb_node] + f.node_nact[bb_node]].index("call")
    btn = avg[f.node_first[btn_node] + j_open]
    bb = avg[f.node_first[bb_node] + j_call]
    return bb, btn, open_label


def three_way_ranges(folder="data/baseline-v2"):
    """SB's, BB's and BTN's ranges when BTN opens, SB calls and BB calls, from a solved preflop folder; in
    order of play after the flop (SB first)."""
    from plo import config, solver
    cfg = config.load()
    s = solver.preflop(cfg)
    s.load(folder)
    avg, f = s.average(), s.flat
    btn_node = f.paths[("fold",) * 3]
    j_open = next(j for j in range(f.node_nact[btn_node]) if f.labels[f.node_first[btn_node] + j].startswith("raise"))
    open_label = f.labels[f.node_first[btn_node] + j_open]
    sb_node = f.paths[("fold",) * 3 + (open_label,)]
    bb_node = f.paths[("fold",) * 3 + (open_label, "call")]

    def call(node):
        labels = f.labels[f.node_first[node]:f.node_first[node] + f.node_nact[node]]
        return avg[f.node_first[node] + labels.index("call")]
    return call(sb_node), call(bb_node), avg[f.node_first[btn_node] + j_open], open_label
