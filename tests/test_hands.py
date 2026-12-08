from plo import cards
from plo.hands import class_of, classes


def test_270725_hands_merge_into_16432_classes():
    reps, weights = classes()
    assert len(reps) == 16432
    assert weights.sum() == 270725


def test_suit_swaps_land_in_the_same_class():
    a = class_of(cards.parse("As Ks Qd Jd"))
    assert a == class_of(cards.parse("Ah Kh Qc Jc"))
    assert a == class_of(cards.parse("Ad Kd Qs Js"))
    assert a != class_of(cards.parse("As Kd Qs Jd"))      # different suit pattern
    assert a != class_of(cards.parse("As Ks Qd Td"))      # different ranks
