"""The preflop tree with postflop trees attached at the kept flop lines (POSTFLOP_PLAN.md M5, reports/m5_plan.md).

A preflop ending at a flop with betting left is either
- a kept line: its postflop tree (plo/postflop.py) is attached there, so the hand is played out on the flop,
  turn and river and ends at a fold or a showdown on the hand's own board (terminal kind 3); or
- any other line (1.2% of deals, including 4-way and larger pots): it keeps the frozen flop value of
  Baseline v2 (terminal kind 2), flagged as least trusted (owner, 2026-12-13).

Postflop players are mapped back to their seats, and pots and amounts put in carry over from preflop. A
node's betting round is 0 preflop, 1 flop, 2 turn, 3 river; each round has its own number of columns.
"""
import numpy as np

from plo import postflop
from plo.flat import Flat


def order_after_flop(seats, n):
    """Seats in their order of play after the flop: SB first, BTN last."""
    return sorted(seats, key=lambda s: (s - (n - 2)) % n)


def flop_endings(root):
    """Index of every preflop terminal, in the order plo.flat.flatten numbers them, for each flop with betting
    left: list of (terminal index, path, node)."""
    out, count = [], [0]

    def visit(node, path):
        if node.kind != "decision":
            if node.kind == "flop" and not node.final:
                out.append((count[0], path, node))
            count[0] += 1
            return
        for label, c in zip(node.actions, node.children):
            visit(c, path + (label,))
    visit(root, ())
    return out


def flatten(root, n, kept, stack, widths, menus=None):
    """Flat tree of the preflop tree `root` with the kept lines' postflop trees attached.
    `kept`: {preflop terminal index (as numbered by plo.flat.flatten): line number}.
    `widths`: columns on each betting round (preflop, flop, turn, river); all equal gives a dense tree.
    `menus`: function (players in the pot) -> postflop menu; default heads-up for 2, multiway otherwise."""
    menus = menus or (lambda k: postflop.HEADS_UP if k == 2 else postflop.MULTIWAY)
    player, first, nact, use2, child, labels = [], [], [], [], [], []
    kind, pot, inv, live = [], [], [], []
    out_rows, inv_rows, line_of = [], [], []
    paths = {}
    count = [0]

    def terminal(k, p, invested, live_seats):
        kind.append(k)
        pot.append(p)
        inv.append(list(invested))
        live.append([1 if s in live_seats else 0 for s in range(n)])
        return -len(kind)

    def node_row(seat, rnd, actions, path, out_row, inv_row, line):
        nid = len(player)
        paths[path] = nid
        player.append(seat)
        first.append(len(child))
        nact.append(len(actions))
        use2.append(rnd)
        child.extend([0] * len(actions))
        labels.extend(actions)
        out_rows.append(out_row)
        inv_rows.append(inv_row)
        line_of.append(line)
        return nid

    def visit_post(node, path, seats, base_inv, line):
        full = list(base_inv)
        for i, s in enumerate(seats):
            full[s] = node.invested[i]
        live_seats = {seats[i] for i in node.live}
        if node.kind != "decision":
            return terminal(0 if node.kind == "fold-win" else 3, node.pot, full, live_seats)
        out_row = [0 if s in live_seats else 1 for s in range(n)]    # folded before here: result fixed
        nid = node_row(seats[node.player], node.round + 1, node.actions, path, out_row, full, line)
        base = first[nid]
        for j, (label, c) in enumerate(zip(node.actions, node.children)):
            child[base + j] = visit_post(c, path + (label,), seats, base_inv, -1)
        return nid

    def visit(node, path):
        if node.kind != "decision":
            t = count[0]
            count[0] += 1
            if node.kind == "flop" and not node.final and t in kept:
                seats = order_after_flop(node.live, n)
                tree = postflop.build(node.pot, [node.invested[s] for s in seats], stack, **menus(len(seats)))
                assert tree.kind == "decision"
                return visit_post(tree, path, seats, node.invested, kept[t])
            return terminal(0 if node.kind == "fold-win" else (1 if node.final else 2), node.pot, node.invested,
                            node.live)
        nid = node_row(node.player, 0, node.actions, path, [0] * n, [0.0] * n, -1)
        base = first[nid]
        for j, (label, c) in enumerate(zip(node.actions, node.children)):
            child[base + j] = visit(c, path + (label,))
        return nid

    visit(root, ())
    widths = [int(w) for w in widths]
    use2 = np.array(use2, np.int8)
    dense = len(set(widths)) == 1
    return Flat(
        n, max(widths),
        np.array(player, np.int32), np.array(first, np.int32), np.array(nact, np.int32), use2,
        np.array(child, np.int32), np.array(kind, np.int8), np.array(pot, np.float64),
        np.array(inv, np.float64).reshape(len(kind), n), np.array(live, np.int8).reshape(len(kind), n),
        labels, paths,
        node_width=None if dense else np.array(widths, np.int64)[use2],
        node_out=np.array(out_rows, np.int8).reshape(len(player), n),
        node_inv=np.array(inv_rows, np.float64).reshape(len(player), n),
        node_line=np.array(line_of, np.int32))


def line_of_node(flat):
    """Kept line of every node: its line number for the nodes of that line's postflop tree, -1 for preflop."""
    owner = np.full(len(flat.node_nact), -1, np.int64)
    for r in np.flatnonzero(flat.node_line >= 0):
        stack = [int(r)]
        while stack:
            x = stack.pop()
            owner[x] = flat.node_line[r]
            a, k = flat.node_first[x], flat.node_nact[x]
            stack.extend(int(c) for c in flat.act_child[a:a + k] if c >= 0)
    return owner


def size(flat):
    """Decision nodes and actions per betting round (preflop, flop, turn, river), cells, terminals by kind."""
    nodes, acts = [0, 0, 0, 0], [0, 0, 0, 0]
    for node, r in enumerate(flat.node_use2):
        nodes[r] += 1
        acts[r] += int(flat.node_nact[node])
    return dict(nodes=nodes, actions=acts, cells=flat.n_cells,
                terminals=np.bincount(flat.term_kind, minlength=4).tolist())
