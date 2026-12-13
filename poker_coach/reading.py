"""Estimate each opponent's range from position, player type and the actions taken (Vosti ch.22, Clarke)."""

from . import charts as C
from .board import AIR, WEAK, MEDIUM, STRONG, MONSTER, made_hand, quick_draw
from .game import PREFLOP, Hand
from .profiles import is_fish, profile, ptype as _ptype
from .ranges import band, class_combos, expand, range_percent, top_percent

# Share of hands (strongest first) each player type takes a preflop line with: (exclude top, up to).
# Columns: tag, lag, nit, fish, station, maniac, whale.
_BANDS = {
    "limp": ((0.06, 0.30), (0.08, 0.35), (0.05, 0.15), (0.04, 0.55), (0.03, 0.60), (0.10, 0.45), (0.02, 0.85)),
    "complete": ((0.10, 0.60), (0.12, 0.60), (0.08, 0.40), (0.04, 0.70), (0.03, 0.75), (0.10, 0.60), (0.02, 0.90)),
    "check": ((0.08, 1.0), (0.12, 1.0), (0.06, 1.0), (0.04, 1.0), (0.03, 1.0), (0.20, 1.0), (0.03, 1.0)),
    "call": ((0.035, 0.22), (0.06, 0.32), (0.03, 0.12), (0.03, 0.45), (0.02, 0.55), (0.08, 0.40), (0.02, 0.70)),
    "call_bb": ((0.035, 0.35), (0.06, 0.45), (0.03, 0.25), (0.03, 0.55), (0.02, 0.65), (0.08, 0.50), (0.02, 0.80)),
    "3bet": ((0, 0.045), (0, 0.09), (0, 0.025), (0, 0.03), (0, 0.02), (0, 0.12), (0, 0.04)),
    "call3bet": ((0.02, 0.08), (0.03, 0.12), (0.015, 0.05), (0.02, 0.20), (0.02, 0.30), (0.03, 0.20), (0.02, 0.35)),
    "4bet": ((0, 0.025), (0, 0.04), (0, 0.02), (0, 0.025), (0, 0.02), (0, 0.08), (0, 0.025)),
    "call4bet": ((0, 0.025), (0, 0.035), (0, 0.02), (0, 0.03), (0, 0.05), (0, 0.06), (0, 0.05)),
}
_COLS = ("tag", "lag", "nit", "fish", "station", "maniac", "whale")
PREFLOP_BANDS = {line: dict(zip(_COLS, rows)) for line, rows in _BANDS.items()}
# Regs 3-bet polar (Clarke §10.1): value at the top plus blocker/suited bluffs.
POLAR_BLUFFS = expand("A5s A4s A3s A2s KQo AJo KJo 98s 87s 76s 65s QTs J9s")

# How likely a hand of each tier is to take a postflop action (relative weights).
ACTION_WEIGHTS = {
    "bet": {MONSTER: 1.0, STRONG: 1.0, MEDIUM: 0.55, WEAK: 0.3, AIR: 0.2},
    "raise": {MONSTER: 1.0, STRONG: 0.6, MEDIUM: 0.2, WEAK: 0.08, AIR: 0.06},
    "call": {MONSTER: 0.6, STRONG: 1.0, MEDIUM: 1.0, WEAK: 0.6, AIR: 0.12},
    "check": {MONSTER: 0.4, STRONG: 0.6, MEDIUM: 1.0, WEAK: 1.0, AIR: 1.0},
}
TYPE_OVERRIDES = {
    "lag": {("bet", AIR): 0.4, ("bet", WEAK): 0.45, ("raise", AIR): 0.2, ("raise", WEAK): 0.2},
    "fish": {("bet", MEDIUM): 0.8, ("bet", WEAK): 0.6, ("call", WEAK): 1.0, ("call", AIR): 0.4,
             ("check", MONSTER): 0.7},
    "nit": {("bet", AIR): 0.1, ("bet", WEAK): 0.2, ("raise", AIR): 0.02, ("raise", WEAK): 0.04,
            ("call", AIR): 0.05, ("call", WEAK): 0.4},
    "station": {("call", WEAK): 1.0, ("call", AIR): 0.5, ("bet", WEAK): 0.2, ("bet", AIR): 0.1,
                ("raise", STRONG): 0.4, ("raise", MEDIUM): 0.1, ("check", MONSTER): 0.8},
    "maniac": {("bet", AIR): 0.55, ("bet", WEAK): 0.6, ("bet", MEDIUM): 0.8, ("raise", AIR): 0.3,
               ("raise", WEAK): 0.3, ("raise", MEDIUM): 0.35, ("call", AIR): 0.3, ("call", WEAK): 0.8},
    "whale": {("bet", MEDIUM): 0.7, ("bet", WEAK): 0.5, ("call", WEAK): 1.0, ("call", AIR): 0.5,
              ("check", MONSTER): 0.8},
}
DRAW_FLOOR = {"bet": (0.4, 0.8), "raise": (0.2, 0.5), "call": (0.6, 1.0), "check": (1.0, 0.8)}


def preflop_line(hand: Hand, i: int) -> str:
    """Name the last voluntary preflop action of seat i: open, limp, call, 3bet, ... or 'none'."""
    raises = 0
    line = "none"
    for a in hand.street_actions(PREFLOP):
        if a.seat == i:
            if a.kind == "raise":
                line = ("open", "3bet", "4bet")[min(raises, 2)]
            elif a.kind == "call":
                if raises == 0:
                    line = "complete" if i == hand.sb_seat else "limp"
                else:
                    line = ("call", "call3bet", "call4bet")[min(raises - 1, 2)]
            elif a.kind == "check":
                line = "check"
        if a.kind == "raise":
            raises += 1
    return line


def preflop_classes(hand: Hand, i: int) -> tuple[set, str]:
    seat = hand.seats[i]
    t = _ptype(seat.ptype)
    line = preflop_line(hand, i)
    if line == "open":
        if is_fish(t):
            classes = top_percent(min(0.5, max(0.12, profile(t).pfr / 100 * 2)))
        else:
            chart = C.OPEN.get(C.pos(seat.chart), C.OPEN["BU"])
            if t == "lag":
                chart = top_percent(min(0.6, range_percent(chart) * 1.4))
            elif t == "nit":
                chart = chart & top_percent(max(0.06, range_percent(chart) * 0.6))
            classes = chart
    elif line == "none":
        classes = top_percent(1.0)
    elif line == "3bet" and not is_fish(t):
        hi = PREFLOP_BANDS["3bet"][t][1]
        classes = top_percent(hi * 0.45) | POLAR_BLUFFS
    else:
        key = "call_bb" if line == "call" and i == hand.bb_seat else line
        lo, hi = PREFLOP_BANDS[key][t]
        classes = band(lo, hi)
    return classes, line


def villain_range(hand: Hand, i: int) -> tuple[dict, str]:
    """Weighted combos for seat i, narrowed by its actions on each street so far."""
    classes, line = preflop_classes(hand, i)
    weights = {}
    for cls in classes:
        for combo in class_combos(cls):
            weights[combo] = 1.0
    t = _ptype(hand.seats[i].ptype)
    story = [f"{t.upper()} {line.replace('3bet', '3-bet').replace('4bet', '4-bet')} "
             f"~{range_percent(classes) * 100:.0f}%"]
    for street in range(1, hand.street + 1):
        board = hand.board[: 2 + street]
        for a in hand.street_actions(street):
            if a.seat != i or a.kind == "fold":
                continue
            kind = "raise" if a.kind == "raise" else a.kind
            _narrow(weights, board, kind, t)
            story.append(f"{a.kind}s {('flop', 'turn', 'river')[street - 1]}")
    total = sum(weights.values())
    story.append(f"→ ~{total / 1326 * 100:.0f}% of hands")
    return weights, ", ".join(story)


def continuing_range(weights: dict, board, ptype: str, kind: str = "call") -> dict:
    """The part of a range that would continue (e.g. call a bet) on this board — Clarke §5.1."""
    out = dict(weights)
    _narrow(out, board, kind, _ptype(ptype))
    return out


def weak_share(weights: dict, board) -> float:
    """Share of the range (by weight) that is air or a weak hand on this board — Clarke §7.1 Q2."""
    total = weak = 0.0
    board_set = set(board)
    for combo, w in weights.items():
        if not w or combo[0] in board_set or combo[1] in board_set:
            continue
        total += w
        if made_hand(combo, board)[0] <= WEAK:
            weak += w
    return weak / total if total else 0.5


def _narrow(weights: dict, board, kind: str, t: str):
    base = ACTION_WEIGHTS[kind]
    overrides = TYPE_OVERRIDES.get(t, {})
    weak_floor, strong_floor = DRAW_FLOOR[kind]
    board_set = set(board)
    for combo, w in weights.items():
        if w == 0 or combo[0] in board_set or combo[1] in board_set:
            weights[combo] = 0.0
            continue
        tier = made_hand(combo, board)[0]
        f = overrides.get((kind, tier), base[tier])
        draw = quick_draw(combo, board) if tier <= MEDIUM else 0
        if draw >= 2:
            f = max(f, strong_floor) if kind != "check" else min(f, strong_floor)
        elif draw == 1:
            f = max(f, weak_floor) if kind != "check" else f
        weights[combo] = w * f
