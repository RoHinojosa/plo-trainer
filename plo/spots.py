"""The trainer's spots: where everyone else has folded, found in the solved tree.

Three groups, for six seats (UTG HJ CO BTN SB BB):
  open     you are first in: the five seats from UTG to SB (the big blind never opens)
  vs_open  one seat raised and the rest folded to you: opener and you in seat order (15 pairs)
  vs_3bet  you raised, a later seat 3-bet, everyone else folded back to you (15 pairs)
The brief's 48 spots (6 + 21 + 21) were for seven seats; with six seats this is 5 + 15 + 15 = 35.
"""
from dataclasses import dataclass

GROUPS = {"open": "Opening", "vs_open": "Facing an open", "vs_3bet": "You opened, got 3-bet"}


@dataclass(frozen=True)
class Spot:
    id: str                 # stable key stored in the history, e.g. "vs_open:UTG>BB"
    group: str
    hero: int               # seat index
    node: int               # decision node in the flat tree
    path: tuple             # actions from the root to this node
    title: str
    history: str            # who did what before you
    pot: float
    to_call: float
    actions: tuple          # labels offered to the hero


def _raise_label(flat, path):
    node = flat.paths[path]
    first = flat.node_first[node]
    for j in range(flat.node_nact[node]):
        label = flat.labels[first + j]
        if label.startswith(("raise", "all-in")):
            return label
    raise KeyError(path)


def _describe(flat, seats, blinds, path):
    """Replay `path`: who acted, what they did, and the chips in the pot afterwards."""
    invested = list(blinds)
    bet = max(invested)
    said = []
    for i, label in enumerate(path):
        seat = int(flat.node_player[flat.paths[path[:i]]])
        if label == "fold":
            continue
        if label.startswith(("raise", "all-in")):
            bet = float(label.split()[1])
            invested[seat] = bet
            said.append(f"{seats[seat]} {'raises' if label.startswith('raise') else 'goes all-in'} to {label.split()[1]}")
        else:
            invested[seat] = bet
            said.append(f"{seats[seat]} {'limps' if label == 'limp' else label + 's'}")
    return ", ".join(said) or "everyone folds", sum(invested), bet, invested


def spots(flat, seats, small_blind=0.5, big_blind=1.0):
    n = len(seats)
    blinds = [0.0] * n
    blinds[n - 2], blinds[n - 1] = small_blind, big_blind
    out = []

    def add(group, hero, path, title):
        history, pot, bet, invested = _describe(flat, seats, blinds, path)
        node = flat.paths[path]
        first, k = flat.node_first[node], flat.node_nact[node]
        out.append(Spot(f"{group}:{title.split(':')[0]}", group, hero, node, path, title, history, pot,
                        bet - invested[hero], tuple(flat.labels[first:first + k])))

    for h in range(n - 1):
        add("open", h, ("fold",) * h, f"{seats[h]}: everyone folds to you")
    for o in range(n - 1):
        open_path = ("fold",) * o
        open_label = _raise_label(flat, open_path)
        for d in range(o + 1, n):
            path = open_path + (open_label,) + ("fold",) * (d - o - 1)
            add("vs_open", d, path, f"{seats[o]}>{seats[d]}: {seats[o]} raised, you are {seats[d]}")
            if d < n:
                three = path + (_raise_label(flat, path),)
                back = three + ("fold",) * (n - 1 - d)
                add("vs_3bet", o, back, f"{seats[o]}>{seats[d]}: you are {seats[o]}, {seats[d]} 3-bet")
    return out
