"""Card representation and parsing.

A card is an int 0..51: (rank - 2) * 4 + suit, rank 2..14 (A = 14), suit 0..3 (c, d, h, s).
"""

RANKS = "23456789TJQKA"
SUITS = "cdhs"
SUIT_SYMBOLS = "♣♦♥♠"
_SYMBOL_TO_SUIT = {"♣": "c", "♦": "d", "♥": "h", "♠": "s"}

DECK = tuple(range(52))


def make(rank: int, suit: int) -> int:
    return (rank - 2) * 4 + suit


def rank(card: int) -> int:
    return card // 4 + 2


def suit(card: int) -> int:
    return card % 4


def rank_char(r: int) -> str:
    return RANKS[r - 2]


def card_str(card: int) -> str:
    return rank_char(rank(card)) + SUIT_SYMBOLS[suit(card)]


def cards_str(cards) -> str:
    return " ".join(card_str(c) for c in cards)


def parse_cards(text: str, count: int | None = None, dead=()) -> list[int]:
    """Parse 'AhKd', 'Ah Kd', 'ah,kd' or '10h 9h'. Raises ValueError with a friendly message."""
    s = text.strip()
    for sym, letter in _SYMBOL_TO_SUIT.items():
        s = s.replace(sym, letter)
    s = s.replace(",", " ").replace("10", "T")
    s = "".join(s.split())
    if len(s) % 2:
        raise ValueError(f"Could not read '{text}'. Use rank+suit, e.g. Ah Kd, Tc, 9s.")
    cards = []
    for i in range(0, len(s), 2):
        r, su = s[i].upper(), s[i + 1].lower()
        if r not in RANKS or su not in SUITS:
            raise ValueError(f"'{s[i:i+2]}' is not a card. Ranks: {RANKS}, suits: c d h s.")
        cards.append(make(RANKS.index(r) + 2, SUITS.index(su)))
    if len(set(cards)) != len(cards):
        raise ValueError("The same card was entered twice.")
    used = set(cards) & set(dead)
    if used:
        raise ValueError(f"{cards_str(sorted(used))} is already in play.")
    if count is not None and len(cards) != count:
        raise ValueError(f"Expected {count} card(s), got {len(cards)}.")
    return cards
