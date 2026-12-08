"""A card is an int 0..51: rank * 4 + suit. Rank 0 = deuce .. 12 = ace. Suits 0..3 = c d h s."""

RANKS = "23456789TJQKA"
SUITS = "cdhs"


def card(rank, suit):
    return rank * 4 + suit


def name(c):
    return RANKS[c >> 2] + SUITS[c & 3]


def parse(text):
    """'Ks 9d 5h' -> [card ints]. Raises ValueError on a bad or repeated card."""
    out = []
    for tok in text.replace(",", " ").split():
        if len(tok) != 2 or tok[0].upper() not in RANKS or tok[1].lower() not in SUITS:
            raise ValueError(f"not a card: {tok!r}")
        c = card(RANKS.index(tok[0].upper()), SUITS.index(tok[1].lower()))
        if c in out:
            raise ValueError(f"repeated card: {tok!r}")
        out.append(c)
    return out


def show(cards):
    return " ".join(name(c) for c in cards)
