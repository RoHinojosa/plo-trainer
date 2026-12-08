"""Tree sizes under OUR rules (see plo/tree.py and DECISIONS.md). These are not the owner's
5,077 / 17,398 figures, which we could not reproduce; they are pinned so a rule change is noticed.
"""
from plo import config, tree

HANDS = 16432


def sizes(**over):
    return tree.count(tree.build(config.load(**over)))[:2]


def memory_gb(actions):
    return actions * HANDS * 8 / 1e9


def test_30bb_with_limps():
    nodes, actions = sizes(stack_bb=30, limps=True)
    assert (nodes, actions) == (24440, 50994)
    assert memory_gb(actions) < 8


def test_30bb_without_limps():
    assert sizes(stack_bb=30, limps=False) == (5504, 11481)


def test_100bb_without_limps():
    nodes, actions = sizes(stack_bb=100, limps=False)
    assert (nodes, actions) == (18527, 39012)
    assert memory_gb(actions) < 8


def utg_facing_mp_threebet(stack_bb):
    """UTG opens, MP 3-bets, HJ CO BTN SB BB fold: the node where UTG faces the 3-bet."""
    root = tree.build(config.load(stack_bb=stack_bb, limps=False))
    assert root.actions == ["fold", "raise 3.5"]                     # UTG opens to 3.5
    mp = root.children[1]
    assert mp.actions == ["fold", "call", "raise 12"]                # MP 3-bets to 12
    node = mp.children[2]
    for _ in range(5):
        node = node.children[0]
    assert node.player == 0
    return node


def test_100bb_four_bet_is_the_pot_raise_37_5():
    assert utg_facing_mp_threebet(100).actions == ["fold", "call", "raise 37.5"]


def test_30bb_four_bet_is_all_in():
    assert utg_facing_mp_threebet(30).actions == ["fold", "call", "all-in 30"]


def test_limp_tree_lets_utg_limp_and_bb_check():
    root = tree.build(config.load(stack_bb=30, limps=True))
    assert root.actions == ["fold", "limp", "raise 3.5"]
    node = root
    for _ in range(6):                                               # everyone limps to the BB
        node = node.children[1]
    assert node.player == 6 and node.actions == ["check", "raise 8"]
