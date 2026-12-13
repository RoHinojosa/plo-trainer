"""M1: postflop betting trees, the exact heads-up subgame solver, and the sampled engine against it."""
import numpy as np
import pytest

from plo import postflop, solver, subgame
from plo.bestresponse import best_response
from plo.exact import Exact
from plo.hands import classes


@pytest.mark.parametrize("pot, invested, players, nodes, actions", [
    (7.5, 3.5, 2, [10, 42, 106], [26, 106, 250]),         # single-raised pot, SPR 3.5
    (6.0, 3.0, 2, [10, 54, 146], [26, 134, 338]),         # SB raise, BB call, SPR 4.5
    (2.0, 1.0, 2, [10, 86, 410], [26, 222, 1002]),        # SB limp, BB check, SPR 14.5
    (24.5, 12.0, 2, [4, 4, 4], [8, 8, 8]),                # 3-bet pot, SPR 0.73
    (10.5, 3.5, 3, [33, 93, 153], [75, 195, 315]),        # open and two calls, SPR 2.5
])
def test_postflop_tree_sizes(pot, invested, players, nodes, actions):
    menu = postflop.HEADS_UP if players == 2 else postflop.MULTIWAY
    size = postflop.size(postflop.flat(pot, [invested] * players, 30.0, 1, **menu))
    assert (size["nodes"], size["actions"]) == (nodes, actions)


def test_every_postflop_ending_pays_out_the_pot_and_no_one_puts_in_more_than_the_stack():
    f = postflop.flat(7.5, [3.5, 3.5], 30.0, 1, **postflop.HEADS_UP)
    assert np.all(f.term_inv <= 30.0 + 1e-9)
    assert np.allclose(f.term_pot - f.term_inv.sum(axis=1), 0.5)     # the SB's dead half blind
    showdown = f.term_kind == 1
    live = f.term_live[showdown] == 1
    assert np.all(live.sum(axis=1) == 2)
    # at a showdown both live players have put in the same, unless one is all-in
    inv = f.term_inv[showdown]
    assert np.all((np.abs(inv[:, 0] - inv[:, 1]) < 1e-9) | (inv.max(axis=1) >= 30.0 - 1e-9))


@pytest.fixture(scope="module")
def tiny():
    rng = np.random.default_rng(0)
    w = classes()[1].astype(np.float64)
    bb, btn = rng.random(len(w)) * 0.5, rng.random(len(w)) ** 3          # any two ranges will do
    sub = subgame.make("Ks 7d 2c", [bb, btn], 7.5, (3.5, 3.5), 30.0, size=30, seed=2)
    x = Exact(sub.tree(), sub)
    x.run(300)
    return sub, x


def test_exact_solver_converges_and_the_results_add_up(tiny):
    sub, x = tiny
    total, gains = x.nash_conv()
    assert total < 0.002 * sub.pot                                         # under 0.2% of the pot
    assert min(gains) >= -1e-6                                             # a best response never loses value
    assert x.value(0, x.strat) + x.value(1, x.strat) == pytest.approx(0.5, abs=1e-6)   # constant-sum


def test_sampled_engine_approaches_the_exact_solution(tiny):
    sub, x = tiny
    s = solver.subgame(sub, seed=4)
    s.run(1_000_000)
    early = x.nash_conv(s.average())[0]
    for _ in range(9):
        s.run(1_000_000)
    late = x.nash_conv(s.average())[0]
    assert late < 0.6 * early
    assert late < 0.06 * sub.pot
    assert x.value(0, s.average()) == pytest.approx(x.value(0, x.strat), abs=0.02 * sub.pot)


def test_sampled_best_response_stays_below_the_exact_one(tiny):
    sub, x = tiny
    s = solver.subgame(sub, seed=5)
    s.run(1_000_000)                                       # an unfinished strategy, so there is something to find
    avg = s.average()
    exact_gain = x.nash_conv(avg)[1]
    for seat in (0, 1):
        pol, r = best_response(s, seat, 2_000_000, 2_000_000, eps=0.3, avg=avg, chunks=24)
        held = r["held_out"]
        assert held["gain"] - held["ci95"] <= 100 * exact_gain[seat] + 1e-6
        # and the held-out figure estimates the found policy's exact gain
        table = avg.copy()
        f = s.flat
        for node in np.flatnonzero(f.node_player == seat):
            a, n = f.node_first[node], f.node_nact[node]
            cols = np.flatnonzero(pol[node] >= 0)
            table[a:a + n, cols] = 0.0
            table[a + pol[node, cols], cols] = 1.0
        policy_gain = x.value(seat, table) - x.value(seat, avg)
        assert abs(100 * policy_gain - held["gain"]) <= 2 * held["ci95"] + 1e-6


def _brute_value(sub, x, table):
    """Player 0's expected result when both play `table`, by walking the tree for every hand pair and every
    ordered (turn, river) the two hands leave possible, each equally likely."""
    f, T, H = x.f, sub.turns, sub.size
    total, z = 0.0, 0.0
    sig = [x._sigma(table, node, True) for node in range(len(f.node_nact))]

    def walk(node, h, b, t, pay):
        q, off, k = f.node_player[node], f.node_first[node], (0, t, b)[x.round[node]]
        v = 0.0
        for j in range(f.node_nact[node]):
            pr = sig[node][j, k, h[q]]
            ch = f.act_child[off + j]
            if pr == 0.0:
                continue
            if ch >= 0:
                v += pr * walk(ch, h, b, t, pay)
            else:
                term = -ch - 1
                pot, inv = f.term_pot[term], f.term_inv[term, 0]
                v += pr * (((pot if f.term_live[term, 0] else 0.0) - inv) if f.term_kind[term] == 0
                           else (pot / 2 - inv) + pot / 2 * pay)
        return v

    for h0 in range(H):
        for h1 in range(H):
            w = sub.weights[0, h0] * sub.weights[1, h1] * sub.valid[h0, h1]
            if w == 0:
                continue
            held = set(sub.hands[0, h0]) | set(sub.hands[1, h1])
            boards = [b for b in range(sub.boards) if not (set(sub.board(b)[3:]) & held)]
            for b in boards:
                pay = np.sign(sub.scores[0, h0, b] - sub.scores[1, h1, b])
                total += w / len(boards) * walk(0, (h0, h1), b, b // (T - 1), pay)
            z += w
    return total / z


def test_card_removal_weights_every_board_by_its_chance_given_both_hands():
    rng = np.random.default_rng(3)
    w = classes()[1].astype(np.float64)
    sub = subgame.make("Ks 7d 2c", [rng.random(len(w)), rng.random(len(w))], 7.5, (3.5, 3.5), 30.0, size=8,
                       seed=5, turns=5, removal=True)
    assert np.isin(sub.hands[:, :8], sub.runout).any()                     # some hands hold runout cards
    x = Exact(sub.tree(), sub, solve=False)
    table = rng.random((x.f.n_actions, x.f.n_columns))
    assert x.value(0, table) == pytest.approx(_brute_value(sub, x, table), abs=1e-5)
    assert x.value(0, table) + x.value(1, table) == pytest.approx(0.5, abs=1e-5)
    nc, gains = x.nash_conv(table)
    assert min(gains) >= -1e-6


def test_card_removal_changes_nothing_when_no_hand_holds_a_runout_card(tiny):
    sub, x = tiny
    sub2 = subgame.Subgame(**{**sub.__dict__, "removal": True})
    y = Exact(sub2.tree(), sub2, solve=False)
    assert y.nash_conv(x.strat)[0] == pytest.approx(x.nash_conv()[0], rel=1e-4)
    assert y.value(0, x.strat) == pytest.approx(x.value(0, x.strat), abs=1e-6)
