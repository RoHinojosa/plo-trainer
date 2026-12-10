"""Tree sizes under OUR rules (see plo/tree.py and DECISIONS.md). These are not the owner's
5,077 / 17,398 figures (7-handed), which we could not reproduce; they are pinned so a rule
change is noticed. 6-handed is the default seating; 7-handed is kept working for later.
"""
from plo import config, tree

HANDS = 16432
SEVEN = ("UTG", "MP", "HJ", "CO", "BTN", "SB", "BB")


def sizes(**over):
    return tree.count(tree.build(config.load(**over)))[:2]


def memory_gb(actions):
    return actions * HANDS * 8 / 1e9


# 6-handed (the config default)

def test_default_seating_is_six_handed():
    assert len(config.load().seats) == 6


def test_6max_30bb_with_limps():
    nodes, actions = sizes(stack_bb=30, limps=True)
    assert (nodes, actions) == (7482, 15933)
    assert memory_gb(actions) < 3


def test_6max_30bb_without_limps():
    assert sizes(stack_bb=30, limps=False) == (2052, 4356)


def test_6max_100bb_without_limps():
    nodes, actions = sizes(stack_bb=100, limps=False)
    assert (nodes, actions) == (6208, 13333)
    assert memory_gb(actions) < 3


def facing_threebet(stack_bb, seats):
    """UTG opens, the next seat 3-bets, everyone else folds: the node where UTG faces the 3-bet."""
    root = tree.build(config.load(stack_bb=stack_bb, limps=False, seats=seats))
    assert root.actions == ["fold", "raise 3.5"]                     # UTG opens to 3.5
    threebettor = root.children[1]
    assert threebettor.actions == ["fold", "call", "raise 12"]       # 3-bet to 12
    node = threebettor.children[2]
    for _ in range(len(seats) - 2):                                  # the rest fold, back to UTG
        node = node.children[0]
    assert node.player == 0
    return node


def test_100bb_four_bet_is_the_pot_raise_37_5():
    assert facing_threebet(100, config.load().seats).actions == ["fold", "call", "raise 37.5"]


def test_30bb_four_bet_is_all_in():
    assert facing_threebet(30, config.load().seats).actions == ["fold", "call", "all-in 30"]


def test_limp_tree_lets_utg_limp_and_bb_check():
    cfg = config.load(stack_bb=30, limps=True)
    root = tree.build(cfg)
    assert root.actions == ["fold", "limp", "raise 3.5"]
    node = root
    for _ in range(len(cfg.seats) - 1):                              # everyone limps to the BB
        node = node.children[1]
    assert node.player == len(cfg.seats) - 1
    assert node.actions == ["check", "raise 7"]                      # pot is 6 after 5 limps + SB completes


# 7-handed still works when seats are set back

def test_7max_30bb_with_limps():
    nodes, actions = sizes(seats=SEVEN, stack_bb=30, limps=True)
    assert (nodes, actions) == (24440, 50994)


def test_7max_30bb_without_limps():
    assert sizes(seats=SEVEN, stack_bb=30, limps=False) == (5504, 11481)


def test_7max_100bb_without_limps():
    assert sizes(seats=SEVEN, stack_bb=100, limps=False) == (18527, 39012)


def test_7max_four_bets():
    assert facing_threebet(100, SEVEN).actions == ["fold", "call", "raise 37.5"]
    assert facing_threebet(30, SEVEN).actions == ["fold", "call", "all-in 30"]


def test_ante_or_rake_set_in_the_config_is_refused_until_modelled(tmp_path):
    import pytest
    text = config.DEFAULT_PATH.read_text()
    for key in ("ante", "rake"):
        bad = tmp_path / f"{key}.toml"
        bad.write_text(text.replace(f"{key} = 0.0", f"{key} = 0.05"))
        with pytest.raises(SystemExit, match=key):
            config.load(bad)


def test_everyone_still_in_at_the_flop_has_put_in_the_same_amount():
    # The flop value's fade relies on it; solver.preflop refuses a tree where it fails.
    import numpy as np
    from plo.flat import flatten
    for depth, limps in ((30, True), (100, False)):
        flat = flatten(tree.build(config.load(stack_bb=depth, limps=limps)), 6, HANDS)
        for t in np.flatnonzero(flat.term_kind == 2):
            inv = flat.term_inv[t][flat.term_live[t] == 1]
            assert np.allclose(inv, inv[0])
