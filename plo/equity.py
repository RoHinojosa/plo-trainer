"""Heads-up equity for two four-card hands, by exact enumeration or by sampling runouts.

Equity = (wins + half of ties) / runouts. `board` holds 0 to 5 known cards.
"""
import numpy as np
from numba import njit

from plo.evaluator import omaha_score


@njit(cache=True)
def _outcome(a, b, board):
    sa, sb = omaha_score(a, board), omaha_score(b, board)
    return 1.0 if sa > sb else (0.5 if sa == sb else 0.0)


@njit(cache=True)
def _remaining(a, b, board, known):
    dead = np.zeros(52, dtype=np.bool_)
    for c in a:
        dead[c] = True
    for c in b:
        dead[c] = True
    for i in range(known):
        dead[board[i]] = True
    return np.flatnonzero(~dead)


@njit(cache=True)
def equity_exact(a, b, flop_or_more):
    """Every runout. Needs a board of at least 3 cards (flop: 990 runouts)."""
    known = len(flop_or_more)
    board = np.zeros(5, dtype=np.int64)
    board[:known] = flop_or_more
    rest = _remaining(a, b, board, known)
    n, total, runs = len(rest), 0.0, 0
    if known == 5:
        return _outcome(a, b, board)
    if known == 4:
        for i in range(n):
            board[4] = rest[i]
            total += _outcome(a, b, board)
            runs += 1
        return total / runs
    for i in range(n):
        board[3] = rest[i]
        for j in range(i + 1, n):
            board[4] = rest[j]
            total += _outcome(a, b, board)
            runs += 1
    return total / runs


@njit(cache=True)
def equity_sampled(a, b, known_board, samples, seed):
    """Random runouts; works from any board size, including an empty one (preflop)."""
    np.random.seed(seed)
    known = len(known_board)
    board = np.zeros(5, dtype=np.int64)
    board[:known] = known_board
    rest = _remaining(a, b, board, known)
    n, need, total = len(rest), 5 - known, 0.0
    for _ in range(samples):
        for i in range(need):                      # partial shuffle: first `need` are the draw
            j = i + np.random.randint(n - i)
            rest[i], rest[j] = rest[j], rest[i]
            board[known + i] = rest[i]
        total += _outcome(a, b, board)
    return total / samples
