"""The betting tree as flat arrays, which is what the solver kernel walks.

Child codes: >= 0 is a decision node id; < 0 is the terminal with id (-code - 1).
Terminal kinds: 0 someone wins uncontested, 1 showdown with no betting left (plain equity),
2 flop with betting still to come (equity times the realization table), 3 showdown on the hand's own
board only (postflop trees attached to the preflop tree, plo/joint.py).

Table layout. The kernel's tables are one-dimensional. The cell of action j (0-based within its node) and
column c at a node is node_base + j * node_sj + c * node_sc; per-node tables (one value per column) use
node_cbase + c. Dense trees (every node the same number of columns) are laid out row-major, as a
(n_actions, n_columns) array seen flat, so their tables stay two-dimensional on the Python side. Trees
whose streets have different widths (plo/joint.py) store each node as its own (columns, actions) block, so
one hand's actions sit next to each other.
"""
from dataclasses import dataclass, field

import numpy as np

from plo.tree import Node


@dataclass
class Flat:
    n_players: int
    n_columns: int                       # hand classes per node (columns of the regret tables)
    node_player: np.ndarray
    node_first: np.ndarray               # index of the node's first action in the action arrays
    node_nact: np.ndarray
    node_use2: np.ndarray                # 1: the node reads the second class array (Leduc round 2)
    act_child: np.ndarray
    term_kind: np.ndarray
    term_pot: np.ndarray
    term_inv: np.ndarray                 # (terminals, players)
    term_live: np.ndarray                # (terminals, players), 1 if still in the hand
    labels: list = field(default_factory=list)       # label of every action, same order as act_child
    paths: dict = field(default_factory=dict)        # tuple of action labels from the root -> node id
    node_width: np.ndarray = None        # columns of each node; None: every node has n_columns (dense)
    node_out: np.ndarray = None          # (nodes, players) 1 where the seat has folded before this postflop node
    node_inv: np.ndarray = None          # (nodes, players) what such a seat put in (its fixed result is minus this)
    node_line: np.ndarray = None         # postflop root of kept line i: i; other nodes: -1

    def __post_init__(self):
        nn, n = len(self.node_nact), self.n_players
        nact = self.node_nact.astype(np.int64)
        if self.node_width is None:
            self.dense = True
            self.node_width = np.full(nn, self.n_columns, np.int64)
            self.node_base = self.node_first.astype(np.int64) * self.n_columns
            self.node_sj = np.full(nn, self.n_columns, np.int64)
            self.node_sc = np.ones(nn, np.int64)
            self.node_cbase = np.arange(nn, dtype=np.int64) * self.n_columns
        else:
            self.dense = False
            self.node_width = np.asarray(self.node_width, np.int64)
            size = nact * self.node_width
            self.node_base = np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int64)
            self.node_sj = np.ones(nn, np.int64)
            self.node_sc = nact.copy()
            self.node_cbase = np.concatenate([[0], np.cumsum(self.node_width)[:-1]]).astype(np.int64)
        self.n_cells = int((nact * self.node_width).sum())
        self.n_node_cells = int(self.node_width.sum())
        if self.node_out is None:
            self.node_out = np.zeros((nn, n), np.int8)
            self.node_inv = np.zeros((nn, n))
        if self.node_line is None:
            self.node_line = np.full(nn, -1, np.int32)

    @property
    def n_actions(self):
        return len(self.act_child)

    def tree_arrays(self):
        return (self.node_player, self.node_first, self.node_nact, self.node_use2,
                self.act_child, self.term_kind, self.term_pot, self.term_inv, self.term_live,
                self.node_base, self.node_sj, self.node_sc, self.node_cbase,
                self.node_out, self.node_inv, self.node_line)

    def block(self, table, node):
        """The (actions, columns) block of one node in a one-dimensional table (a view)."""
        b, k, w = self.node_base[node], self.node_nact[node], self.node_width[node]
        if self.dense:
            return table[b:b + k * w].reshape(k, w)
        return table[b:b + k * w].reshape(w, k).T

    def cells(self, table, node):
        """One node's slice of a per-node table (one value per column)."""
        b = self.node_cbase[node]
        return table[b:b + self.node_width[node]]


def flatten(root: Node, n_players: int, n_columns: int) -> Flat:
    player, first, nact, use2, child, labels = [], [], [], [], [], []
    kind, pot, inv, live = [], [], [], []
    paths = {}

    def terminal(node):
        kind.append(0 if node.kind == "fold-win" else (1 if node.final else 2))
        pot.append(node.pot)
        inv.append(list(node.invested))
        live.append([1 if p in node.live else 0 for p in range(n_players)])
        return -len(kind)

    def visit(node, path):
        if node.kind != "decision":
            return terminal(node)
        nid = len(player)
        paths[path] = nid
        player.append(node.player)
        first.append(len(child))
        nact.append(len(node.actions))
        use2.append(node.round)
        base = len(child)
        child.extend([0] * len(node.actions))
        labels.extend(node.actions)
        for j, (label, c) in enumerate(zip(node.actions, node.children)):
            child[base + j] = visit(c, path + (label,))
        return nid

    visit(root, ())
    return Flat(
        n_players, n_columns,
        np.array(player, np.int32), np.array(first, np.int32), np.array(nact, np.int32),
        np.array(use2, np.int8), np.array(child, np.int32), np.array(kind, np.int8),
        np.array(pot, np.float64), np.array(inv, np.float64).reshape(len(kind), n_players),
        np.array(live, np.int8).reshape(len(kind), n_players), labels, paths)
