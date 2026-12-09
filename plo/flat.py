"""The betting tree as flat arrays, which is what the solver kernel walks.

Child codes: >= 0 is a decision node id; < 0 is the terminal with id (-code - 1).
Terminal kinds: 0 someone wins uncontested, 1 showdown with no betting left (plain equity),
2 flop with betting still to come (equity times the realization table).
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

    @property
    def n_actions(self):
        return len(self.act_child)

    def tree_arrays(self):
        return (self.node_player, self.node_first, self.node_nact, self.node_use2,
                self.act_child, self.term_kind, self.term_pot, self.term_inv, self.term_live)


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
