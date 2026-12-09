"""A plain-words description of a four-card hand, worked out by code: suits, pairs, connection."""
from collections import Counter

PLURAL = ["Deuces", "Treys", "Fours", "Fives", "Sixes", "Sevens", "Eights", "Nines", "Tens",
          "Jacks", "Queens", "Kings", "Aces"]
SHAPE = {(2, 2): "double-suited", (2, 1, 1): "single-suited", (1, 1, 1, 1): "rainbow",
         (3, 1): "three of one suit", (4,): "all one suit"}


def _span(ranks):
    """Smallest spread of the distinct ranks, counting an ace as low as well as high."""
    spans = [max(ranks) - min(ranks)]
    if 12 in ranks:
        low = sorted([-1 if r == 12 else r for r in ranks])
        spans.append(low[-1] - low[0])
    return min(spans)


def describe(cards):
    ranks = [c >> 2 for c in cards]
    shape = SHAPE[tuple(sorted(Counter(c & 3 for c in cards).values(), reverse=True))]
    count = Counter(ranks)
    sizes = sorted(count.values(), reverse=True)
    parts = [shape]
    if sizes == [2, 1, 1]:
        parts.append("pair of " + PLURAL[[r for r, k in count.items() if k == 2][0]])
    elif sizes == [2, 2]:
        high, low = sorted(count, reverse=True)
        parts.append(f"two pair, {PLURAL[high]} and {PLURAL[low]}")
    elif sizes == [3, 1]:
        parts.append("trip " + PLURAL[[r for r, k in count.items() if k == 3][0]])
    elif sizes == [4]:
        parts.append("four " + PLURAL[ranks[0]])
    else:
        span = _span(ranks)
        if span == 3:
            parts.append("rundown")
        elif span == 4:
            parts.append("rundown with one gap")
        elif any(_span(list(t)) <= 3 for t in ((a, b, c) for a in ranks for b in ranks for c in ranks
                                                if a < b < c)):
            parts.append("three connected and a dangler")
        else:
            parts.append("scattered")
    ace_suits = [c & 3 for c in cards if c >> 2 == 12]
    if any(sum(1 for c in cards if c & 3 == s) > 1 for s in ace_suits):
        parts.append("ace-suited")
    return ", ".join(parts)
