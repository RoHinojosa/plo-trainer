"""M5: preflop with the kept lines' postflop trees attached (plo/joint.py), in the sampled engine."""
import numpy as np
import pytest

from plo import config, groups, joint, kernel, smallgames, solver, tables
from plo.evaluator import omaha_score
from plo.hands import class_table
from plo.tree import Node, build


def test_joint_game_without_kept_lines_is_the_preflop_game_seed_for_seed():
    cfg = config.load()
    a = solver.preflop(cfg, seed=4)
    b = solver.joint(cfg, {}, seed=4, opts=0, widths=(16432,) * 4)
    for name in ("node_player", "node_first", "node_nact", "act_child", "term_kind", "term_pot", "term_inv"):
        np.testing.assert_array_equal(getattr(a.flat, name), getattr(b.flat, name))
    a.run(3_000, chunks=1)
    b.run(3_000, chunks=1)
    for name in ("regret", "strat", "strat_lin"):          # in slices: two full preflop solvers are 10 GB
        x, y = getattr(a, name), getattr(b, name)
        for i in range(0, len(x), 1000):
            assert np.array_equal(x[i:i + 1000], y[i:i + 1000]), (name, i)
        setattr(a, name, None)
        setattr(b, name, None)


@pytest.fixture(scope="module")
def btn_bb():
    """The 30bb tree with BTN open / BB call kept, small street widths."""
    cfg = config.load()
    endings = joint.flop_endings(build(cfg))
    open_path = next(p for _, p, _ in endings if p[:3] == ("fold",) * 3 and p[4:] == ("fold", "call"))
    t = next(t for t, p, _ in endings if p == open_path)
    flat = joint.flatten(build(cfg), 6, {t: 0}, cfg.stack_bb, (16432, 512, 256, 128))
    return cfg, flat, open_path


def test_a_kept_line_is_attached_with_its_seats_pots_and_streets(btn_bb):
    cfg, flat, path = btn_bb
    root = flat.paths[path]
    sb, bb, btn = cfg.seats.index("SB"), cfg.seats.index("BB"), cfg.seats.index("BTN")
    assert flat.node_player[root] == bb and flat.node_use2[root] == 1 and flat.node_line[root] == 0
    assert (flat.node_line >= 0).sum() == 1
    assert flat.node_out[root].tolist() == [0 if s in (bb, btn) else 1 for s in range(6)]
    assert flat.node_inv[root, sb] == 0.5 and flat.node_inv[root, bb] == 3.5
    post = np.flatnonzero(flat.node_use2 > 0)
    assert set(flat.node_player[post]) == {bb, btn}
    assert set(flat.node_use2[post]) == {1, 2, 3}
    assert flat.node_width[root] == 512 and flat.node_width[0] == 16432
    # BB checks, BTN bets pot, BB folds: BTN wins what is in the middle
    check = flat.paths[path + ("check",)]
    assert flat.node_player[check] == btn
    bet = flat.labels[flat.node_first[check] + 2]
    assert bet == "bet 7.5"
    fold = flat.act_child[flat.node_first[flat.paths[path + ("check", bet)]]]
    assert fold < 0 and flat.term_kind[-fold - 1] == 0 and flat.term_live[-fold - 1].tolist() == [0, 0, 0, 1, 0, 0]
    assert flat.term_pot[-fold - 1] == 15.0
    # pots add up everywhere; postflop showdowns score the hand's own board
    np.testing.assert_allclose(flat.term_pot, flat.term_inv.sum(axis=1))
    assert (flat.term_kind == 3).sum() > 0 and (flat.term_kind == 2).sum() == 968


def test_every_postflop_node_belongs_to_its_kept_line(btn_bb):
    _, flat, _ = btn_bb
    owner = joint.line_of_node(flat)
    np.testing.assert_array_equal(owner, np.where(flat.node_use2 > 0, 0, -1))


def test_street_sized_tables_tile_without_gaps(btn_bb):
    _, flat, _ = btn_bb
    size = flat.node_nact.astype(np.int64) * flat.node_width
    np.testing.assert_array_equal(flat.node_base[1:], np.cumsum(size)[:-1])
    assert flat.n_cells == size.sum()
    table = np.arange(flat.n_cells)
    seen = np.concatenate([flat.block(table, node).ravel() for node in range(len(flat.node_nact))])
    assert np.array_equal(np.sort(seen), table)
    node = flat.paths[btn_bb[2]]
    block = flat.block(table, node)                 # one hand's actions sit next to each other
    assert block.shape == (flat.node_nact[node], 512) and block[1, 7] == block[0, 7] + 1


def kuhn_root():
    """Three seats (BTN 0, SB 1, BB 2), blinds 0.5 / 1, stacks 30. BTN folds or raises to 3.5; then SB and BB
    fold or call."""
    def flop(inv, live):
        return Node(pot=sum(inv), live=tuple(live), kind="flop", invested=tuple(inv))

    def win(seat, inv):
        return Node(pot=sum(inv), live=(seat,), kind="fold-win", invested=tuple(inv))

    limp = Node(player=1, actions=["fold", "call"], children=[win(2, (0, 0.5, 1)), flop((0, 1, 1), (1, 2))])
    bb_after_sb_fold = Node(player=2, actions=["fold", "call"],
                            children=[win(0, (3.5, 0.5, 1)), flop((3.5, 0.5, 3.5), (0, 2))])
    bb_after_sb_call = Node(player=2, actions=["fold", "call"],
                            children=[flop((3.5, 3.5, 1), (0, 1)), flop((3.5, 3.5, 3.5), (0, 1, 2))])
    sb = Node(player=1, actions=["fold", "call"], children=[bb_after_sb_fold, bb_after_sb_call])
    return Node(player=0, actions=["fold", "raise 3.5"], children=[limp, sb])


def kuhn_kept():
    return {t: i for i, (t, _, _) in enumerate(joint.flop_endings(kuhn_root()))}


def kuhn_joint(cards=5):
    """kuhn_root with every flop played on the postflop trees, with Kuhn cards."""
    flat = joint.flatten(kuhn_root(), 3, kuhn_kept(), 30.0, (cards,) * 4)
    s = solver.small_game(flat, kernel.KUHN, seed=11)
    s.ctab = kernel.card_data(np.zeros(cards, np.int16))
    return s


def test_kuhn_cards_on_a_small_joint_game_approach_equilibrium():
    s = kuhn_joint()
    flat = s.flat
    assert (flat.term_kind == 2).sum() == 0 and len(set(flat.node_line[flat.node_line >= 0])) == 4
    deals = lambda: smallgames.kuhn_deals(3, 5)          # noqa: E731
    gains = []
    for target in (300_000, 3_000_000):
        s.run(target - s.iterations)
        pn = smallgames.per_node(flat, s.average())
        values = [smallgames.exact_value(flat, pn, deals, p) for p in range(3)]
        assert abs(sum(values)) < 1e-9                   # chips are neither made nor lost
        gains.append(sum(smallgames.best_response_gain(flat, pn, deals, p) for p in range(3)))
    assert gains[1] < 0.6 * gains[0] and gains[1] < 0.02, gains     # measured: 0.026, then 0.004


def test_joint_deal_gives_every_seat_its_groups_on_the_hands_own_board():
    fb, tb = tables.Boards("flop"), tables.Boards("turn")
    ft = np.broadcast_to((np.arange(fb.hands) % 256).astype(np.uint8), (len(fb), fb.hands))
    tt = np.broadcast_to((np.arange(tb.hands) % 256).astype(np.uint8), (len(tb), tb.hands))
    cards = kernel.card_data(class_table(), line=tables.line_data(np.ones((6, 16432)), (fb, ft), (tb, tt)))
    np.random.seed(5)
    n, K = 6, 4
    deck, board, tmp = np.arange(52), np.zeros(5, np.int64), np.zeros(4, np.int64)
    cls, cls2, scores = np.zeros(n, np.int64), np.zeros((3, n), np.int64), np.zeros((K, n), np.int64)
    lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
    for _ in range(200):
        kernel.deal(kernel.JOINT, n, K, deck, cards, cls, cls2, scores, board, tmp)
        hole = deck[:4 * n].reshape(n, 4).copy()
        assert len(set(hole.ravel()) | set(board)) == 4 * n + 5
        want = np.empty(n, np.int64)
        groups.river_play(board, hole, want, np.zeros((52, 52), np.int64))
        for p in range(n):
            assert cls2[0, p] == fb.place(np.sort(board[:3]), [hole[p]])[1][0] % 256
            assert cls2[1, p] == tb.place(np.sort(board[:4]), [hole[p]])[1][0] % 256
            assert cls2[2, p] == -1
            assert scores[0, p] == omaha_score(hole[p], board)
        river = [kernel.column(3, p, cls, cls2, lazy) for p in range(n)]
        assert river == list(want)


def test_best_response_runs_on_a_joint_game_and_reports_like_a_dense_one():
    from plo.bestresponse import best_response
    s = kuhn_joint()
    s.run(1_000_000)
    _, dense = best_response(s, 1, 200_000, 200_000, chunks=4)
    flat = s.flat
    ragged = joint.flatten(kuhn_root(), 3, kuhn_kept(), 30.0, (5, 5, 5, 6))   # one wider street: not dense
    assert not ragged.dense
    r = solver.small_game(ragged, kernel.KUHN, seed=11)
    r.ctab = s.ctab
    r.run(1_000_000)
    _, lean = best_response(r, 1, 200_000, 200_000, chunks=4)
    for rep in (dense, lean):
        assert 0.0 <= rep["coverage"]["priced_decision_share"] <= 1.0
        assert abs(rep["held_out"]["gain"]) < 5 * rep["held_out"]["ci95"] + 1.0
    assert lean["coverage"]["priced_decision_share"] > 0.5 and flat.dense


def test_a_best_response_kept_in_part_of_the_game_scores_on_the_same_deals():
    from plo.bestresponse import best_response, part_gain
    ragged = joint.flatten(kuhn_root(), 3, kuhn_kept(), 30.0, (5, 5, 5, 6))
    r = solver.small_game(ragged, kernel.KUHN, seed=11)
    r.ctab = kernel.card_data(np.zeros(5, np.int16))
    r.run(300_000)
    avg = r.average()
    pol, rep = best_response(r, 2, 200_000, 200_000, chunks=4, avg=avg)
    mine = np.flatnonzero(ragged.node_player == 2)
    whole = part_gain(r, avg, pol, mine, 2, 200_000, chunks=4)
    assert whole["gain"] == pytest.approx(rep["held_out"]["gain"], abs=1e-9)
    assert part_gain(r, avg, pol, [], 2, 200_000, chunks=4)["gain"] == 0.0
    owner = joint.line_of_node(ragged)
    pre = part_gain(r, avg, pol, mine[owner[mine] < 0], 2, 200_000, chunks=4)
    post = part_gain(r, avg, pol, mine[owner[mine] >= 0], 2, 200_000, chunks=4)
    assert pre["changed_info_sets"] + post["changed_info_sets"] == whole["changed_info_sets"]
