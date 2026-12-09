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
