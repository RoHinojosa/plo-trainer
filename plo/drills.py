"""Postflop drills and action values for the trainer, from a solution of the full game (M7,
reports/trainer_export_plan.md).

Two passes over a fixed average strategy `avg` (the solution), both with the solver's own deals and columns:

- `sample_pool` deals hands with every seat playing `avg` and records every flop, turn and river decision as
  it comes up: the node, the column the solution sees there, the acting seat's four cards and the board. The
  drills come from these records, so common pots come up most often and the hands in each spot are the ones
  that would really get there.

- `action_values` lets one seat (the hero) try every action at each of its decisions while everyone else
  plays `avg`, and averages what each action won, per column. Only the columns in `slot` (the trainer's spots
  and the drills' columns) are recorded. Each visit is weighted by the hero's own chance of having played to
  that point (`r`, the product of its own `avg` probabilities on the way). Preflop that weight is the same
  for every visit of a column, so this is the plain average; after the flop a column holds many preflop
  hands, and the weight keeps hands that would never get there out of the average. Below a hero action the
  hero never plays, nothing is recorded, so the hero's play there is sampled rather than tried in full:
  the value stays unbiased and the pass is much cheaper.

Each chunk of deals adds into its own rows of the result arrays (no shared writes); the caller sums them.
"""
import numpy as np
from numba import njit, prange

from plo.kernel import column, deal, terminal_value

POOL_FIELDS = 12          # node, column, the seat's four cards, the five board cards, the deal's number
HAND_FIELDS = 8           # parent, via, node, column, kind, solution's action, terminal, winners


@njit
def _sample_action(avg, cell, sj, nact):
    u = np.random.random()
    j = 0
    acc = avg[cell]
    while u > acc and j < nact - 1:
        j += 1
        acc += avg[cell + j * sj]
    return j


@njit(parallel=True)
def sample_pool(game, n, tree, val, avg, cards, chunks, iters, base_seed, rec, count):
    """Deal `iters` hands per chunk, every seat playing `avg`; record each postflop decision into
    rec[chunk, k] = (node, column, four cards, five board cards, deal number) while there is room.
    count[chunk]: records written; count[chunk] > rec.shape[1] means some did not fit. Deal number h is
    dealt from seed base_seed + h, so `expand_hands` can deal it again."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    K = val[0]
    cap = rec.shape[1]
    for ch in prange(chunks):
        np.random.seed(base_seed + ch)
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        for i in range(iters):
            h = ch * iters + i
            np.random.seed(base_seed + h)
            for q in range(52):          # a fresh deck, as `expand_hands` starts from: the Omaha deal shuffles in place
                deck[q] = q
            deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
            node = 0
            while node_nact[node] > 0:
                p = node_player[node]
                c = column(node_use2[node], p, cls, cls2, lazy)
                if node_use2[node] > 0:
                    k = count[ch]
                    if k < cap:
                        rec[ch, k, 0] = node
                        rec[ch, k, 1] = c
                        for q in range(4):
                            rec[ch, k, 2 + q] = deck[4 * p + q]
                        for q in range(5):
                            rec[ch, k, 6 + q] = board[q]
                        rec[ch, k, 11] = h
                    count[ch] = k + 1
                j = _sample_action(avg, node_base[node] + c * node_sc[node], node_sj[node], node_nact[node])
                nxt = act_child[node_first[node] + j]
                if nxt < 0:
                    break
                node = nxt


@njit
def _own_result(t, hero, scores, term_kind, term_pot, term_inv, term_live):
    """What the hero won (bb, net of its own chips) at terminal t on the hand's own board, and the seats that
    won the pot (a bit mask). Unlike the solver's value it does not average all-ins over several boards: the
    hand is played out once, as dealt."""
    n = term_live.shape[1]
    best = -1
    mask = 0
    if term_kind[t] == 0:                              # everyone else folded
        for p in range(n):
            if term_live[t, p] == 1:
                mask = 1 << p
    else:
        for p in range(n):
            if term_live[t, p] == 1:
                if scores[0, p] > best:
                    best = scores[0, p]
                    mask = 1 << p
                elif scores[0, p] == best:
                    mask |= 1 << p
    won = 0
    for p in range(n):
        if mask & (1 << p):
            won += 1
    share = term_pot[t] / won if mask & (1 << hero) else 0.0
    return share - term_inv[t, hero], mask


@njit(parallel=True)
def expand_hands(game, n, tree, val, avg, cards, deals, starts, is_fold, deal_seed, branch_seed, rec, res, dealt,
                 count, over):
    """Play kept hands on from the hero's first postflop decision, for every answer the hero could give.

    Hand k is deal number deals[k] (dealt again from deal_seed + deals[k], as `sample_pool` dealt it) and
    starts at decision node starts[k]; its hero is the player there. At each hero decision every action but
    a fold is followed; everyone else plays `avg` with their own cards, one sampled action at a time. Records
    rec[k, r] = (parent record, action from it, node, column, kind, the solution's action, terminal, winners):
    kind 0 is a hero decision at `node` with `column`; its "solution's action" is one sampled from `avg` when
    the record lies on the hand as the solution plays it (else -1). Kind 1 is the end of the hand: `node` and
    `column` are the last decision and the action taken there, `terminal` the end reached, `winners` a bit
    mask of seats, and res[k, r] the hero's result in bb. dealt[k] = every seat's four cards, then the
    board. count[k]: records; over[k] = 1 if some did not fit."""
    (node_player, node_first, node_nact, node_use2, act_child, term_kind, term_pot, term_inv, term_live,
        node_base, node_sj, node_sc, node_cbase, node_out, node_inv, node_line) = tree
    K = val[0]
    room = rec.shape[1]
    for k in prange(len(starts)):
        deck = np.arange(52)
        cls = np.zeros(n, np.int64)
        cls2 = np.zeros((3, n), np.int64)
        scores = np.zeros((K, n), np.int64)
        board = np.zeros(5, np.int64)
        tmp = np.zeros(4, np.int64)
        lazy = (deck, board, np.zeros((52, 52), np.int64), np.zeros(n, np.int64), np.zeros(1, np.int64))
        np.random.seed(deal_seed + deals[k])
        deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
        for i in range(4 * n):
            dealt[k, i] = deck[i]
        for i in range(5):
            dealt[k, 4 * n + i] = board[i]
        np.random.seed(branch_seed + k)
        hero = node_player[starts[k]]
        st = np.empty((room, 6), np.int64)           # node (or -1 - terminal), parent, via, main, last node, last action
        st[0, 0], st[0, 1], st[0, 2], st[0, 3], st[0, 4], st[0, 5] = starts[k], -1, -1, 1, -1, -1
        top = 1
        cnt = 0
        while top > 0:
            top -= 1
            node, par, via, main, last, lastj = st[top, 0], st[top, 1], st[top, 2], st[top, 3], st[top, 4], st[top, 5]
            while True:
                if cnt >= room:
                    over[k] = 1
                    break
                if node < 0:                         # the end of the hand
                    t = -node - 1
                    x, mask = _own_result(t, hero, scores, term_kind, term_pot, term_inv, term_live)
                    rec[k, cnt, 0], rec[k, cnt, 1], rec[k, cnt, 2], rec[k, cnt, 3] = par, via, last, lastj
                    rec[k, cnt, 4], rec[k, cnt, 5], rec[k, cnt, 6], rec[k, cnt, 7] = 1, -1, t, mask
                    res[k, cnt] = x
                    cnt += 1
                    break
                p = node_player[node]
                c = column(node_use2[node], p, cls, cls2, lazy)
                off, nact, sj = node_first[node], node_nact[node], node_sj[node]
                cell = node_base[node] + c * node_sc[node]
                if p == hero:
                    jm = _sample_action(avg, cell, sj, nact) if main == 1 else -1
                    r = cnt
                    rec[k, r, 0], rec[k, r, 1], rec[k, r, 2], rec[k, r, 3] = par, via, node, c
                    rec[k, r, 4], rec[k, r, 5], rec[k, r, 6], rec[k, r, 7] = 0, jm, -1, 0
                    cnt += 1
                    for j in range(nact - 1, -1, -1):  # first action on top: followed first
                        if is_fold[off + j]:
                            continue
                        if top >= room:
                            over[k] = 1
                            continue
                        ch = act_child[off + j]
                        st[top, 0] = ch
                        st[top, 1], st[top, 2], st[top, 3], st[top, 4], st[top, 5] = r, j, 1 if j == jm else 0, node, j
                        top += 1
                    break
                j = _sample_action(avg, cell, sj, nact)
                last, lastj = node, j
                node = act_child[off + j]
        count[k] = cnt


@njit
def _value_walk(node, trav, r, cls, cls2, scores, eq, lazy, tree, val, avg, slot, qoff, qsum, wsum, wsq):
    """Value of `node` for `trav` with everyone playing `avg`. Where the hero's own reach r > 0, it tries
    every action it plays or that is recorded here; elsewhere it samples, like everyone else."""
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
    if p == trav and r > 0.0:
        s = slot[node_cbase[node] + c]
        v = 0.0
        for j in range(nact):
            pj = avg[cell + j * sj]
            if pj == 0.0 and s < 0:
                continue                                    # never played, not recorded: not needed
            ch = act_child[off + j]
            if ch >= 0:
                x = _value_walk(ch, trav, r * pj, cls, cls2, scores, eq, lazy, tree, val, avg, slot, qoff,
                                qsum, wsum, wsq)
            else:
                x = terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)
            if s >= 0:
                qsum[qoff[s] + j] += r * x
            v += pj * x
        if s >= 0:
            wsum[s] += r
            wsq[s] += r * r
        return v
    j = _sample_action(avg, cell, sj, nact)
    ch = act_child[off + j]
    if ch >= 0:
        return _value_walk(ch, trav, r, cls, cls2, scores, eq, lazy, tree, val, avg, slot, qoff, qsum, wsum, wsq)
    return terminal_value(-ch - 1, trav, cls, scores, eq, term_kind, term_pot, term_inv, term_live, val)


@njit(parallel=True)
def action_values(game, n, tree, val, avg, cards, trav, chunks, iters, base_seed, slot, qoff, qsum, wsum, wsq):
    """`iters` deals per chunk for hero `trav`. slot[node_cbase + column] >= 0 marks a recorded column; its
    action values go to qsum[chunk, qoff[slot] + action] (summed, each weighted by the hero's own reach r),
    and r and r * r to wsum[chunk, slot] and wsq[chunk, slot]."""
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
        q, w, w2 = qsum[ch], wsum[ch], wsq[ch]
        for _ in range(iters):
            deal(game, n, K, deck, cards, cls, cls2, scores, board, tmp)
            _value_walk(0, trav, 1.0, cls, cls2, scores, eq, lazy, tree, val, avg, slot, qoff, q, w, w2)


# ---- choosing the drills ----

def choose(nodes, target, rng, floor=1):
    """Indices of about `target` records, kept in proportion to how often each node comes up (so drills
    dealt evenly from them come up as often as in play), but at least `floor` per node so rare spots still
    appear (owner, 2026-12-14). Chosen at random within each node. Returns (indices, kept per node)."""
    order = np.argsort(nodes, kind="stable")
    uniq, start, cnt = np.unique(nodes[order], return_index=True, return_counts=True)
    want = np.minimum(cnt, np.maximum(floor, np.rint(target * cnt / max(cnt.sum(), 1)).astype(np.int64)))
    keep = [order[s:s + k] if w >= k else rng.choice(order[s:s + k], w, replace=False)
            for s, k, w in zip(start, cnt, want)]
    return (np.sort(np.concatenate(keep)) if keep else np.zeros(0, np.int64)), dict(zip(uniq.tolist(), want.tolist()))


# ---- describing a postflop decision in words ----

STREETS = {1: "flop", 2: "turn", 3: "river"}


def node_paths(flat):
    """Path of every node (the inverse of flat.paths)."""
    out = [None] * len(flat.node_nact)
    for path, node in flat.paths.items():
        out[node] = path
    return out


def _amount(label):
    return float(label.split()[1])


def action_words(label, pot, owe, left):
    """A postflop action as a choice ("Bet 3.75 (half pot)") and as history ("bets 3.75 (half pot)").
    Postflop labels carry the chips the player adds (plo/postflop.py)."""
    if label in ("fold", "check"):
        return label.capitalize(), label + "s"
    if label == "call":
        return f"Call {min(owe, left):g}", f"calls {min(owe, left):g}"
    add = _amount(label)
    if label.startswith("all-in"):
        return f"All-in (puts in {add:g})", f"goes all-in ({add:g})"
    if label.startswith("bet"):
        size = {0.5: " (half pot)", 1.0: " (pot)"}.get(round(add / pot, 2), "")
        return f"Bet {add:g}{size}", f"bets {add:g}{size}"
    return f"Raise pot (puts in {add:g})", f"raises pot ({add:g})"


_SAID = {"fold": "Fold", "check": "Check", "call": "Call", "limp": "Limp", "bet": "Bet", "raise": "Raise",
         "all-in": "All-in"}


def table_at(flat, seats, blinds, stack, path, end=None):
    """The table as the hero sees it at the end of `path`: for every seat, the chips it has left, the chips
    in front of it on this street, whether it folded, and its last action on this street ("" if none yet).
    Preflop the blinds count as chips in front. Preflop nodes carry no chip counts in the joint tree, so the
    preflop part is replayed from the labels (raises name the total); after the flop the tree's own counts
    are used (postflop labels name the chips added). With `end`, the terminal that `path` ends in: the table
    as the hand ends there."""
    n = len(seats)
    inv = list(blinds)
    out = [False] * n
    said = [""] * n
    base = [0.0] * n
    street = 0
    bet = max(blinds)
    for i in range(len(path) + 1):
        if i == len(path) and end is not None:
            inv = [float(x) for x in flat.term_inv[end]]
            out = [not x for x in flat.term_live[end]]
            break
        at = flat.paths[path[:i]]
        now = int(flat.node_use2[at])
        if now > 0:
            inv = [float(x) for x in flat.node_inv[at]]
            out = [bool(x) for x in flat.node_out[at]]
        if now != street:                              # a new street: fresh actions, chips in front start at 0
            street, said, base = now, [""] * n, list(inv)
        if i == len(path):
            break
        label, seat = path[i], int(flat.node_player[at])
        said[seat] = _SAID[label.split()[0]]
        if now == 0:                                   # preflop replay, as plo.spots._describe
            if label == "fold":
                out[seat] = True
            elif label.startswith(("raise", "all-in")):
                bet = float(label.split()[1])
                inv[seat] = bet
            else:
                inv[seat] = bet
    return [dict(seat=seats[s], left=round(stack - inv[s], 2), front=round(inv[s] - base[s], 2), out=out[s],
                 said=said[s] if said[s] or not out[s] else "Folded") for s in range(n)]


def _postflop_lines(flat, seats, stack, path, k):
    """The actions of `path` from index k (the first postflop one) on, in words, by street number."""
    streets = {}
    for i in range(k, len(path)):
        at = flat.paths[path[:i]]
        seat = int(flat.node_player[at])
        inv = flat.node_inv[at]
        live = flat.node_out[at] == 0
        owe = float(inv[live].max() - inv[seat])
        text = action_words(path[i], float(inv.sum()), owe, stack - float(inv[seat]))[1]
        streets.setdefault(int(flat.node_use2[at]), []).append(f"{seats[seat]} {text}")
    return streets


def _first_postflop(flat, path):
    return next(i for i in range(len(path) + 1) if flat.node_use2[flat.paths[path[:i]]] > 0)


def postflop_spot(flat, seats, blinds, stack, node, paths=None):
    """Everything the trainer shows about a postflop decision node, in words."""
    from plo.spots import _describe
    paths = paths or node_paths(flat)
    path = paths[node]
    k = _first_postflop(flat, path)
    pre_history, _, _, _ = _describe(flat, seats, blinds, path[:k])
    streets = _postflop_lines(flat, seats, stack, path, k)
    hero = int(flat.node_player[node])
    street = int(flat.node_use2[node])
    inv = flat.node_inv[node]
    live = flat.node_out[node] == 0
    pot = float(inv.sum())
    owe = float(inv[live].max() - inv[hero])
    left = stack - float(inv[hero])
    first = flat.node_first[node]
    labels = tuple(flat.labels[first:first + flat.node_nact[node]])
    before = [f"{STREETS[s].capitalize()}: {', '.join(streets[s])}" for s in sorted(streets)]
    in_pot = [seats[s] for s in range(len(seats)) if live[s]]
    return dict(
        id="post:" + "/".join(path),
        street=STREETS[street], hero=hero, line="/".join(path[:k]), preflop=pre_history,
        players=len(in_pot),
        title=f"You are {seats[hero]} on the {STREETS[street]}, {'heads-up' if len(in_pot) == 2 else f'{len(in_pot)}-way'}",
        history=f"Preflop: {pre_history}" + "".join(f". {b}" for b in before),
        lines=[dict(street=STREETS[s], acts=streets[s]) for s in sorted(streets)],
        family=f"{pre_history} · {STREETS[street]} · {'facing a bet' if owe > 0 else 'no bet to you'}",
        pot=pot, to_call=owe, behind=left, actions=list(labels),
        texts=[action_words(l, pot, owe, left)[0] for l in labels],
        table=table_at(flat, seats, blinds, stack, path))


def end_spot(flat, seats, blinds, stack, node, j, paths=None):
    """How a hand ends when action number j is taken at decision `node`: the betting in words, the table,
    the pot, and whether the cards are shown (a showdown, or all-in with cards to come) or everyone else
    folded. Hero-free: the trainer adds the hero's result."""
    from plo.spots import _describe
    paths = paths or node_paths(flat)
    path = paths[node] + (flat.labels[flat.node_first[node] + j],)
    t = -int(flat.act_child[flat.node_first[node] + j]) - 1
    k = _first_postflop(flat, path)
    pre_history, _, _, _ = _describe(flat, seats, blinds, path[:k])
    streets = _postflop_lines(flat, seats, stack, path, k)
    before = [f"{STREETS[s].capitalize()}: {', '.join(streets[s])}" for s in sorted(streets)]
    live = [bool(x) for x in flat.term_live[t]]
    return dict(
        id="end:" + "/".join(path), street=STREETS[int(flat.node_use2[node])], preflop=pre_history,
        history=f"Preflop: {pre_history}" + "".join(f". {b}" for b in before),
        lines=[dict(street=STREETS[s], acts=streets[s]) for s in sorted(streets)],
        showdown=int(flat.term_kind[t]) != 0, pot=float(flat.term_pot[t]), live=live,
        table=table_at(flat, seats, blinds, stack, path, end=t))
