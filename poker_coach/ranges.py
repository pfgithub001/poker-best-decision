"""Starting-hand classes, the Vosti 6-max preflop charts, and table positions for 2-9 players."""

import math

from .cards import RANKS, make, rank, suit, rank_char

TOTAL_COMBOS = 1326


def hand_class(c1: int, c2: int) -> str:
    r1, r2 = rank(c1), rank(c2)
    if r1 < r2:
        r1, r2 = r2, r1
    if r1 == r2:
        return rank_char(r1) * 2
    return rank_char(r1) + rank_char(r2) + ("s" if suit(c1) == suit(c2) else "o")


def class_combos(cls: str) -> list[tuple[int, int]]:
    r1, r2 = RANKS.index(cls[0]) + 2, RANKS.index(cls[1]) + 2
    if r1 == r2:
        return [(make(r1, a), make(r1, b)) for a in range(4) for b in range(a + 1, 4)]
    if cls[2] == "s":
        return [(make(r1, s), make(r2, s)) for s in range(4)]
    return [(make(r1, a), make(r2, b)) for a in range(4) for b in range(4) if a != b]


def combo_count(cls: str) -> int:
    return 6 if len(cls) == 2 else (4 if cls[2] == "s" else 12)


ALL_CLASSES = []
for _i, _hi in enumerate(reversed(RANKS)):
    for _lo in reversed(RANKS[: len(RANKS) - _i]):
        if _hi == _lo:
            ALL_CLASSES.append(_hi * 2)
        else:
            ALL_CLASSES.append(_hi + _lo + "s")
            ALL_CLASSES.append(_hi + _lo + "o")


def chen(cls: str) -> float:
    """Bill Chen's starting-hand formula, used to order hands from strongest to weakest."""
    points = {14: 10, 13: 8, 12: 7, 11: 6}
    r1, r2 = RANKS.index(cls[0]) + 2, RANKS.index(cls[1]) + 2
    score = points.get(r1, r1 / 2)
    if r1 == r2:
        return max(5, score * 2)
    if cls[2] == "s":
        score += 2
    gap = r1 - r2 - 1
    score -= {0: 0, 1: 1, 2: 2, 3: 4}.get(gap, 5)
    if gap <= 1 and r1 < 12:
        score += 1
    return math.ceil(score)


RANKED_CLASSES = sorted(
    ALL_CLASSES,
    key=lambda c: (chen(c), len(c) == 2, RANKS.index(c[0]), RANKS.index(c[1]), c.endswith("s")),
    reverse=True,
)


def top_percent(pct: float) -> set[str]:
    """Strongest hand classes making up about `pct` (0..1) of all combos."""
    out, total = set(), 0
    for cls in RANKED_CLASSES:
        if total >= pct * TOTAL_COMBOS:
            break
        out.add(cls)
        total += combo_count(cls)
    return out


def expand(spec: str) -> set[str]:
    """Hand classes from range notation: 'AA AKs 77+ ATs+ A2s-A9s 22-66 96s+'.

    'XYs+' keeps the high card and raises the kicker up to one below it; 'A2s-A9s' is a kicker range.
    """
    out = set()
    for tok in spec.replace(",", " ").split():
        if "-" in tok:
            a, b = tok.split("-")
            if a[0] == a[1]:  # pairs 22-66
                lo, hi = sorted((RANKS.index(a[0]), RANKS.index(b[0])))
                out |= {RANKS[r] * 2 for r in range(lo, hi + 1)}
            else:
                lo, hi = sorted((RANKS.index(a[1]), RANKS.index(b[1])))
                out |= {a[0] + RANKS[r] + a[2] for r in range(lo, hi + 1)}
        elif tok.endswith("+"):
            t = tok[:-1]
            if len(t) == 2:  # pairs 77+
                out |= {RANKS[r] * 2 for r in range(RANKS.index(t[0]), len(RANKS))}
            else:
                hi = RANKS.index(t[0])
                out |= {t[0] + RANKS[r] + t[2] for r in range(RANKS.index(t[1]), hi)}
        else:
            out.add(tok)
    bad = out - set(ALL_CLASSES)
    if bad:
        raise ValueError(f"bad hand classes {sorted(bad)} in {spec!r}")
    return out


def band(lo: float, hi: float) -> set[str]:
    return top_percent(hi) - top_percent(lo)


def range_percent(classes) -> float:
    return sum(combo_count(c) for c in classes) / TOTAL_COMBOS


# Vosti, "Preflop Hand Charts for a Tight, Solid, and Aggressive Game" (raise when folded to you).
CHARTS = {
    "UTG": set("AA KK QQ JJ TT 99 88 77 66 55 AKs AQs AJs ATs KQs KJs AKo AQo AJo KQo".split()),
    "UTG+1": set(
        "AA KK QQ JJ TT 99 88 77 66 55 44 33 22 AKs AQs AJs ATs A9s KQs KJs KTs QJs "
        "AKo AQo AJo ATo KQo KJo".split()
    ),
    "CO": set(
        "AA AKs AQs AJs ATs A9s A8s A7s A6s A5s A4s A3s A2s AKo KK KQs KJs KTs K9s AQo KQo QQ "
        "QJs QTs Q9s AJo KJo QJo JJ JTs J9s J8s ATo KTo QTo JTo TT T9s T8s A9o T9o 99 98s 97s "
        "A8o 88 87s 77 76s 66 55 44 33 22".split()
    ),
    "BTN": set(
        "AA AKs AQs AJs ATs A9s A8s A7s A6s A5s A4s A3s A2s AKo KK KQs KJs KTs K9s K8s K7s K6s "
        "AQo KQo QQ QJs QTs Q9s Q8s Q7s AJo KJo QJo JJ JTs J9s J8s J7s ATo KTo QTo JTo TT T9s "
        "T8s T7s A9o K9o Q9o J9o T9o 99 98s 97s 96s A8o J8o T8o 98o 88 87s 86s A7o 87o 77 76s "
        "A6o 76o 66 65s 64s A5o 65o 55 54s 53s A4o 44 43s A3o 33 32s A2o 22".split()
    ),
    # When folded to you in the small blind.
    "SB": set(
        "AA AKs AQs AJs ATs A9s A8s A7s A6s A5s A4s A3s A2s AKo KK KQs KJs KTs K9s AQo KQo QQ "
        "QJs QTs Q9s AJo KJo QJo JJ JTs J9s J8s ATo KTo QTo JTo TT T9s T8s T7s A9o J9o T9o 99 "
        "98s 97s A8o 98o 88 87s 86s A7o 87o 77 76s A6o 66 65s 55 44 33 22".split()
    ),
    # Limpers ahead and you are in the small or big blind.
    "BLIND_VS_LIMPERS": set("AA KK QQ JJ TT 99 AKs AQs AJs KQs AKo AQo".split()),
    # You are in the BB and the SB just completed.
    "BB_VS_SB": set(
        "AA AKs AQs AJs ATs A9s A8s A7s A6s A5s A4s A3s A2s AKo KK KQs KJs KTs K9s K8s AQo KQo "
        "QQ QJs QTs Q9s AJo KJo QJo JJ JTs J9s J8s J7s ATo KTo QTo JTo TT T9s T8s T7s A9o K9o "
        "Q9o J9o T9o 99 98s 97s A8o J8o T8o 98o 88 87s 86s A7o 87o 77 76s 75s A6o 76o 66 65s "
        "A5o 55 54s 44 33 22".split()
    ),
}
# Not from the book: extra early seats at 7-9 handed tables use a tighter UTG chart.
CHARTS["EP"] = CHARTS["UTG"] - {"66", "55", "AJo", "KJs"}

# (seat label, chart key) in preflop action order.
TABLES = {
    2: [("BTN", "BTN"), ("BB", "BB")],
    3: [("BTN", "BTN"), ("SB", "SB"), ("BB", "BB")],
    4: [("CO", "CO"), ("BTN", "BTN"), ("SB", "SB"), ("BB", "BB")],
    5: [("HJ", "UTG+1"), ("CO", "CO"), ("BTN", "BTN"), ("SB", "SB"), ("BB", "BB")],
    6: [("UTG", "UTG"), ("UTG+1", "UTG+1"), ("CO", "CO"), ("BTN", "BTN"), ("SB", "SB"), ("BB", "BB")],
    7: [("UTG", "EP"), ("MP", "UTG"), ("HJ", "UTG+1"), ("CO", "CO"), ("BTN", "BTN"), ("SB", "SB"),
        ("BB", "BB")],
    8: [("UTG", "EP"), ("UTG+1", "EP"), ("MP", "UTG"), ("HJ", "UTG+1"), ("CO", "CO"), ("BTN", "BTN"),
        ("SB", "SB"), ("BB", "BB")],
    9: [("UTG", "EP"), ("UTG+1", "EP"), ("UTG+2", "EP"), ("MP", "UTG"), ("HJ", "UTG+1"), ("CO", "CO"),
        ("BTN", "BTN"), ("SB", "SB"), ("BB", "BB")],
}


def position_group(chart: str) -> str:
    if chart in ("EP", "UTG", "UTG+1"):
        return "early"
    if chart in ("CO", "BTN"):
        return "late"
    return "blind"


SUITED_CONNECTORS = set("54s 65s 76s 87s 98s T9s".split())
SMALL_PAIRS = set("22 33 44 55 66 77".split())
MEDIUM_PAIRS = set("88 99 TT".split())
