"""M3: one heads-up postflop line over every flop, with hand groups, in the sampled engine."""
import numpy as np
import pytest
from numba import njit

from plo import groups, kernel, solver, tables
from plo.hands import class_table
from plo.evaluator import omaha_score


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


def test_board_memory_adds_board_classes_and_deals_only_the_chosen_flops(boards):
    """M3b: flop and turn classes per stored board, the river class from the five cards, and a flop subset."""
    from plo import texture
    ctab = class_table()
    (fb, _), (tb, _) = boards
    fclass = (np.arange(len(fb)) % 5).astype(np.int32)
    tclass = (np.arange(len(tb)) % 7).astype(np.int32)
    flops = np.array([[0, 5, 10], [20, 33, 51]], np.int64)
    memory = (fclass, tclass, np.array([texture.RIVER_BOTH]), np.array([1.0, 4.0]), flops)
    cards = kernel.card_data(ctab, line=tables.line_data(np.full((2, 16432), 0.5), *boards), memory=memory)
    got, rivers = deals(cards, 400)
    seen = set()
    for cls, before, river, hole, board, score in got:
        flop = tuple(sorted(board[:3]))
        assert flop in {tuple(f) for f in flops}
        seen.add(flop)
        assert len(set(hole.ravel()) | set(board)) == 13
        cid, places = fb.place(np.array(flop), hole)
        tid, tplaces = tb.place(np.sort(board[:4]), hole)
        rc = tclass[tid] * texture.RIVER_TEXTURES + texture.river_texture(board)
        want = np.empty(2, np.int64)
        groups.river_play(board, hole, want, np.zeros((52, 52), np.int64))
        for p in (0, 1):
            assert cls[p] == fclass[cid] * 256 + places[p] % 256
            assert before[0, p] == tclass[tid] * 256 + tplaces[p] % 256
            assert before[1, p] == -1 - rc and river[p] == rc * 256 + want[p]
    assert len(seen) == 2


@njit
def _seed(s):
    np.random.seed(s)


def test_subgame_columns_follow_the_group_maps():
    from plo import subgame
    bb, btn, _ = subgame.btn_vs_bb_ranges()
    sub = subgame.make("Ks 7d 2c", [bb, btn], 7.5, (3.5, 3.5), 30.0, size=200, seed=1)
    H = sub.size
    rng = np.random.default_rng(0)
    maps = np.zeros((3, 2, H * 42), np.int64)
    maps[0, :, :H] = rng.integers(0, 50, (2, H))
    maps[1, :, :H * 7] = rng.integers(0, 50, (2, H * 7))
    maps[2] = rng.integers(0, 50, (2, H * 42))
    plain, grouped = sub.card_data(), sub.card_data(maps)
    for cards in (plain, grouped):
        _seed(5)                                         # the engine's random numbers are numba's own
        cls, cls2 = np.zeros(2, np.int64), np.zeros((2, 2), np.int64)
        out = []
        for _ in range(200):
            kernel.deal(kernel.SUBGAME, 2, 1, np.arange(52), cards, cls, cls2, np.zeros((1, 2), np.int64),
                        np.zeros(5, np.int64), np.zeros(4, np.int64))
            out.append((cls.copy(), cls2.copy()))
        if cards is plain:
            ref = out
    for (c0, d0), (c1, d1) in zip(ref, out):
        for p in (0, 1):
            assert c1[p] == maps[0, p, c0[p]] and d1[0, p] == maps[1, p, d0[0, p]] and d1[1, p] == maps[2, p, d0[1, p]]


def test_river_memory_of_the_hands_own_turn_level(boards):
    from plo import texture
    (fb, _), (tb, _) = boards
    levels = (np.arange(256) * 7) % texture.HAND_LEVELS
    memory = (np.zeros(0, np.int32), np.zeros(0, np.int32), np.array([texture.RIVER_HAND] + list(levels)),
              np.zeros(0), np.zeros((0, 3), np.int64))
    cards = kernel.card_data(class_table(), line=tables.line_data(np.full((2, 16432), 0.5), *boards), memory=memory)
    got, _ = deals(cards, 200)
    for cls, before, river, hole, board, score in got:
        want = np.empty(2, np.int64)
        groups.river_play(board, hole, want, np.zeros((52, 52), np.int64))
        for p in (0, 1):
            assert river[p] == levels[before[0, p]] * 256 + want[p]


def test_three_player_line_deals_follow_each_range_and_groups_come_from_the_tables(boards):
    """M4: the line deal for three players (SB, BB, BTN after the flop)."""
    ctab = class_table()
    (fb, _), (tb, _) = boards
    ranges = np.zeros((3, 16432))
    ranges[0, :5000], ranges[1, 5000:11000], ranges[2, 11000:] = 1.0, 1.0, 1.0
    cards = kernel.card_data(ctab, line=tables.line_data(ranges, *boards))
    deck, board, tmp = np.arange(52), np.zeros(5, np.int64), np.zeros(4, np.int64)
    cls, cls2, scores = np.zeros(3, np.int64), np.zeros((2, 3), np.int64), np.zeros((1, 3), np.int64)
    lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(3, np.int64), np.zeros(1, np.int64))
    key = lambda h: ((h[0] * 52 + h[1]) * 52 + h[2]) * 52 + h[3]
    for _ in range(200):
        kernel.deal(kernel.LINE, 3, 1, deck, cards, cls, cls2, scores, board, tmp)
        before = cls2.copy()
        river = [kernel.column(2, p, cls, cls2, lazy) for p in range(3)]
        hole = deck[:12].reshape(3, 4).copy()
        assert len(set(hole.ravel()) | set(board)) == 17
        c = [ctab[key(np.sort(h))] for h in hole]
        assert c[0] < 5000 <= c[1] < 11000 <= c[2]
        want = np.empty(3, np.int64)
        groups.river_play(board, hole, want, np.zeros((52, 52), np.int64))
        for p in range(3):
            assert cls[p] == fb.place(board[:3], [hole[p]])[1][0] % 256
            assert before[0, p] == tb.place(board[:4], [hole[p]])[1][0] % 256
            assert river[p] == want[p]
            assert scores[0, p] == omaha_score(hole[p], board)


def test_kuhn_cards_keep_the_same_column_on_every_postflop_street():
    from plo import postflop, smallgames
    f = postflop.flat(10.5, [3.5] * 3, 30.0, 4, **postflop.MULTIWAY)
    s = solver.small_game(f, kernel.KUHN, seed=2)
    s.run(2_000_000, chunks=8)
    pn = smallgames.per_node(f, s.average())
    gains = [smallgames.best_response_gain(f, pn, smallgames.kuhn3_deals, p) for p in range(3)]
    assert min(gains) >= -1e-9 and sum(gains) < 0.05 * 10.5
