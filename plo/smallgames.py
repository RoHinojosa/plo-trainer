"""Kuhn and Leduc poker: tiny games with known answers, solved by the same kernel as the real tree.

Kuhn: 3 cards, ante 1, one bet of 1. Game value for the first player is -1/18.
Leduc: 6 cards (3 ranks x 2 suits), ante 1, bets of 2 then 4, at most a bet and a raise per round.
Game value for the first player is about -0.0856.

Also holds exact (enumerating) value and best-response checks used only by the tests.
"""
import itertools

import numpy as np

from plo.flat import flatten
from plo.tree import Node

KUHN_VALUE = -1 / 18
LEDUC_VALUE = -0.0856


def _showdown(inv, rnd=0):
    return Node(pot=sum(inv), live=(0, 1), kind="flop", invested=tuple(inv), final=True, round=rnd)


def _fold_win(winner, inv, rnd=0):
    return Node(pot=sum(inv), live=(winner,), kind="fold-win", invested=tuple(inv), round=rnd)


def kuhn_tree():
    def after_bet(bettor, inv):
        other = 1 - bettor
        call = list(inv); call[other] = inv[bettor]
        return Node(player=other, actions=["fold", "call"], round=0,
                    children=[_fold_win(bettor, inv), _showdown(call)])

    p1_bet = [2, 1]
    p0_check_bet = [1, 2]
    p1_after_check = Node(player=1, actions=["check", "bet"], children=[
        _showdown([1, 1]),
        Node(player=0, actions=["fold", "call"], children=[_fold_win(1, p0_check_bet), _showdown([2, 2])])])
    return Node(player=0, actions=["check", "bet"], children=[p1_after_check, after_bet(0, p1_bet)])


def leduc_tree():
    size = (2, 4)

    def end_of_round(rnd, inv):
        if rnd == 0:
            return round_(1, inv, 0, 0, False)
        return _showdown(inv, 1)

    def round_(rnd, inv, to_act, nbets, checked):
        other = 1 - to_act
        node = Node(player=to_act, round=rnd)
        if nbets == 0:
            node.actions = ["check", "bet"]
            node.children = [end_of_round(rnd, inv) if checked else round_(rnd, inv, other, 0, True), None]
        else:
            node.actions = ["fold", "call"] + (["raise"] if nbets < 2 else [])
            call = list(inv); call[to_act] = inv[other]
            node.children = [_fold_win(other, inv, rnd), end_of_round(rnd, call)]
            if nbets < 2:
                node.children.append(None)
        if nbets == 0:
            up = list(inv); up[to_act] = inv[other] + size[rnd]
            node.children[1] = round_(rnd, up, other, 1, False)
        elif nbets < 2:
            up = list(inv); up[to_act] = inv[other] + size[rnd]
            node.children[2] = round_(rnd, up, other, 2, False)
        return node

    return round_(0, [1, 1], 0, 0, False)


def kuhn_flat():
    return flatten(kuhn_tree(), 2, 3)


def leduc_flat():
    return flatten(leduc_tree(), 2, 9)


# ---- exact checks (enumerate every deal) ----

def kuhn_deals():
    for a, b in itertools.permutations(range(3), 2):
        yield 1 / 6, (a, b), (a, b), (a, b)            # prob, class, class2, showdown strength


def leduc_deals():
    for a, b, c in itertools.permutations(range(6), 3):
        ra, rb, rc = a // 2, b // 2, c // 2
        strength = (ra + 10 * (ra == rc), rb + 10 * (rb == rc))
        yield 1 / 120, (ra, rb), (ra * 3 + rc, rb * 3 + rc), strength


def _terminal_u(flat, t, p, strength):
    pot, inv = flat.term_pot[t], flat.term_inv[t, p]
    if flat.term_kind[t] == 0:
        return (pot if flat.term_live[t, p] else 0) - inv
    a, b = strength
    mine, theirs = (a, b) if p == 0 else (b, a)
    return (pot if mine > theirs else pot / 2 if mine == theirs else 0) - inv


def exact_value(flat, avg, deals):
    """Expected winnings of player 0 when both play the average strategy `avg[node][class]`."""
    def walk(node, cls, cls2, strength):
        p = flat.node_player[node]
        c = (cls2 if flat.node_use2[node] else cls)[p]
        total = 0.0
        for j in range(flat.node_nact[node]):
            s = avg[node][c][j]
            if s == 0:
                continue
            ch = flat.act_child[flat.node_first[node] + j]
            total += s * (walk(ch, cls, cls2, strength) if ch >= 0 else _terminal_u(flat, -ch - 1, 0, strength))
        return total
    return sum(w * walk(0, cl, cl2, st) for w, cl, cl2, st in deals())


def best_response_gain(flat, avg, deals, br_player):
    """Exact value player br_player earns playing a best response, minus what the average strategy earns."""
    deals = list(deals())

    def br(node, alive):
        """alive: list of (deal index, weight = deal prob x opponent's reach). Returns BR value."""
        p = flat.node_player[node]
        nact = flat.node_nact[node]
        first = flat.node_first[node]

        def value(j, group):
            ch = flat.act_child[first + j]
            if ch >= 0:
                return br(ch, group)
            return sum(w * _terminal_u(flat, -ch - 1, br_player, deals[i][3]) for i, w in group)

        if p == br_player:
            groups = {}
            for i, w in alive:
                cls, cls2 = deals[i][1], deals[i][2]
                groups.setdefault((cls2 if flat.node_use2[node] else cls)[p], []).append((i, w))
            return sum(max(value(j, g) for j in range(nact)) for g in groups.values())
        total = 0.0
        for j in range(nact):
            group = []
            for i, w in alive:
                cls, cls2 = deals[i][1], deals[i][2]
                s = avg[node][(cls2 if flat.node_use2[node] else cls)[p]][j]
                if s > 0:
                    group.append((i, w * s))
            if group:
                total += value(j, group)
        return total

    best = br(0, [(i, d[0]) for i, d in enumerate(deals)])
    # value of the average strategy for br_player
    own = exact_value(flat, avg, lambda: iter(deals))        # deals is already a list here
    return best - (own if br_player == 0 else -own)
