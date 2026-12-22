"""The sampled best-response engine against exact best responses in Kuhn (2 and 3 players) and Leduc.

Single work unit throughout: the tiny tables of these games suffer from threads writing the same cells.
Tolerances are two 95% half-widths (about four standard errors). Values are per 100 hands.
"""
import numpy as np
import pytest

from plo import kernel, smallgames
from plo.bestresponse import RARE, best_response, heights, max_decisions
from plo.solver import small_game

GAMES = {
    "kuhn2": (lambda: smallgames.kuhn_flat(2), kernel.KUHN, lambda: smallgames.kuhn_deals(2)),
    "kuhn3": (lambda: smallgames.kuhn_flat(3), kernel.KUHN, lambda: smallgames.kuhn_deals(3)),
    "leduc": (smallgames.leduc_flat, kernel.LEDUC, smallgames.leduc_deals),
}


def trained(game, deals, seed=5):
    make, code, _ = GAMES[game]
    s = small_game(make(), code, seed=seed, opts=0)
    s.linear = False
    if deals:
        s.run(deals, chunks=1)
    return s


def exact_gain(s, game, player, avg=None):
    avg = s.average() if avg is None else avg
    return 100 * smallgames.best_response_gain(s.flat, smallgames.per_node(s.flat, avg), GAMES[game][2], player)


@pytest.mark.parametrize("game", list(GAMES))
def test_held_out_gain_matches_exact_best_response_for_every_player(game):
    s = trained(game, 2_000)                       # lightly trained: clearly exploitable
    total, half_widths = 0.0, []
    for p in range(s.flat.n_players):
        exact = exact_gain(s, game, p)
        _, r = best_response(s, p, 300_000, 2_000_000, chunks=1)
        assert r["held_out"]["gain"] == pytest.approx(exact, abs=2 * r["held_out"]["ci95"] + 0.05)
        assert r["coverage"]["priced_decision_share"] == pytest.approx(1.0)
        total += r["held_out"]["gain"]
        half_widths.append(r["held_out"]["ci95"])
    nash_conv = 100 * smallgames.nash_conv(s.flat, smallgames.per_node(s.flat, s.average()), GAMES[game][2])
    assert total == pytest.approx(nash_conv, abs=2 * np.sqrt(np.sum(np.square(half_widths))) + 0.1)


def test_in_sample_estimate_stays_near_the_exact_value_so_choices_do_not_see_hidden_cards():
    # A player who could see the opponent's card would earn far more than the exact best response.
    s = trained("leduc", 2_000)
    for p in (0, 1):
        exact = exact_gain(s, "leduc", p)
        _, r = best_response(s, p, 1_000_000, 10_000, chunks=1)
        assert abs(r["in_sample"]["gain"] - exact) < 3.0


def test_finds_a_planted_leak():
    s = trained("kuhn2", 1_000_000)               # close to equilibrium
    avg = s.average().copy()
    node = s.flat.paths[("bet",)]                  # player 1 facing a bet: now always folds
    f = s.flat.node_first[node]
    avg[f], avg[f + 1] = 1.0, 0.0
    exact = exact_gain(s, "kuhn2", 0, avg)
    _, r = best_response(s, 0, 300_000, 2_000_000, avg=avg, chunks=1)
    assert exact > 10
    assert r["held_out"]["gain"] == pytest.approx(exact, abs=2 * r["held_out"]["ci95"] + 0.05)


def test_finds_a_leak_in_a_branch_the_strategy_almost_never_enters():
    s = trained("kuhn2", 1_000_000)
    avg = s.average().copy()
    root = s.flat.node_first[0]
    avg[root], avg[root + 1] = 0.99, 0.01          # player 0 almost never bets ...
    f = s.flat.node_first[s.flat.paths[("bet",)]]
    avg[f], avg[f + 1] = 1.0, 0.0                  # ... into a player 1 who always folds to a bet
    exact = exact_gain(s, "kuhn2", 0, avg)
    _, r = best_response(s, 0, 300_000, 2_000_000, avg=avg, chunks=1)
    assert r["held_out"]["gain"] == pytest.approx(exact, abs=2 * r["held_out"]["ci95"] + 0.05)
    assert r["rare_branch"]["gain"] == pytest.approx(r["held_out"]["gain"], rel=0.05)


def test_oversampling_rare_spots_does_not_bias_the_result():
    s = trained("leduc", 2_000)
    exact = exact_gain(s, "leduc", 1)
    for eps in (0.0, 0.5):
        _, r = best_response(s, 1, 300_000, 2_000_000, eps=eps, chunks=1)
        assert r["held_out"]["gain"] == pytest.approx(exact, abs=2 * r["held_out"]["ci95"] + 0.05)


def test_heights_count_later_decisions_of_the_same_seat():
    flat = smallgames.kuhn_flat(2)
    h = heights(flat, 0)
    assert h[0] == 1                                # player 0 may act again after checking
    assert h[flat.paths[("check", "bet")]] == 0
    assert (h[flat.node_player != 0] == -1).all()


def test_with_too_few_samples_the_policy_does_not_lose_on_fresh_deals():
    # Picking the highest noisy estimate overfits; switching only on supported gains must not hurt.
    s = trained("leduc", 1_000_000)
    for p in (0, 1):
        _, r = best_response(s, p, 3_000, 2_000_000, chunks=1)
        assert r["held_out"]["gain"] > -2 * r["held_out"]["ci95"]


def test_max_decisions_is_the_longest_path():
    assert max_decisions(smallgames.kuhn_flat(2)) == 3         # check, bet, call or fold


def test_held_out_check_shares_random_draws_so_playing_like_the_strategy_scores_exactly_zero():
    s = trained("leduc", 2_000)
    flat = s.flat
    pol = np.full((len(flat.node_nact), flat.n_columns), -1, np.int8)
    out = np.zeros((1, 5))
    kernel.run_eval(s.game, flat.n_players, flat.tree_arrays(), s.val, s.average().reshape(-1), pol.reshape(-1),
                    s.ctab, 0, 1, 20_000, 123, RARE, max_decisions(flat), out, flat.node_cbase)
    assert (out == 0).all()
