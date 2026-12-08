import itertools
import random
from collections import Counter

import numpy as np

from plo import cards
from plo.evaluator import category_counts, omaha_score, score5


def omaha(hand, board):
    return int(omaha_score(np.array(cards.parse(hand)), np.array(cards.parse(board))))


def category(hand, board):
    return omaha(hand, board) >> 20


def test_every_five_card_class_matches_the_known_totals():
    counts = category_counts()
    assert counts.sum() == 2_598_960
    assert counts.tolist() == [1_302_540, 1_098_240, 123_552, 54_912, 10_200,
                               5_108, 3_744, 624, 40]


# "Exactly two from the hand, exactly three from the board" cases.

def test_one_suited_card_in_hand_does_not_make_a_flush_on_a_four_flush_board():
    # Board has four hearts; hand has only one heart, so only one heart can be used with it.
    assert category("Ah 2c 3c 4d", "Kh Qh Jh 9h 2s") != 5


def test_two_suited_cards_in_hand_do_make_the_flush():
    assert category("Ah 2h 3c 4d", "Kh Qh Jh 9c 2s") == 5


def test_trips_in_hand_play_as_only_two_of_them():
    # Hand has three kings; at most two can be used, so no trips unless the board has a king.
    assert category("Ks Kh Kd 2c", "7c 8d 9h Tc 3s") == 1                 # pair of kings
    assert category("Ks Kh Kd 2c", "Kc 8d 9h Tc 3s") == 3                 # board king gives trips


def test_a_straight_on_the_board_is_not_a_straight_for_the_hand():
    # Board is 5-6-7-8-9, but a hand must use two of its own cards; this one has none that connect.
    assert category("Ac Ad 2h 2s", "5c 6d 7h 8s 9c") == 1               # just a pair: no straight, no two pair


def test_straight_needs_exactly_two_from_hand():
    assert category("9c Th 2d 2s", "5c 6d 7h 8s 3c") == 4              # 9 and T from hand, 6-7-8 from board
    assert category("9c 2h 2d 2s", "5c 6d 7h 8s 3c") != 4              # 5-6-7-8-9 would need four board cards


def test_quads_on_board_play_as_trips_for_a_hand_with_no_seven():
    # Four sevens on board: only three of them can be used with two hole cards.
    s = omaha("Ac Kd 2h 3s", "7c 7d 7h 7s 9c")
    assert s >> 20 == 3                                                 # trips (three sevens + A K)


def test_wheel_is_five_high_and_beats_nothing_above():
    wheel = score5(*cards.parse("Ac 2d 3h 4s 5c"))
    six_high = score5(*cards.parse("2c 3d 4h 5s 6c"))
    assert wheel >> 20 == 4 and six_high > wheel


def _naive5(cs):
    ranks = sorted((c >> 2 for c in cs), reverse=True)
    groups = sorted(Counter(ranks).items(), key=lambda kv: (-kv[1], -kv[0]))
    shape = [n for _, n in groups]
    order = [r for r, _ in groups]
    flush = len({c & 3 for c in cs}) == 1
    straight = len(groups) == 5 and ranks[0] - ranks[4] == 4
    if len(groups) == 5 and ranks == [12, 3, 2, 1, 0]:
        straight, order = True, [3]
    if straight and flush: return (8, order[:1])
    if shape == [4, 1]: return (7, order)
    if shape == [3, 2]: return (6, order)
    if flush: return (5, order)
    if straight: return (4, order[:1])
    if shape == [3, 1, 1]: return (3, order)
    if shape == [2, 2, 1]: return (2, order)
    if shape == [2, 1, 1, 1]: return (1, order)
    return (0, order)


def _naive_omaha(hand, board):
    return max(_naive5(list(h) + list(b))
               for h in itertools.combinations(hand, 2) for b in itertools.combinations(board, 3))


def test_fast_and_naive_evaluators_agree_on_who_wins():
    rng = random.Random(7)
    for _ in range(3000):
        deck = rng.sample(range(52), 13)
        board, a, b = deck[:5], deck[5:9], deck[9:13]
        fast = np.sign(int(omaha_score(np.array(a), np.array(board)))
                       - int(omaha_score(np.array(b), np.array(board))))
        slow = (_naive_omaha(a, board) > _naive_omaha(b, board)) - (_naive_omaha(a, board) < _naive_omaha(b, board))
        assert fast == slow
