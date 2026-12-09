"""The preflop betting tree, built from config.toml.

Rules (the exact list is also in DECISIONS.md):
- Seats act UTG, MP, HJ, CO, BTN, SB, BB. Blinds are posted; nobody has "acted" yet.
- Actions: fold, call (limp when unraised; the big blind "checks"), or pot raise.
- A pot raise goes to: current bet + pot + the caller's call amount.
- A raise to `all_in_fraction` of the stack or more, or past the stack, is an all-in instead.
- After a raise, at most `max_callers` players may call it. A capped player may fold or raise,
  or call if the call puts them all-in. Limps do not count toward the cap unless configured to.
- Limps (calling the big blind) exist only if `limps` is on; the small blind needs `sb_may_complete`.
- A node is a decision point when the player to act has two or more actions.
"""
from dataclasses import dataclass, field

from plo.config import Config


@dataclass
class Node:
    player: int = -1                    # seat index of the player to act; -1 for a terminal
    actions: list = field(default_factory=list)    # labels: "fold", "call", "raise 12", "all-in 30"
    children: list = field(default_factory=list)
    pot: float = 0.0
    live: tuple = ()                    # seats still in the hand
    kind: str = "decision"              # "decision", "fold-win" or "flop" (betting is over, 2+ live)
    invested: tuple = ()                # chips each seat has put in, at this node
    final: bool = False                 # flop/showdown ending with no betting left (an all-in)
    round: int = 0                      # betting round; only the small test games use more than 0


def build(cfg: Config):
    n, stack = len(cfg.seats), cfg.stack_bb
    bb_seat, sb_seat = n - 1, n - 2
    invested = [0.0] * n
    invested[sb_seat], invested[bb_seat] = cfg.small_blind, cfg.big_blind

    def rec(inv, folded, allin, acted, bet, callers, raised, pos):
        live = tuple(i for i in range(n) if not folded[i])
        pot = sum(inv)
        if len(live) == 1:
            return Node(pot=pot, live=live, kind="fold-win", invested=tuple(inv))
        for k in range(n):
            i = (pos + k) % n
            if not folded[i] and not allin[i] and (not acted[i] or inv[i] < bet):
                break
        else:
            can_bet = sum(1 for j in live if not allin[j])
            return Node(pot=pot, live=live, kind="flop", invested=tuple(inv), final=can_bet <= 1)

        owe = bet - inv[i]
        options = []                     # (label, kind)
        if owe > 0:
            options.append(("fold", "fold"))
        if not raised:
            if i == bb_seat:
                options.append(("check", "call"))
            elif (cfg.limps and (i != sb_seat or cfg.sb_may_complete)
                  and (not cfg.limps_count_toward_cap or callers < cfg.max_callers)):
                options.append(("limp", "call"))
        elif callers < cfg.max_callers or owe >= stack - inv[i]:
            options.append(("call", "call"))
        if stack - inv[i] > owe:
            to = bet + pot + owe
            to = stack if to >= cfg.all_in_fraction * stack - 1e-9 else to
            options.append((f"all-in {to:g}" if to >= stack else f"raise {to:g}", ("raise", to)))

        node = Node(player=i, pot=pot, live=live)
        for label, kind in options:
            inv2, folded2, allin2, acted2 = inv[:], folded[:], allin[:], acted[:]
            acted2[i] = True
            if kind == "fold":
                folded2[i] = True
                child = rec(inv2, folded2, allin2, acted2, bet, callers, raised, (i + 1) % n)
            elif kind == "call":
                inv2[i] = min(bet, stack)
                allin2[i] = inv2[i] >= stack
                counts = raised or cfg.limps_count_toward_cap
                child = rec(inv2, folded2, allin2, acted2, bet,
                            callers + (1 if counts and label != "check" else 0), raised, (i + 1) % n)
            else:
                to = kind[1]
                inv2[i], allin2[i] = to, to >= stack
                acted2 = [j == i for j in range(n)]
                child = rec(inv2, folded2, allin2, acted2, to, 0, True, (i + 1) % n)
            node.actions.append(label)
            node.children.append(child)
        return node

    return rec(invested, [False] * n, [False] * n, [False] * n, cfg.big_blind, 0, False, 0)


def count(root):
    """(decision points, decision-actions, flop endings, fold-win endings)."""
    nodes = actions = flops = folds = 0
    stack = [root]
    while stack:
        node = stack.pop()
        if node.kind == "flop":
            flops += 1
        elif node.kind == "fold-win":
            folds += 1
        else:
            nodes += 1
            actions += len(node.actions)
            stack.extend(node.children)
    return nodes, actions, flops, folds
