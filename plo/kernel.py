"""External-sampling Monte Carlo CFR over a flat betting tree, for any number of players.

Each iteration deals every player a hand (and a few random boards). Then, for each player in
turn (the "traveller"), walk the tree: the traveller tries every action, everyone else plays one
action drawn from their current strategy. Regrets are updated at the traveller's nodes; the
average strategy is accumulated at everyone else's nodes. Threads share the tables without
locks (a few lost updates do not matter at this scale).

Games: 0 = four-card Omaha preflop, 1 = Kuhn, 2 = Leduc, 3 = a heads-up postflop subgame (plo/subgame.py),
4 = one postflop line over every flop, with hand groups (POSTFLOP_PLAN.md M3), 5 = preflop with the kept
lines' postflop trees attached (M5, plo/joint.py).
A node's column (information set within the node) comes from cls on the first betting round and from
cls2[round - 1] on later ones. `cards` holds per-game card data: see card_data. Tables are one-dimensional;
see plo/flat.py for where a node's cells are.

In games 4 and 5 the river group is worked out only when a walk first needs it (the river row of cls2 is
negative until then), and is kept for the rest of that deal, across every player's walk (owner, 2026-12-12).
In game 5 a seat that folded before a postflop node does not walk it: its result there is fixed.
"""
import numpy as np
from numba import njit, prange

from plo.evaluator import omaha_score
from plo.groups import river_play
from plo.texture import GROUPS, river_class

OMAHA, KUHN, LEDUC, SUBGAME, LINE, JOINT = 0, 1, 2, 3, 4, 5
SUB_TURNS = 7          # subgame runout deck: the turn is one of 7 cards, the river one of the other 6


def card_data(ctab=None, pair_cdf=None, score_tab=None, line=None, maps=None, memory=None):
    """Card data for deal(): the Omaha class table; for a subgame, the cumulative weight of each hand pair
    (index h0 * H + h1) and every hand's showdown score on each of the 42 boards (2, H, 42); for a line,
    `line` = (ranges (2, 16432): the chance each hand class is in each player's range, then for the flop and
    the turn (plo/tables.py) the stored board and suit swap of every real board and the group table, then
    the 24 suit swaps and a table of combination counts).
    `maps` (subgame only, optional): (3, 2, M) column of each hand on the flop (index h), turn (h * 7 + t) and
    river (h * 42 + b), for grouped strategies; default: every hand its own column.
    `memory` (line only, optional; plo/texture.py): (flop class of each stored flop, turn class of each stored
    turn board, [river mode, then for the hand mode each shared turn group's level], cumulative weights of the flops to deal, those flops (S, 3)); empty arrays mean
    no board memory and every flop dealt."""
    if line is None:
        z32, z8 = np.zeros(1, np.int32), np.zeros(1, np.uint8)
        line = (np.zeros((2, 1)), z32, z8, np.zeros((1, 1), np.uint8), z32, z8, np.zeros((1, 1), np.uint8),
                np.zeros((24, 4), np.int64), np.zeros((53, 5), np.int64))
    return (np.zeros(1, np.int16) if ctab is None else ctab,
            np.ones(1) if pair_cdf is None else pair_cdf,
            np.zeros((2, 1, 1), np.int64) if score_tab is None else score_tab) + tuple(line) + (
            np.zeros((3, 2, 1), np.int64) if maps is None else np.ascontiguousarray(maps, np.int64),) + (
            (np.zeros(0, np.int32), np.zeros(0, np.int32), np.zeros(1, np.int64), np.zeros(0), np.zeros((0, 3), np.int64))
            if memory is None else (np.asarray(memory[0], np.int32), np.asarray(memory[1], np.int32),
                                    np.asarray(memory[2], np.int64), np.asarray(memory[3], np.float64),
                                    np.asarray(memory[4], np.int64).reshape(-1, 3)))


@njit(cache=True)
def _sort4(x, out):
    for q in range(x.shape[0]):
        out[q] = x[q]
    for a in range(1, x.shape[0]):                  # insertion sort
        v = out[a]
        b = a - 1
        while b >= 0 and out[b] > v:
            out[b + 1] = out[b]
            b -= 1
        out[b + 1] = v


@njit(cache=True)
def place(board, hand, canon, perm, perms, combs):
    """(stored board, place in its row) of a hand on a sorted board of 3 or 4 cards; see plo/tables.py."""
    n = board.shape[0]
    i = 0
    for j in range(n):
        i += combs[board[j], j + 1]
    sw = perms[perm[i]]
    b = np.empty(n, np.int64)
    h = np.empty(4, np.int64)
    for j in range(n):
        b[j] = (board[j] & ~3) | sw[board[j] & 3]
    for q in range(4):
        h[q] = (hand[q] & ~3) | sw[hand[q] & 3]
    _sort4(b.copy(), b)
    _sort4(h.copy(), h)
    idx = 0
    for k in range(4):
        r = h[k]
        for j in range(n):
            if b[j] < h[k]:
                r -= 1
        idx += combs[r, k + 1]
    return canon[i], idx


@njit(cache=True)
def column(use2, p, cls, cls2, lazy):
    """The column of player p at a node of betting round use2. A river group not yet worked out this deal
    (-1) is worked out now for every player, and counted in lazy[4]."""
    if use2 == 0:
        return cls[p]
    c = cls2[use2 - 1, p]
    if c < 0:                                       # -1 - c: the river's board class (plo/texture.py)
        deck, board, t, out, count = lazy
        n = out.shape[0]
        river_play(board, deck[:4 * n].reshape((n, 4)), out, t)
        for q in range(n):
            cls2[use2 - 1, q] = (-1 - cls2[use2 - 1, q]) * GROUPS + out[q]
        count[0] += 1
        c = cls2[use2 - 1, p]
    return c


@njit(cache=True)
def _swap_draw(deck, i, m):
    j = i + np.random.randint(m - i)
    deck[i], deck[j] = deck[j], deck[i]


@njit(cache=True)
def deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp):
    if game == OMAHA or game == JOINT:
        for i in range(4 * n):
            _swap_draw(deck, i, 52)
        for p in range(n):
            for q in range(4):
                tmp[q] = deck[4 * p + q]
            for a in range(1, 4):                       # insertion sort
                v = tmp[a]
                b = a - 1
                while b >= 0 and tmp[b] > v:
                    tmp[b + 1] = tmp[b]
                    b -= 1
                tmp[b + 1] = v
            cls[p] = cards[0][((tmp[0] * 52 + tmp[1]) * 52 + tmp[2]) * 52 + tmp[3]]
        for k in range(K):                              # K boards for all-in equity; the first is the hand's board
            for i in range(5):
                _swap_draw(deck, 4 * n + i, 52)
                if k == 0:
                    board[i] = deck[4 * n + i]
            for p in range(n):
                scores[k, p] = omaha_score(deck[4 * p:4 * p + 4], deck[4 * n:4 * n + 5])
        if game == JOINT and cards[9].shape[0] > 1:     # groups of every seat on the hand's flop, turn, river
            perms, combs = cards[10], cards[11]
            fclass, tclass, rmode = cards[13], cards[14], cards[15][0]
            hand_levels = cards[15][1:]
            flop = np.empty(3, np.int64)
            turn = np.empty(4, np.int64)
            _sort4(board[:3], flop)
            _sort4(board[:4], turn)
            for p in range(n):
                hand = deck[4 * p:4 * p + 4]
                cid, idx = place(flop, hand, cards[4], cards[5], perms, combs)
                cls2[0, p] = (fclass[cid] * GROUPS if fclass.shape[0] > 0 else 0) + cards[6][cid, idx]
                cid, idx = place(turn, hand, cards[7], cards[8], perms, combs)
                tc = tclass[cid] if tclass.shape[0] > 0 else 0
                tg = cards[9][cid, idx]
                cls2[1, p] = tc * GROUPS + tg
                cls2[2, p] = -1 - river_class(rmode, board, tc, tg, hand_levels)   # worked out when first needed
    elif game == KUHN:                                  # n players, n + 1 cards (or len(cards[0]) if larger)
        m = max(n + 1, cards[0].shape[0])
        for i in range(m):
            deck[i] = i
        for i in range(n):
            _swap_draw(deck, i, m)
        for p in range(n):
            cls[p] = deck[p]
            cls2[0, p] = deck[p]                        # same card on later rounds (Kuhn cards on a postflop tree)
            cls2[1, p] = deck[p]
            if cls2.shape[0] > 2:
                cls2[2, p] = deck[p]
            scores[0, p] = deck[p]
    elif game == LEDUC:
        for i in range(6):
            deck[i] = i
        for i in range(3):
            _swap_draw(deck, i, 6)
        pub = deck[2] // 2
        for p in range(2):
            r = deck[p] // 2
            cls[p] = r
            cls2[0, p] = r * 3 + pub
            scores[0, p] = r + (10 if r == pub else 0)
    elif game == LINE:                                  # one postflop line, every flop, hand groups, n players
        ranges, perms, combs = cards[3], cards[10], cards[11]
        fclass, tclass, rmode, sub_cdf, sub_flops = cards[13], cards[14], cards[15][0], cards[16], cards[17]
        hand_levels = cards[15][1:]
        top = 52
        if sub_cdf.shape[0] > 0:                        # deal only the representative flops, kept at the end
            s = np.searchsorted(sub_cdf, np.random.random() * sub_cdf[-1], side="right")
            for j in range(3):
                c = sub_flops[s, j]
                for i in range(52):
                    if deck[i] == c:
                        deck[i], deck[49 + j] = deck[49 + j], deck[i]
                        break
            top = 49
        nh = 4 * n
        while True:                                     # every hand as likely as its player's range says
            for i in range(nh):
                _swap_draw(deck, i, top)
            keep = 1.0
            for p in range(n):
                _sort4(deck[4 * p:4 * p + 4], tmp)
                cls[p] = cards[0][((tmp[0] * 52 + tmp[1]) * 52 + tmp[2]) * 52 + tmp[3]]
                keep *= ranges[p, cls[p]]
            if np.random.random() < keep:
                break
        if top == 52:
            for i in range(5):
                _swap_draw(deck, nh + i, 52)
                board[i] = deck[nh + i]
        else:
            for i in range(2):
                _swap_draw(deck, nh + i, 49)
                board[3 + i] = deck[nh + i]
            for j in range(3):
                board[j] = deck[49 + j]
        flop = np.empty(3, np.int64)
        turn = np.empty(4, np.int64)
        _sort4(board[:3], flop)
        _sort4(board[:4], turn)
        for p in range(n):
            hand = deck[4 * p:4 * p + 4]
            cid, idx = place(flop, hand, cards[4], cards[5], perms, combs)
            cls[p] = (fclass[cid] * GROUPS if fclass.shape[0] > 0 else 0) + cards[6][cid, idx]
            cid, idx = place(turn, hand, cards[7], cards[8], perms, combs)
            tc = tclass[cid] if tclass.shape[0] > 0 else 0
            tg = cards[9][cid, idx]
            cls2[0, p] = tc * GROUPS + tg
            cls2[1, p] = -1 - river_class(rmode, board, tc, tg, hand_levels)   # river group: worked out when first needed
            scores[0, p] = omaha_score(hand, board)
    else:                                               # heads-up postflop subgame, plo/subgame.py
        pair_cdf, score_tab = cards[1], cards[2]
        H = score_tab.shape[1]
        k = np.searchsorted(pair_cdf, np.random.random() * pair_cdf[-1], side="right")
        t = np.random.randint(SUB_TURNS)
        b = t * (SUB_TURNS - 1) + np.random.randint(SUB_TURNS - 1)
        maps = cards[12]
        for p in range(2):
            h = k // H if p == 0 else k % H
            cls[p] = h
            cls2[0, p] = h * SUB_TURNS + t
            cls2[1, p] = h * SUB_TURNS * (SUB_TURNS - 1) + b
            if maps.shape[2] > 1:                       # grouped strategies
                cls[p] = maps[0, p, cls[p]]
                cls2[0, p] = maps[1, p, cls2[0, p]]
                cls2[1, p] = maps[2, p, cls2[1, p]]
            scores[0, p] = score_tab[p, h, b]


@njit(cache=True)
def terminal_value(t, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val):
    K, stack, spr_ref, post_rank, factor = val
    n = term_live.shape[1]
    pot = term_pot[t]
    inv = term_inv[t, trav]
    if term_live[t, trav] == 0:
        return -inv
    kind = term_kind[t]
    if kind == 0:
        return pot - inv
    for p in range(n):
        eq[p] = 0.0
    if kind == 3:                                       # showdown on the hand's own board (the first one dealt)
        K = 1
    for k in range(K):
        best = -1
        nw = 0
        for p in range(n):
            if term_live[t, p] == 1:
                s = scores[k, p]
                if s > best:
                    best = s
                    nw = 1
                elif s == best:
                    nw += 1
        for p in range(n):
            if term_live[t, p] == 1 and scores[k, p] == best:
                eq[p] += 1.0 / nw
    if kind != 2:
        return pot * eq[trav] / K - inv
    fade = min(1.0, (stack - inv) / pot / spr_ref)
    top = -1
    for p in range(n):
        if term_live[t, p] == 1 and post_rank[p] > top:
            top = post_rank[p]
    num = 0.0
    den = 0.0
    for p in range(n):
        if term_live[t, p] == 1:
            ip = 1 if post_rank[p] == top else 0
            w = (1.0 + (factor[ip, cls[p]] - 1.0) * fade) * eq[p]
            den += w
            if p == trav:
                num = w
    return pot * num / den - inv


@njit(cache=True)
def _strategy(sig, regret, cell, sj, nact):
    total = 0.0
    for j in range(nact):
        r = regret[cell + j * sj]
        sig[j] = r if r > 0.0 else 0.0
        total += sig[j]
    for j in range(nact):
        sig[j] = sig[j] / total if total > 0.0 else 1.0 / nact


RM_PLUS = 1       # floor cumulative regret at zero after every update (regret matching+); off: signed regret
REACH_AVG = 2     # average strategy at the traveller's own nodes, weighted by own reach / sampling probability
COUNT = 4         # diagnostic: count traveller visits in a shared table and privately, to measure lost updates
NO_LIN = 8        # skip the second (batch-weighted) average; strat_lin may then be a one-cell placeholder


@njit  # not cached: numba's cache mishandles recursive functions
def walk(node, trav, cls, cls2, scores, eq, lazy, tree, val, regret, strat, strat_lin, w, opts, pi, q, vis, tally, ch,
         lvis):
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    nact = node_nact[node]
    if nact == 0:                                       # never true; gives recursion a base case
        return 0.0
    if node_out[node, trav] == 1:                       # folded before this postflop node: result fixed
        return -node_inv[node, trav]
    if node_line[node] >= 0:
        lvis[ch, node_line[node], trav] += 1.0
    p = node_player[node]
    off = node_first[node]
    c = column(node_use2[node], p, cls, cls2, lazy)
    sj = node_sj[node]
    cell = node_base[node] + c * node_sc[node]
    lin = not (opts & NO_LIN)
    sig = np.empty(nact)
    _strategy(sig, regret, cell, sj, nact)
    if p == trav:
        if opts & REACH_AVG:
            k = pi / q
            for j in range(nact):
                strat[cell + j * sj] += k * sig[j]
                if lin:
                    strat_lin[cell + j * sj] += w * k * sig[j]
        if opts & COUNT:
            vis[node_cbase[node] + c] += 1
            tally[ch] += 1.0
        vals = np.empty(nact)
        v = 0.0
        for j in range(nact):
            child = act_child[off + j]
            if child >= 0:
                vals[j] = walk(child, trav, cls, cls2, scores, eq, lazy, tree, val, regret, strat, strat_lin, w,
                               opts, pi * sig[j], q, vis, tally, ch, lvis)
            else:
                vals[j] = terminal_value(-child - 1, trav, cls, scores, eq, term_kind, term_pot,
                                         term_inv, term_live, val)
            v += sig[j] * vals[j]
        for j in range(nact):
            r = regret[cell + j * sj] + vals[j] - v
            regret[cell + j * sj] = r if (r > 0.0 or not (opts & RM_PLUS)) else 0.0
        return v
    if not (opts & REACH_AVG):
        for j in range(nact):
            strat[cell + j * sj] += sig[j]
            if lin:
                strat_lin[cell + j * sj] += w * sig[j]
    u = np.random.random()
    j = 0
    acc = sig[0]
    while u > acc and j < nact - 1:
        j += 1
        acc += sig[j]
    child = act_child[off + j]
    if child >= 0:
        return walk(child, trav, cls, cls2, scores, eq, lazy, tree, val, regret, strat, strat_lin, w,
                    opts, pi, q * sig[j], vis, tally, ch, lvis)
    return terminal_value(-child - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit(parallel=True, cache=True)
def discount(regret, pos, neg):
    """Discounted CFR, between batches: scale positive cumulative regrets by `pos`, negative ones by `neg`."""
    for a in prange(regret.shape[0]):
        r = regret[a]
        regret[a] = r * (pos if r > 0.0 else neg)


@njit(parallel=True)
def run(game, n, tree, val, regret, strat, strat_lin, w, opts, vis, tally, cards, chunks, iters, base_seed, lvis):
    """Returns how many deals worked out a river group (games 4 and 5). lvis (chunks, lines, n): how often
    each seat's walk entered each kept line's postflop tree (game 5)."""
    K = val[0]
    rivers = 0
    for ch in prange(chunks):
        np.random.seed(base_seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        eq = np.zeros(n)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        for _ in range(iters):
            deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
            for trav in range(n):
                walk(0, trav, cls, cls2, scores, eq, lazy, tree, val, regret, strat, strat_lin, w,
                     opts, 1.0, 1.0, vis, tally, ch, lvis)
        rivers += lazy[4][0]
    return rivers


# ---- measuring how much one player could gain by deviating (a lower bound on exploitability) ----

@njit
def walk_q(node, trav, cls, cls2, scores, eq, lazy, tree, val, avg, qsum, qcnt):
    """Traveller tries every action, everyone plays `avg`. Adds each action's value to qsum."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    nact = node_nact[node]
    if nact == 0:
        return 0.0
    if node_out[node, trav] == 1:
        return -node_inv[node, trav]
    p = node_player[node]
    off = node_first[node]
    c = column(node_use2[node], p, cls, cls2, lazy)
    sj = node_sj[node]
    cell = node_base[node] + c * node_sc[node]
    if p == trav:
        v = 0.0
        qcnt[node_cbase[node] + c] += 1
        for j in range(nact):
            ch = act_child[off + j]
            if ch >= 0:
                x = walk_q(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, qsum, qcnt)
            else:
                x = terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot,
                                   term_inv, term_live, val)
            qsum[cell + j * sj] += x
            v += avg[cell + j * sj] * x
        return v
    u = np.random.random()
    j = 0
    acc = avg[cell]
    while u > acc and j < nact - 1:
        j += 1
        acc += avg[cell + j * sj]
    ch = act_child[off + j]
    if ch >= 0:
        return walk_q(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, qsum, qcnt)
    return terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit
def walk_pol(node, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, follow):
    """Like walk_q, but at the traveller's nodes follow pol (an action index) when follow and pol >= 0."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    nact = node_nact[node]
    if nact == 0:
        return 0.0
    if node_out[node, trav] == 1:
        return -node_inv[node, trav]
    p = node_player[node]
    off = node_first[node]
    c = column(node_use2[node], p, cls, cls2, lazy)
    sj = node_sj[node]
    cell = node_base[node] + c * node_sc[node]
    if p == trav:
        v = 0.0
        a = pol[node_cbase[node] + c] if follow else -1
        for j in range(nact):
            if a >= 0 and j != a:
                continue
            ch = act_child[off + j]
            if ch >= 0:
                x = walk_pol(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, follow)
            else:
                x = terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot,
                                   term_inv, term_live, val)
            v += (1.0 if a >= 0 else avg[cell + j * sj]) * x
        return v
    u = np.random.random()
    j = 0
    acc = avg[cell]
    while u > acc and j < nact - 1:
        j += 1
        acc += avg[cell + j * sj]
    ch = act_child[off + j]
    if ch >= 0:
        return walk_pol(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, follow)
    return terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit(parallel=True)
def run_dev(game, n, tree, val, avg, cards, trav, chunks, iters, base_seed, mode, qsum, qcnt, pol, out):
    """mode 0: collect action values for `trav`. mode 1: per chunk, sum and sum of squares of
    (value of following pol) - (value of playing avg), into out[chunk, 0:2]."""
    K = val[0]
    for ch in prange(chunks):
        np.random.seed(base_seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        eq = np.zeros(n)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        for _ in range(iters):
            deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
            if mode == 0:
                walk_q(0, trav, cls, cls2, scores, eq, lazy, tree, val, avg, qsum, qcnt)
            else:
                d = (walk_pol(0, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, True)
                     - walk_pol(0, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, False))
                out[ch, 0] += d
                out[ch, 1] += d * d


# ---- best response for one seat: sampled, importance-weighted, decided per information set ----
#
# The seat ("hero") tries every action at each of its nodes; everyone else plays `avg`, but their actions
# are drawn from a proposal that mixes `avg` with uniform (share `eps`) so rarely reached spots get
# visited. Each draw multiplies the importance weight by avg / proposal. Values returned up the tree are
# weighted relative to the node, so every recorded action value is an unbiased estimate of that action's
# value given that the hero is at that node with that hand class. The hero's choices (`pol`) are a table
# indexed by (node, hand class) only: an action is chosen once for the whole information set, after the
# samples are pooled, never per deal, so it can never depend on anyone else's cards.

@njit
def walk_brq(node, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, eps, w, own,
             qsum, d2sum, wsum, w2sum, msum, vcnt, wmax, lay):
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    nact = node_nact[node]
    if nact == 0:
        return 0.0
    if node_out[node, trav] == 1:
        return -node_inv[node, trav]
    p = node_player[node]
    off = node_first[node]
    c = column(node_use2[node], p, cls, cls2, lazy)
    sj = node_sj[node]
    cell = node_base[node] + c * node_sc[node]
    if p == trav:
        own_base, own_cbase = lay                       # the hero's own tables: only the hero's nodes
        oc = own_cbase[node] + c
        ocell = own_base[node] + c * node_sc[node]
        wsum[oc] += w
        w2sum[oc] += w * w
        msum[oc] += w * own
        vcnt[oc] += 1
        if w > wmax[oc]:
            wmax[oc] = w
        a = pol[node_cbase[node] + c]
        xs = np.empty(nact)
        mix = 0.0
        for j in range(nact):
            ch = act_child[off + j]
            if ch >= 0:
                xs[j] = walk_brq(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, eps, w, own * avg[cell + j * sj],
                                 qsum, d2sum, wsum, w2sum, msum, vcnt, wmax, lay)
            else:
                xs[j] = terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)
            qsum[ocell + j * sj] += w * xs[j]
            mix += avg[cell + j * sj] * xs[j]
        for j in range(nact):                           # paired gain of each action over the avg mix, squared
            d = xs[j] - mix
            d2sum[ocell + j * sj] += w * d * d
        return xs[a] if a >= 0 else mix
    mass = 0.0                                          # float32 averages may not sum to exactly 1
    for k in range(nact):
        mass += avg[cell + k * sj]
    total = (1.0 - eps) * mass + eps
    u = np.random.random() * total
    j = 0
    prop = (1.0 - eps) * avg[cell] + eps / nact
    acc = prop
    while (u >= acc or prop == 0.0) and j < nact - 1:
        j += 1
        prop = (1.0 - eps) * avg[cell + j * sj] + eps / nact
        acc += prop
    r = (avg[cell + j * sj] / mass) / (prop / total)     # natural probability / proposal probability
    ch = act_child[off + j]
    if ch >= 0:
        return r * walk_brq(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, eps, w * r, own,
                            qsum, d2sum, wsum, w2sum, msum, vcnt, wmax, lay)
    return r * terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit(parallel=True)
def run_brq(game, n, tree, val, avg, pol, eps, cards, trav, chunks, iters, base_seed,
            qsum, d2sum, wsum, w2sum, msum, vcnt, wmax, out, lay):
    """Training pass. out[chunk] gets (sum, sum of squares) of the hero's value following `pol`.
    lay = (own_base, own_cbase): where the hero's nodes sit in its own tables (qsum ... wmax); pol uses
    the tree's per-node layout."""
    K = val[0]
    for ch in prange(chunks):
        np.random.seed(base_seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        eq = np.zeros(n)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        for _ in range(iters):
            deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
            v = walk_brq(0, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, eps, 1.0, 1.0,
                         qsum, d2sum, wsum, w2sum, msum, vcnt, wmax, lay)
            out[ch, 0] += v
            out[ch, 1] += v * v


@njit
def walk_follow(node, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, use_pol, rare, flag, u, depth, own_cbase):
    """One natural playout: the hero follows `pol` where set (if use_pol), otherwise draws from `avg`;
    everyone else draws from `avg`. The k-th decision on the way down uses the uniform u[k], so two
    playouts given the same u make the same draws until their paths split (common random numbers).
    flag[0] becomes 1 if the hero took a policy action that `avg` plays less than `rare` of the time."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    nact = node_nact[node]
    if nact == 0:
        return 0.0
    if node_out[node, trav] == 1:
        return -node_inv[node, trav]
    p = node_player[node]
    off = node_first[node]
    c = column(node_use2[node], p, cls, cls2, lazy)
    sj = node_sj[node]
    cell = node_base[node] + c * node_sc[node]
    j = -1
    if p == trav and use_pol and pol[own_cbase[node] + c] >= 0:
        j = pol[own_cbase[node] + c]
        if avg[cell + j * sj] < rare:
            flag[0] = 1.0
    else:
        total = 0.0
        for k in range(nact):
            total += avg[cell + k * sj]
        x = u[depth] * total
        j = 0
        acc = avg[cell]
        while (x >= acc or avg[cell + j * sj] == 0.0) and j < nact - 1:
            j += 1
            acc += avg[cell + j * sj]
    ch = act_child[off + j]
    if ch >= 0:
        return walk_follow(ch, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, use_pol, rare, flag, u, depth + 1,
                           own_cbase)
    return terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit(parallel=True)
def run_eval(game, n, tree, val, avg, pol, cards, trav, chunks, iters, base_seed, rare, max_depth, out, own_cbase):
    """Held-out check on fresh deals: per deal d = value following pol - value playing avg (same cards and
    the same random draws, so deals where pol plays like avg give d = 0 exactly).
    out[chunk] = (sum d, sum d^2, sum d on deals where the hero took a rare policy action,
                  number of such deals, sum of squares of d on them)."""
    K = val[0]
    for ch in prange(chunks):
        np.random.seed(base_seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        eq = np.zeros(n)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        flag = np.zeros(1)
        u = np.zeros(max_depth)
        for _ in range(iters):
            deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
            for k in range(max_depth):
                u[k] = np.random.random()
            flag[0] = 0.0
            a = walk_follow(0, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, True, rare, flag, u, 0, own_cbase)
            b = walk_follow(0, trav, cls, cls2, scores, eq, lazy, tree, val, avg, pol, False, rare, flag, u, 0, own_cbase)
            d = a - b
            out[ch, 0] += d
            out[ch, 1] += d * d
            if flag[0] > 0.0:
                out[ch, 2] += d
                out[ch, 3] += 1.0
                out[ch, 4] += d * d
