"""Postflop betting trees (flop, turn, river), pot-limit, for heads-up and multiway pots. POSTFLOP_PLAN.md, 1a.

Rules:
- Players are numbered in their order of play after the flop (0 acts first).
- With no bet to face: check, or bet each fraction of the pot in `bets` (heads-up ½ pot and pot).
- Facing a bet: fold, call, or raise pot (call, then add the pot after the call).
- `max_bets` counts the bet and the raises on one street together: 2 means a bet and one raise.
- Any bet or raise that would put in 60% or more of the player's remaining chips is an all-in instead.
- When at most one player still has chips, the hand goes to showdown on the board as dealt.
Node.round is the street: 0 flop, 1 turn, 2 river.
"""
from plo.flat import flatten
from plo.tree import Node

ALL_IN_AT = 0.6
HEADS_UP = dict(bets=(0.5, 1.0), max_bets=2)
MULTIWAY = dict(bets=(1.0,), max_bets=2)


def build(pot, invested, stack, bets=(0.5, 1.0), max_bets=2):
    """Tree from the start of the flop: `pot` in the middle, `invested[p]` already put in by player p
    (counted in the pot), every player started the hand with `stack`."""
    n = len(invested)

    def amount(add, left):
        return left if add >= ALL_IN_AT * left or add >= left else add

    def label(kind, add, left):
        return f"all-in {add:g}" if add >= left else f"{kind} {add:g}"

    def street(rnd, inv, live, pot):
        return turn(rnd, list(inv), live, pot, acted=set(), level=max(inv[p] for p in live), nbets=0, pos=0)

    def turn(rnd, inv, live, pot, acted, level, nbets, pos):
        if len(live) == 1:
            return Node(pot=pot, live=tuple(live), kind="fold-win", invested=tuple(inv), round=rnd)
        can_act = [p for p in live if inv[p] < stack]
        for k in range(n):
            i = (pos + k) % n
            if i in can_act and (i not in acted or inv[i] < level):
                break
        else:                                       # betting round over
            if rnd == 2 or sum(1 for p in live if inv[p] < stack) <= 1:
                return Node(pot=pot, live=tuple(live), kind="flop", invested=tuple(inv), final=True, round=rnd)
            return street(rnd + 1, inv, live, pot)
        left = stack - inv[i]
        owe = level - inv[i]
        options = []                                # (label, chips added)
        if owe > 0:
            options.append(("fold", None))
            options.append(("call", min(owe, left)))
            if nbets < max_bets and left > owe:
                add = amount(owe + pot + owe, left)
                options.append((label("raise", add, left), add))
        else:
            options.append(("check", 0.0))
            if nbets < max_bets:
                seen = set()
                for frac in bets:
                    add = amount(frac * pot, left)
                    if add not in seen:
                        seen.add(add)
                        options.append((label("bet", add, left), add))
        node = Node(player=i, pot=pot, live=tuple(live), invested=tuple(inv), round=rnd)
        for name, add in options:
            if name == "fold":
                child = turn(rnd, inv, [p for p in live if p != i], pot, acted | {i}, level, nbets, i + 1)
            else:
                inv2 = list(inv)
                inv2[i] += add
                raised = inv2[i] > level
                child = turn(rnd, inv2, live, pot + add, {i} if raised else acted | {i},
                             max(level, inv2[i]), nbets + (1 if raised else 0), i + 1)
            node.actions.append(name)
            node.children.append(child)
        return node

    return street(0, list(invested), list(range(n)), pot)


def flat(pot, invested, stack, columns, **menu):
    return flatten(build(pot, invested, stack, **menu), len(invested), columns)


def size(f):
    """Decision nodes and actions per street, and terminals, of a flat postflop tree."""
    nodes, acts = [0, 0, 0], [0, 0, 0]
    for node, r in enumerate(f.node_use2):
        nodes[r] += 1
        acts[r] += int(f.node_nact[node])
    return dict(nodes=nodes, actions=acts, terminals=len(f.term_kind))
