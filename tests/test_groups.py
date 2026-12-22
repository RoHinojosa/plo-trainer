"""M2: hand groups per street, and the exact solver playing one strategy per group."""
import numpy as np
import pytest

from plo import cards, groups, subgame
from plo.evaluator import omaha_score
from plo.exact import Exact
from plo.hands import classes


def test_river_strength_is_the_share_of_live_hands_beaten():
    board = np.array(cards.parse("Qh 9h 4d 4c 2s"))
    every = groups.live_hands(board)
    score = np.array([omaha_score(h, board) for h in every])
    rng = np.random.default_rng(1)
    pick = every[rng.choice(len(every), 50, replace=False)]
    got = groups.river_strength(board, pick)
    for h, g in zip(pick, got):
        s = omaha_score(h, board)
        assert g == pytest.approx(((score < s).sum() + 0.5 * (score == s).sum()) / len(score))


def test_turn_features_are_cumulative_histograms_of_river_strength():
    hands, f = groups.features(np.array(cards.parse("Ks 7d 2c Jh")))
    assert len(hands) == 194_580 and f.shape == (194_580, groups.LEVELS)
    assert np.all(np.diff(f, axis=1) >= 0) and np.allclose(f[:, -1], 1.0)
    nuts = groups.lookup(hands, np.arange(len(hands)), np.array([cards.parse("Kc Kd 7s 2h")]))[0]
    assert f[nuts, groups.LEVELS // 2] == 0.0                # a full house never ends below the middle


def test_kmeans_finds_separated_clusters():
    rng = np.random.default_rng(0)
    x = np.concatenate([rng.normal(c, 0.01, (200, 3)) for c in (0.0, 1.0, 2.0)]).astype(np.float32)
    labels, _, _ = groups.kmeans(x, 3)
    assert len(set(labels[:200])) == len(set(labels[200:400])) == len(set(labels[400:])) == 1
    assert len(set(labels)) == 3


@pytest.fixture(scope="module")
def tiny():
    rng = np.random.default_rng(0)
    w = classes()[1].astype(np.float64)
    bb, btn = rng.random(len(w)) * 0.5, rng.random(len(w)) ** 3
    return subgame.make("Ks 7d 2c", [bb, btn], 7.5, (3.5, 3.5), 30.0, size=30, seed=2)


def test_one_group_per_hand_is_the_lossless_solver(tiny):
    H = tiny.size
    own = [[np.tile(np.arange(H), (K, 1)) for K in (1, 7, 42)]] * 2
    a, b = Exact(tiny.tree(), tiny), Exact(tiny.tree(), tiny, groups=own)
    a.run(30)
    b.run(30)
    assert np.allclose(a.regret, b.regret) and np.allclose(a.strat, b.grouped())


def test_grouped_strategies_are_shared_within_a_group_and_lose_to_a_lossless_counter(tiny):
    H = tiny.size
    rng = np.random.default_rng(3)
    two = [[rng.integers(0, 2, (K, H)) for K in (1, 7, 42)] for _ in (0, 1)]
    x = Exact(tiny.tree(), tiny, groups=two)
    x.run(100)
    avg = x.grouped()
    f = x.f
    for node in range(len(f.node_nact)):
        q, rnd = f.node_player[node], x.round[node]
        sig = x._sigma(avg, node, True)                     # (actions, K, H)
        g = two[q][rnd]
        for k in range(g.shape[0]):
            for grp in (0, 1):
                cols = sig[:, k, g[k] == grp]
                assert np.allclose(cols, cols[:, :1])
    lossless = Exact(tiny.tree(), tiny)
    lossless.run(100)
    assert x.nash_conv(avg)[0] > 3 * lossless.nash_conv()[0]


def test_blocker_measure_counts_the_strongest_holdings_a_hand_removes():
    board = np.array(cards.parse("9s 6s 3s Kd 2h"))
    hands = np.array([cards.parse(x) for x in ["As Ah 7c 7d", "Qc Qd Jc Jh", "8s 7s 4c 4d"]])
    x = np.empty(3)
    groups._blockers(hands, board, x)
    assert x[1] == 0.0 < x[0] < x[2]                 # the ace of spades blocks nut flushes; 8s 7s blocks more
    levels = groups.river_blocker_levels(board, hands)
    assert levels[1] <= levels[0] <= levels[2] == 3
