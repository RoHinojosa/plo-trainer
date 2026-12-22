"""The trainer's spots: where everyone else has folded, found in the solved tree.

Three groups, for six seats (UTG HJ CO BTN SB BB):
  open     you are first in: the five seats from UTG to SB (the big blind never opens)
  vs_open  one seat raised and the rest folded to you: opener and you in seat order (15 pairs)
  vs_3bet  you raised, a later seat 3-bet, everyone else folded back to you (15 pairs)
  vs_limp  the seat just before you limped in first and the rest folded: HJ>CO, CO>BTN, BTN>SB, SB>BB
           (owner, 2026-12-14: Postflop Baseline v1 limps often, the SB 44% of the time)
The brief's 48 spots (6 + 21 + 21) were for seven seats; with six seats this is 5 + 15 + 15 + 4 = 39.

Two kinds of spot are flagged as least trusted (reports/baseline_v2.md, known limitations): every big blind
spot, and every "you opened, got 3-bet" spot, which is the last decision of the hand for the opener. The
best-response check prices these the least.
"""
from dataclasses import dataclass

GROUPS = {"open": "Opening", "vs_open": "Facing an open", "vs_3bet": "You opened, got 3-bet",
          "vs_limp": "Facing a limp"}
LIMPS = (("HJ", "CO"), ("CO", "BTN"), ("BTN", "SB"), ("SB", "BB"))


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
    caution: str = ""       # why the spot is least trusted, or "" if it is not


def caution(group, hero, n_seats, full_game=False):
    """Why a spot is least trusted, or "" if it is not. In a preflop-only solution facing a 3-bet is the
    hero's last decision; in a solution of the full game (`full_game`) the hand goes on after a call."""
    if hero == n_seats - 1:
        return "big blind spots are the least checked part of the solution"
    return "your last decision in the hand, the least checked kind" if group == "vs_3bet" and not full_game else ""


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

    def add(group, hero, path, key, title):
        history, pot, bet, invested = _describe(flat, seats, blinds, path)
        node = flat.paths[path]
        first, k = flat.node_first[node], flat.node_nact[node]
        out.append(Spot(f"{group}:{key}", group, hero, node, path, title, history, pot,
                        bet - invested[hero], tuple(flat.labels[first:first + k]), caution(group, hero, n)))

    for h in range(n - 1):
        add("open", h, ("fold",) * h, seats[h], f"You are {seats[h]}, everyone folds to you")
    for o in range(n - 1):
        open_path = ("fold",) * o
        open_label = _raise_label(flat, open_path)
        for d in range(o + 1, n):
            path = open_path + (open_label,) + ("fold",) * (d - o - 1)
            add("vs_open", d, path, f"{seats[o]}>{seats[d]}", f"You are {seats[d]}, {seats[o]} raised")
            back = path + (_raise_label(flat, path),) + ("fold",) * (n - 1 - d)
            add("vs_3bet", o, back, f"{seats[o]}>{seats[d]}", f"You are {seats[o]}, you raised and {seats[d]} 3-bet")
    for limper, hero in LIMPS:
        if limper in seats and hero in seats:
            o, d = seats.index(limper), seats.index(hero)
            path = ("fold",) * o + ("limp",) + ("fold",) * (d - o - 1)
            if path in flat.paths:
                add("vs_limp", d, path, f"{limper}>{hero}", f"You are {hero}, {limper} limped")
    return out
