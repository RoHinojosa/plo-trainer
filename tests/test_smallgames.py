"""Kuhn and Leduc through the same kernel as the real tree, against their known values.

The `kuhn` and `leduc` fixtures use regret matching+ with the linear average (kept as an experimental option);
the `*_signed` ones use the production default, signed regret with the plain visit-weighted average.
"""
import numpy as np
import pytest

from plo import kernel, smallgames
from plo.solver import small_game


def averaged(solver):
    avg = solver.average()
    flat = solver.flat
    out = np.zeros((len(flat.node_nact), flat.n_columns, 3))
    for node in range(len(flat.node_nact)):
        a, n = flat.node_first[node], flat.node_nact[node]
        out[node, :, :n] = avg[a:a + n].T
    return out


@pytest.fixture(scope="module")
def kuhn():
    s = small_game(smallgames.kuhn_flat(), kernel.KUHN, seed=1, opts=kernel.RM_PLUS)
    s.linear = True
    for _ in range(30):
        s.run(100_000, chunks=8)
    return s


@pytest.fixture(scope="module")
def leduc():
    s = small_game(smallgames.leduc_flat(), kernel.LEDUC, seed=2, opts=kernel.RM_PLUS)
    s.linear = True
    for _ in range(100):
        s.run(100_000, chunks=8)
    return s


@pytest.fixture(scope="module")
def kuhn_signed():
    s = small_game(smallgames.kuhn_flat(), kernel.KUHN, seed=1)          # production default
    s.run(1_000_000, chunks=1)
    return s


@pytest.fixture(scope="module")
def leduc_signed():
    s = small_game(smallgames.leduc_flat(), kernel.LEDUC, seed=2)        # production default
    for _ in range(4):
        s.run(1_000_000, chunks=1)
    return s


def test_the_default_is_signed_regret_with_the_plain_average(kuhn_signed):
    assert kuhn_signed.opts == 0 and not kuhn_signed.linear


@pytest.mark.parametrize("game, target, tol, gap", [("kuhn", smallgames.KUHN_VALUE, 0.003, 0.01),
                                                   ("leduc", smallgames.LEDUC_VALUE, 0.005, 0.05)])
def test_production_default_solves_kuhn_and_leduc(game, target, tol, gap, request):
    s = request.getfixturevalue(f"{game}_signed")
    deals = smallgames.kuhn_deals if game == "kuhn" else smallgames.leduc_deals
    assert smallgames.exact_value(s.flat, averaged(s), deals) == pytest.approx(target, abs=tol)
    assert max(smallgames.best_response_gain(s.flat, averaged(s), deals, p) for p in (0, 1)) < gap


def test_kuhn_value_is_minus_one_eighteenth(kuhn):
    value = smallgames.exact_value(kuhn.flat, averaged(kuhn), smallgames.kuhn_deals)
    assert value == pytest.approx(smallgames.KUHN_VALUE, abs=0.003)


def test_kuhn_strategy_is_nearly_unexploitable(kuhn):
    gains = [smallgames.best_response_gain(kuhn.flat, averaged(kuhn), smallgames.kuhn_deals, p) for p in (0, 1)]
    assert max(gains) < 0.01


def test_leduc_value_is_about_minus_0856(leduc):
    value = smallgames.exact_value(leduc.flat, averaged(leduc), smallgames.leduc_deals)
    assert value == pytest.approx(smallgames.LEDUC_VALUE, abs=0.005)


def test_leduc_strategy_is_nearly_unexploitable(leduc):
    gains = [smallgames.best_response_gain(leduc.flat, averaged(leduc), smallgames.leduc_deals, p) for p in (0, 1)]
    assert max(gains) < 0.05


def test_deviation_gain_is_big_for_a_bad_strategy_and_small_for_a_solved_one(kuhn):
    from plo.solver import deviation_gain
    untrained = small_game(smallgames.kuhn_flat(), kernel.KUHN, seed=3)     # average strategy is uniform
    bad, _ = deviation_gain(untrained, 1, 400_000, 400_000, chunks=8)
    good, err = deviation_gain(kuhn, 1, 400_000, 400_000, chunks=8)
    assert bad > 5                      # bb per 100 hands: the uniform player is easy to beat
    assert good < max(1.0, 4 * err)


def test_kuhn_with_the_plain_average_still_solves_too(kuhn):
    kuhn.linear = False
    try:
        value = smallgames.exact_value(kuhn.flat, averaged(kuhn), smallgames.kuhn_deals)
    finally:
        kuhn.linear = True
    assert value == pytest.approx(smallgames.KUHN_VALUE, abs=0.003)


def test_three_player_kuhn_has_48_information_sets():
    flat = smallgames.kuhn_flat(3)
    assert len(flat.node_nact) * flat.n_columns == 48


def test_three_player_kuhn_gets_close_to_equilibrium_with_signed_regrets():
    s = small_game(smallgames.kuhn_flat(3), kernel.KUHN, seed=1, opts=0)
    s.linear = False
    for _ in range(10):
        s.run(100_000, chunks=1)
    avg = smallgames.per_node(s.flat, s.average())
    assert smallgames.nash_conv(s.flat, avg, lambda: smallgames.kuhn_deals(3)) < 0.01


def test_nash_conv_is_the_sum_of_best_response_gains(kuhn):
    avg = smallgames.per_node(kuhn.flat, kuhn.average())
    gains = [smallgames.best_response_gain(kuhn.flat, avg, smallgames.kuhn_deals, p) for p in (0, 1)]
    assert smallgames.nash_conv(kuhn.flat, avg, smallgames.kuhn_deals) == pytest.approx(sum(gains))


def test_one_work_unit_loses_no_updates():
    s = small_game(smallgames.kuhn_flat(2), kernel.KUHN, seed=1, opts=kernel.RM_PLUS | kernel.COUNT)
    s.run(50_000, chunks=1)
    assert s.lost_updates() == 0.0


def test_a_saved_folder_keeps_its_rule_average_and_provenance(tmp_path):
    s = small_game(smallgames.kuhn_flat(), kernel.KUHN, seed=4)
    s.run(10_000, chunks=1)
    s.save(tmp_path, settings={}, provenance=dict(name="test", source=dict(commit="abc")))
    t = small_game(smallgames.kuhn_flat(), kernel.KUHN, opts=kernel.RM_PLUS)
    t.linear = True
    meta = t.load(tmp_path)
    assert (t.opts, t.linear, meta["average"]) == (0, False, "plain")
    assert meta["provenance"]["source"]["commit"] == "abc"
    np.testing.assert_array_equal(t.average(), s.average())


def test_averages_are_kept_in_float64_and_older_float32_folders_load_into_float64(tmp_path):
    s = small_game(smallgames.kuhn_flat(), kernel.KUHN, seed=4)
    assert s.strat.dtype == s.strat_lin.dtype == np.float64
    s.run(10_000, chunks=1)
    s.save(tmp_path, settings={})
    for name in ("strat", "strat_lin"):
        np.save(tmp_path / f"{name}.npy", getattr(s, name).astype(np.float32))
    t = small_game(smallgames.kuhn_flat(), kernel.KUHN)
    t.load(tmp_path)
    assert t.strat.dtype == t.strat_lin.dtype == np.float64
    np.testing.assert_allclose(t.average(), s.average(), atol=1e-6)


def test_discount_scales_positive_and_negative_regrets_separately():
    r = np.array([[2.0, -4.0, 0.0]], np.float32)
    kernel.discount(r.reshape(-1), 0.5, 0.25)
    np.testing.assert_array_equal(r, [[1.0, -1.0, 0.0]])


@pytest.mark.parametrize("game, target, tol, gap", [("kuhn", smallgames.KUHN_VALUE, 0.003, 0.01),
                                                   ("leduc", smallgames.LEDUC_VALUE, 0.005, 0.05)])
def test_discounted_cfr_solves_kuhn_and_leduc(game, target, tol, gap):
    flat, code, deals = ((smallgames.kuhn_flat(), kernel.KUHN, smallgames.kuhn_deals) if game == "kuhn"
                         else (smallgames.leduc_flat(), kernel.LEDUC, smallgames.leduc_deals))
    s = small_game(flat, code, seed=3)
    s.dcfr, s.linear = (1.5, 0.0, 2.0), True
    for _ in range(100):
        s.run(10_000 if game == "kuhn" else 40_000, chunks=1)
    assert smallgames.exact_value(flat, averaged(s), deals) == pytest.approx(target, abs=tol)
    assert max(smallgames.best_response_gain(flat, averaged(s), deals, p) for p in (0, 1)) < gap


def test_a_saved_dcfr_folder_resumes_with_its_settings(tmp_path):
    s = small_game(smallgames.kuhn_flat(), kernel.KUHN, seed=4)
    s.dcfr, s.linear = (1.5, 0.0, 2.0), True
    s.run(10_000, chunks=1)
    s.save(tmp_path, settings={})
    t = small_game(smallgames.kuhn_flat(), kernel.KUHN)
    meta = t.load(tmp_path)
    assert (t.dcfr, t.linear, meta["dcfr"]) == ((1.5, 0.0, 2.0), True, [1.5, 0.0, 2.0])
    np.testing.assert_array_equal(t.average(), s.average())
