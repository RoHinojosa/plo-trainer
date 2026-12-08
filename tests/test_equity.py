import random

import numpy as np

from plo import cards
from plo.equity import equity_exact, equity_sampled


def test_known_equity_is_sensible():
    # Aces vs deuces with an empty-ish flop: aces are a big favorite.
    a = np.array(cards.parse("As Ah Kd Kc"))
    b = np.array(cards.parse("2s 2h 3d 4c"))
    flop = np.array(cards.parse("9d 8c 7h"))
    assert equity_exact(a, b, flop) > 0.7


def test_sampled_equity_is_within_0_2_points_of_exact_on_20_matchups():
    rng = random.Random(2026)
    for n in range(20):
        deck = rng.sample(range(52), 11)
        a, b, flop = (np.array(deck[:4]), np.array(deck[4:8]), np.array(deck[8:]))
        exact = equity_exact(a, b, flop)
        sampled = equity_sampled(a, b, flop, 1_000_000, 100 + n)
        assert abs(exact - sampled) < 0.002, (n, exact, sampled)


def test_hand_equities_add_to_one():
    deck = random.Random(3).sample(range(52), 11)
    a, b, flop = np.array(deck[:4]), np.array(deck[4:8]), np.array(deck[8:])
    assert abs(equity_exact(a, b, flop) + equity_exact(b, a, flop) - 1) < 1e-12
