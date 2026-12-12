"""M3: one heads-up postflop line over every flop, with hand groups, in the sampled engine."""
import numpy as np
import pytest

from plo import groups, kernel, solver, tables
from plo.hands import class_table


@pytest.fixture(scope="module")
def boards():
    """Real stored boards, stand-in group tables: a hand's group is its place in the row, modulo 256."""
    fb, tb = tables.Boards("flop"), tables.Boards("turn")
    ft = np.broadcast_to((np.arange(fb.hands) % 256).astype(np.uint8), (len(fb), fb.hands))
    tt = np.broadcast_to((np.arange(tb.hands) % 256).astype(np.uint8), (len(tb), tb.hands))
    return (fb, ft), (tb, tt)


def deals(cards, count, seed=0):
    """Run kernel.deal `count` times; return each deal's groups, cards and how many river groups were needed."""
    np.random.seed(seed)
    deck, board, tmp = np.arange(52), np.zeros(5, np.int64), np.zeros(4, np.int64)
    cls, cls2, scores = np.zeros(2, np.int64), np.zeros((2, 2), np.int64), np.zeros((1, 2), np.int64)
    lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(2, np.int64), np.zeros(1, np.int64))
    out = []
    for _ in range(count):
        kernel.deal(kernel.LINE, 2, 1, deck, cards, cls, cls2, scores, board, tmp)
        before = cls2.copy()
        river = [kernel.column(2, p, cls, cls2, lazy) for p in (0, 1)]
        out.append((cls.copy(), before, river, deck[:8].reshape(2, 4).copy(), board.copy(), scores[0].copy()))
    return out, lazy[4][0]


def test_hands_follow_the_ranges_and_groups_come_from_the_tables(boards):
    ctab = class_table()
    ranges = np.zeros((2, 16432))
    ranges[0, :8000] = 1.0
    ranges[1, 8000:] = 0.5
    cards = kernel.card_data(ctab, line=tables.line_data(ranges, *boards))
    (fb, _), (tb, _) = boards
    got, rivers = deals(cards, 300)
    key = lambda h: ((h[0] * 52 + h[1]) * 52 + h[2]) * 52 + h[3]
    for cls, before, river, hole, board, score in got:
        assert ctab[key(np.sort(hole[0]))] < 8000 <= ctab[key(np.sort(hole[1]))]
        assert len(set(hole.ravel()) | set(board)) == 13
        for p in (0, 1):
            assert cls[p] == fb.place(board[:3], [hole[p]])[1][0] % 256
            assert before[1, p] == -1 and before[0, p] == tb.place(board[:4], [hole[p]])[1][0] % 256
        want = np.empty(2, np.int64)
        groups.river_play(board, hole, want, np.zeros((52, 52), np.int64))
        assert river == list(want)
    assert rivers == 300                                # once per deal, for both players


def test_the_line_solves_and_counts_its_river_groups(boards):
    ranges = np.full((2, 16432), 0.5)
    s = solver.line(ranges, *boards, seed=3)
    s.run(200_000, chunks=8)
    assert 0 < s.rivers <= s.iterations
    avg = s.average()
    f = s.flat
    for node in range(len(f.node_nact)):
        a, n = f.node_first[node], f.node_nact[node]
        assert np.allclose(avg[a:a + n].sum(axis=0), 1.0)
    assert s.strat.sum() > 0
