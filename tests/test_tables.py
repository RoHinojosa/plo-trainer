"""Flop and turn group tables: stored boards, suit swaps, and each hand's place in its row."""
from math import comb

import numpy as np
import pytest

from plo import cards, groups, tables


@pytest.fixture(scope="module")
def turns():
    return tables.Boards("turn")


def test_boards_count_once_per_suit_swap(turns):
    assert len(tables.Boards("flop")) == 1755
    assert len(turns) == 16432


def test_a_hand_place_is_unique_within_its_row(turns):
    board = turns.boards[123]
    hands = groups.live_hands(board)
    cid, place = turns.place(board, hands)
    assert cid == 123
    assert np.array_equal(np.sort(place), np.arange(comb(48, 4)))


def test_suit_swapped_boards_and_hands_land_on_hands_that_play_the_same(turns):
    """When a board does not use all four suits, several swaps make it the stored board, and the same hand can
    land in different places; those places must hold hands with identical features (so identical groups)."""
    rng = np.random.default_rng(0)
    for _ in range(3):
        dealt = rng.choice(52, 8, replace=False)
        board, hand = dealt[:4], dealt[4:]
        cid, place = turns.place(board, [hand])
        hands, feats = groups.features(turns.boards[cid])
        order = np.empty(len(hands), np.int64)
        order[turns.place(turns.boards[cid], hands)[1]] = np.arange(len(hands))
        for p in tables.PERMS[rng.choice(24, 5, replace=False)]:
            swapped = lambda c: (c & ~3) | p[c & 3]
            cid2, place2 = turns.place(swapped(board), [swapped(hand)])
            assert cid2 == cid
            assert np.array_equal(feats[order[place[0]]], feats[order[place2[0]]])


def test_a_built_row_agrees_with_direct_grouping_and_with_suit_swaps(turns):
    board = np.array(cards.parse("Ks Kd 7c 2c"))
    cid, _ = turns.place(board, [cards.parse("As Ah 3d 3h")])
    row = tables.build_row(turns.boards[cid], groups_b=16)
    hands, feats = groups.features(turns.boards[cid])
    direct = groups.cluster(hands, feats, 16, tables.SEED)
    assert np.array_equal(row[turns.place(turns.boards[cid], hands)[1]], direct)
    # swapping spades and diamonds leaves this board unchanged, so it must not change any hand's group
    a = np.array([cards.parse("As Qh 9s 3d"), cards.parse("Ad Qh 9d 3s")])
    _, place = turns.place(board, a)
    assert row[place[0]] == row[place[1]]
