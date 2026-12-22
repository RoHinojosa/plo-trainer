"""Kuhn and Leduc poker: tiny games with known answers, solved by the same kernel as the real tree.

Kuhn: n + 1 cards for n players, ante 1, one bet of 1, no raises. Two players: value for the first
player is -1/18. Three players (4 cards) is the standard three-player Kuhn game.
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


def _showdown(inv, rnd=0, live=(0, 1)):
    return Node(pot=sum(inv), live=tuple(live), kind="flop", invested=tuple(inv), final=True, round=rnd)


def _fold_win(winner, inv, rnd=0):
    return Node(pot=sum(inv), live=(winner,), kind="fold-win", invested=tuple(inv), round=rnd)


def kuhn_tree(n=2):
    """Players act in turn: check or bet while nobody has bet; after a bet, everyone else folds or calls."""
    def unopened(p, inv):
        if p == n:
            return _showdown(inv, live=range(n))
        bet = list(inv); bet[p] += 1
        return Node(player=p, actions=["check", "bet"],
                    children=[unopened(p + 1, inv), facing(p, (p + 1) % n, bet, ())])

    def facing(bettor, p, inv, folded):
        if p == bettor:
            live = [q for q in range(n) if q not in folded]
            return _fold_win(bettor, inv) if len(live) == 1 else _showdown(inv, live=live)
        call = list(inv); call[p] += 1
        return Node(player=p, actions=["fold", "call"],
                    children=[facing(bettor, (p + 1) % n, inv, folded + (p,)), facing(bettor, (p + 1) % n, call, folded)])

    return unopened(0, [1] * n)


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


def kuhn_flat(n=2):
    return flatten(kuhn_tree(n), n, n + 1)


def leduc_flat():
    return flatten(leduc_tree(), 2, 9)


# ---- exact checks (enumerate every deal) ----

def kuhn_deals(n=2, cards=None):
    """Every deal of one card each from n + 1 cards (or `cards` cards), equally likely."""
    deals = list(itertools.permutations(range(cards or n + 1), n))
    for d in deals:
        yield 1 / len(deals), d, d, d                  # prob, class, class2, showdown strength


def kuhn3_deals():
    return kuhn_deals(3)


def leduc_deals():
    for a, b, c in itertools.permutations(range(6), 3):
        ra, rb, rc = a // 2, b // 2, c // 2
        strength = (ra + 10 * (ra == rc), rb + 10 * (rb == rc))
        yield 1 / 120, (ra, rb), (ra * 3 + rc, rb * 3 + rc), strength


def _terminal_u(flat, t, p, strength):
    pot, inv = flat.term_pot[t], flat.term_inv[t, p]
    if not flat.term_live[t, p]:
        return -inv
    if flat.term_kind[t] == 0:
        return pot - inv
    live = [q for q in range(len(strength)) if flat.term_live[t, q]]
    best = max(strength[q] for q in live)
    winners = [q for q in live if strength[q] == best]
    return (pot / len(winners) if p in winners else 0.0) - inv


def per_node(flat, avg):
    """Solver average (actions, columns) -> avg[node][class][action], the layout the exact checks use."""
    out = np.zeros((len(flat.node_nact), flat.n_columns, int(flat.node_nact.max())))
    for node in range(len(flat.node_nact)):
        a, n = flat.node_first[node], flat.node_nact[node]
        out[node, :, :n] = avg[a:a + n].T
    return out


def exact_value(flat, avg, deals, player=0):
    """Expected winnings of `player` when everyone plays `avg[node][class]`."""
    def walk(node, cls, cls2, strength):
        p = flat.node_player[node]
        c = (cls2 if flat.node_use2[node] else cls)[p]
        total = 0.0
        for j in range(flat.node_nact[node]):
            s = avg[node][c][j]
            if s == 0:
                continue
            ch = flat.act_child[flat.node_first[node] + j]
            total += s * (walk(ch, cls, cls2, strength) if ch >= 0 else _terminal_u(flat, -ch - 1, player, strength))
        return total
    return sum(w * walk(0, cl, cl2, st) for w, cl, cl2, st in deals())


def best_response_gain(flat, avg, deals, br_player):
    """Exact value br_player earns with a best response to everyone else's `avg`, minus what `avg` earns."""
    deals = list(deals())

    def br(node, alive):
        """alive: list of (deal index, weight = deal prob x everyone else's reach). Returns BR value."""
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
    return best - exact_value(flat, avg, lambda: iter(deals), br_player)


def nash_conv(flat, avg, deals):
    """Sum over players of what each could gain by a best response: zero exactly at an equilibrium."""
    return sum(best_response_gain(flat, avg, deals, p) for p in range(flat.n_players))
