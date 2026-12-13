"""Hand evaluator for 1 to 7 cards. Higher tuple = better hand."""

HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)

CATEGORY_NAMES = (
    "high card", "pair", "two pair", "three of a kind", "straight",
    "flush", "full house", "four of a kind", "straight flush",
)


def straight_high(mask: int) -> int:
    """Highest straight in a rank bitmask (bit r set for rank r), 0 if none. Handles the wheel."""
    if mask & (1 << 14):
        mask |= 1 << 1
    for high in range(14, 4, -1):
        window = 0b11111 << (high - 4)
        if mask & window == window:
            return high
    return 0


def evaluate(cards) -> tuple:
    counts = [0] * 15
    suit_counts = [0] * 4
    suit_masks = [0] * 4
    mask = 0
    for c in cards:
        r = (c >> 2) + 2
        s = c & 3
        counts[r] += 1
        suit_counts[s] += 1
        suit_masks[s] |= 1 << r
        mask |= 1 << r

    flush_hand = None
    for s in range(4):
        if suit_counts[s] >= 5:
            sm = suit_masks[s]
            high = straight_high(sm)
            if high:
                return (STRAIGHT_FLUSH, high)
            flush_hand = (FLUSH, *[r for r in range(14, 1, -1) if sm >> r & 1][:5])
            break

    quads, trips, pairs, singles = [], [], [], []
    for r in range(14, 1, -1):
        n = counts[r]
        if n == 4:
            quads.append(r)
        elif n == 3:
            trips.append(r)
        elif n == 2:
            pairs.append(r)
        elif n == 1:
            singles.append(r)

    if quads:
        q = quads[0]
        kicker = max((r for r in range(14, 1, -1) if counts[r] and r != q), default=0)
        return (QUADS, q, kicker)
    if trips and (len(trips) > 1 or pairs):
        second = max(trips[1] if len(trips) > 1 else 0, pairs[0] if pairs else 0)
        return (FULL_HOUSE, trips[0], second)
    if flush_hand:
        return flush_hand
    high = straight_high(mask)
    if high:
        return (STRAIGHT, high)
    if trips:
        return (TRIPS, trips[0], *singles[:2])
    if len(pairs) >= 2:
        p0, p1 = pairs[0], pairs[1]
        kicker = max((r for r in range(14, 1, -1) if counts[r] and r not in (p0, p1)), default=0)
        return (TWO_PAIR, p0, p1, kicker)
    if pairs:
        return (PAIR, pairs[0], *singles[:3])
    return (HIGH_CARD, *singles[:5])


def category_name(value: tuple) -> str:
    return CATEGORY_NAMES[value[0]]
