import numpy as np

from plo import cards, config, kernel, solver
from plo.hands import class_of, classes
from plo.realization import nut_tiers


def test_nut_tiers_split_the_hands_in_thirds_and_rank_good_hands_higher():
    tiers = nut_tiers()
    _, weights = classes()
    assert len(tiers) == 16432
    for t in range(3):
        assert 0.25 < weights[tiers == t].sum() / weights.sum() < 0.42
    aakk = class_of(cards.parse("As Ah Ks Kh"))
    junk = class_of(cards.parse("7c 2d 9h Ks"))
    assert tiers[aakk] > tiers[junk]


def test_flop_pots_pay_out_exactly_the_pot():
    s = solver.preflop(config.load())
    f = s.flat
    t = int(np.flatnonzero((f.term_kind == 2) & (f.term_live.sum(axis=1) == 3))[0])     # a 3-way flop pot
    rng = np.random.default_rng(5)
    cls = rng.integers(0, 16432, f.n_players)
    scores = rng.integers(0, 1000, (4, f.n_players))
    eq = np.zeros(f.n_players)
    total = sum(kernel.terminal_value(t, p, cls, scores, eq, f.term_kind, f.term_pot, f.term_inv,
                                      f.term_live, s.val) for p in range(f.n_players))
    assert abs(total) < 1e-9


V0 = ([0.80, 0.90, 1.05], [0.95, 1.05, 1.15])
V01 = ([0.76, 0.84, 0.96, 1.14], [0.90, 1.00, 1.10, 1.20])


def test_smooth_factor_keeps_each_third_on_the_v0_value_and_has_no_steps():
    from plo import realization
    _, weights = classes()
    w = weights / weights.sum()
    p = realization.nut_percentile(realization.nut_frequency())
    fac = realization.factors(*V01)
    for row, table in enumerate(V0):
        for k in range(3):
            third = (p >= k / 3) & (p < (k + 1) / 3)
            assert abs(np.sum(w[third] * fac[row, third]) / w[third].sum() - table[k]) < 1e-3
        order = np.argsort(p)
        assert np.all(np.diff(fac[row, order]) >= 0)                 # never lower for a hand that makes the nuts more
        assert np.max(np.diff(fac[row, order])) < 0.01               # no jumps between neighbouring hands
    aakk = class_of(cards.parse("As Ah Ks Kh"))
    junk = class_of(cards.parse("7c 2d 9h Ks"))
    assert fac[0, aakk] > 1.13 and fac[0, junk] < 0.80


def test_a_solution_folder_keeps_the_flop_value_it_was_solved_with(tmp_path):
    import json
    from plo import realization
    (tmp_path / "meta.json").write_text(json.dumps({"settings": {"realization": V0}}))
    assert np.array_equal(solver.folder_factor(tmp_path), np.array(V0)[:, realization.nut_tiers()])    # older folder: v0
    saved = realization.factors(*V01)
    np.save(tmp_path / "flop_factor.npy", saved)
    assert np.array_equal(solver.folder_factor(tmp_path), saved)
    assert realization.version(*V0) == "v0" and realization.version(*V01) == "v0.1"
