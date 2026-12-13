"""Board texture and classification of a hand on a board (made hand tier, draws, outs)."""

from dataclasses import dataclass, field

from .cards import DECK, rank, suit, card_str
from .evaluator import (
    evaluate, straight_high, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, CATEGORY_NAMES,
)

AIR, WEAK, MEDIUM, STRONG, MONSTER = range(5)
GRADES = ("bone_dry", "dry", "semi_wet", "wet", "soaking")
TIER_NAMES = ("air", "weak", "medium", "strong", "monster")


@dataclass
class Texture:
    paired: bool
    flush_possible: bool  # 3+ of a suit on board
    flush_draw_possible: bool  # exactly 2 of a suit (flop/turn)
    four_flush: bool
    straight_possible: bool  # 3+ board ranks inside a 5-rank window
    four_straight: bool
    high: int
    wet: bool
    grade: str = "dry"  # Clarke §4.1: bone_dry, dry, semi_wet, wet, soaking

    @property
    def grade_rank(self) -> int:
        return GRADES.index(self.grade)

    def describe(self) -> str:
        parts = []
        if self.paired:
            parts.append("paired")
        if self.four_flush:
            parts.append("4 to a flush")
        elif self.flush_possible:
            parts.append("flush possible")
        elif self.flush_draw_possible:
            parts.append("flush draw possible")
        if self.four_straight:
            parts.append("4 to a straight")
        elif self.straight_possible:
            parts.append("straight possible / connected")
        return self.grade.replace("_", "-") + (f" ({', '.join(parts)})" if parts else "")


def _windows_count(mask: int) -> int:
    """Max number of ranks present in any 5-rank straight window."""
    if mask & (1 << 14):
        mask |= 1 << 1
    best = 0
    for high in range(5, 15):
        best = max(best, bin(mask & (0b11111 << (high - 4))).count("1"))
    return best


def texture(board) -> Texture:
    suits = [0] * 4
    mask = 0
    ranks = []
    for c in board:
        suits[suit(c)] += 1
        mask |= 1 << rank(c)
        ranks.append(rank(c))
    max_suit = max(suits) if board else 0
    window = _windows_count(mask)
    paired = len(set(ranks)) < len(ranks)
    flush_possible = max_suit >= 3
    flush_draw_possible = max_suit == 2 and len(board) < 5
    straight_possible = window >= 3
    grade = _grade(ranks, max_suit, window, paired)
    return Texture(
        paired=paired,
        flush_possible=flush_possible,
        flush_draw_possible=flush_draw_possible,
        four_flush=max_suit >= 4,
        straight_possible=straight_possible,
        four_straight=window >= 4,
        high=max(ranks) if ranks else 0,
        wet=flush_possible or flush_draw_possible or straight_possible,
        grade=grade,
    )


def _grade(ranks, max_suit, window, paired) -> str:
    """Clarke §4.1 texture classes, e.g. K72r bone dry, Q94r dry, AQ3 two-tone semi-wet, 9h8h6 wet,
    QJT two-tone or J97 monotone soaking."""
    if not ranks:
        return "dry"
    if max_suit >= 4 or window >= 4:
        return "soaking"
    distinct = sorted(set(ranks), reverse=True)
    tight = any(distinct[k] - distinct[k + 2] <= 2 for k in range(len(distinct) - 2))  # e.g. QJT, 987
    near = any(a - b <= 3 for a, b in zip(distinct, distinct[1:]))
    two_tone = max_suit == 2 and len(ranks) < 5
    if max_suit >= 3:
        return "soaking" if window >= 3 else "wet"
    if window >= 3:
        if two_tone:
            return "soaking" if tight else "wet"
        return "semi_wet" if not paired else "dry"
    if two_tone:
        return "semi_wet"
    if paired or not near:
        return "bone_dry"
    return "dry"


def made_hand(hole, board) -> tuple[int, str, tuple]:
    """Return (tier, label, evaluator value) for a 2-card hand on a 3-5 card board."""
    value = evaluate(list(hole) + list(board))
    board_value = evaluate(board)
    cat = value[0]
    h1, h2 = sorted((rank(hole[0]), rank(hole[1])), reverse=True)
    pocket = h1 == h2
    board_ranks = sorted({rank(c) for c in board}, reverse=True)
    tex = texture(board)

    if len(board) == 5 and value == board_value:
        return WEAK, f"board plays ({CATEGORY_NAMES[cat]})", value

    if cat >= STRAIGHT:
        if cat == FLUSH:
            fs = max(range(4), key=lambda s: sum(1 for c in board if suit(c) == s))
            hole_flush = sorted((rank(c) for c in hole if suit(c) == fs), reverse=True)
            missing = [r for r in range(14, 1, -1) if r not in {rank(c) for c in board if suit(c) == fs}]
            if hole_flush and hole_flush[0] == missing[0]:
                return MONSTER, "nut flush", value
            if tex.paired:
                return STRONG, "flush (board paired: full house possible)", value
            if hole_flush and hole_flush[0] >= 11:
                return MONSTER, "high flush", value
            return STRONG, "small flush", value
        if cat == STRAIGHT:
            if tex.flush_possible or tex.paired:
                return STRONG, "straight (flush/full house possible)", value
            return MONSTER, "straight", value
        if cat == FULL_HOUSE and board_value[0] == TRIPS and not pocket and value[1] == board_value[1]:
            return STRONG, "full house (trips on board)", value
        return MONSTER, CATEGORY_NAMES[cat], value

    if cat == TRIPS:
        if pocket:
            tier = MONSTER if not (tex.four_flush or tex.four_straight) else STRONG
            return tier, "set", value
        if board_value[0] == TRIPS:
            return (WEAK if h1 < 13 else MEDIUM), "trips on board", value
        kicker = h1 if h2 == value[1] else h2
        if kicker >= 12:
            return STRONG, "trips, good kicker", value
        return MEDIUM, "trips, weak kicker", value

    in_board = [r for r in (h1, h2) if r in board_ranks]
    if not pocket and len(set(in_board)) == 2:
        top_two = h1 == board_ranks[0] and h2 == board_ranks[1]
        tier = MONSTER if top_two and not (tex.flush_possible or tex.four_straight) else STRONG
        if tex.four_flush or tex.four_straight:
            tier = MEDIUM
        return tier, ("top two pair" if top_two else "two pair"), value

    if pocket:
        above = sum(1 for r in board_ranks if r > h1)
        if above == 0:
            tier = STRONG if h1 >= 10 or len(board) == 3 else MEDIUM
            if tex.four_flush or tex.four_straight:
                tier = MEDIUM
            return tier, "overpair", value
        if above == 1:
            return MEDIUM, "pocket pair below top card", value
        return WEAK, "underpair", value

    if in_board:
        r = in_board[0]
        kicker = h2 if r == h1 else h1
        idx = board_ranks.index(r)
        if idx == 0:
            best_kicker = 13 if r == 14 else 14
            if kicker >= best_kicker:
                tier, label = STRONG, "top pair, top kicker (TPTK)"
            elif kicker >= 10:
                tier, label = STRONG, "top pair, good kicker"
            else:
                tier, label = MEDIUM, "top pair, weak kicker"
            if tex.four_flush or tex.four_straight:
                tier = min(tier, MEDIUM)
            return tier, label, value
        if idx == 1:
            return MEDIUM, "middle pair", value
        return WEAK, "bottom pair", value

    if h1 == 14:
        return WEAK, "ace high", value
    return AIR, "no pair", value


def straight_completing_ranks(hole, board) -> int:
    """How many ranks would give a straight that uses a hole card (2 = open-ended, 1 = gutshot)."""
    mask = 0
    for c in list(hole) + list(board):
        mask |= 1 << rank(c)
    if straight_high(mask):
        return 0
    hole_mask = 0
    for c in hole:
        hole_mask |= 1 << rank(c)
        if rank(c) == 14:
            hole_mask |= 1 << 1
    completing = 0
    for r in range(2, 15):
        if mask >> r & 1:
            continue
        high = straight_high(mask | 1 << r)
        if high and (0b11111 << (high - 4)) & hole_mask:
            completing += 1
    return completing


def quick_draw(hole, board) -> int:
    """Draw strength: 0 none, 1 gutshot/overcards, 2 flush draw or open-ended, 3 combo draw."""
    if len(board) >= 5:
        return 0
    cards = list(hole) + list(board)
    suits = [0] * 4
    for c in cards:
        suits[suit(c)] += 1
    fd = any(suits[suit(c)] == 4 for c in hole)
    completing = straight_completing_ranks(hole, board)
    oesd = completing >= 2
    if fd and oesd:
        return 3
    if fd or oesd:
        return 2
    if completing == 1:
        return 1
    if len(board) == 3 and min(rank(c) for c in hole) > max(rank(c) for c in board):
        return 1
    return 0


@dataclass
class HandRead:
    tier: int
    label: str
    value: tuple
    outs: list = field(default_factory=list)  # cards improving to straight or better
    dirty_outs: list = field(default_factory=list)  # those that may still lose (non-nut)
    draw_label: str = ""

    @property
    def clean_outs(self) -> int:
        return len(self.outs) - len(self.dirty_outs)

    @property
    def effective_outs(self) -> float:
        """Risky outs count half: they may give someone else a better hand (Vosti ch.14)."""
        return self.clean_outs + len(self.dirty_outs) / 2

    @property
    def one_pair(self) -> bool:
        return self.value[0] in (PAIR, TWO_PAIR) and "two pair" not in self.label and "board plays" not in self.label

    def describe(self) -> str:
        s = self.label
        if self.draw_label:
            s += f" + {self.draw_label}"
        return s


def analyze(hole, board) -> HandRead:
    tier, label, value = made_hand(hole, board)
    read = HandRead(tier, label, value)
    if len(board) >= 5 or value[0] >= STRAIGHT:
        return read
    seen = set(hole) | set(board)
    flush_outs = 0
    for c in DECK:
        if c in seen:
            continue
        new = evaluate(list(hole) + list(board) + [c])
        if new[0] < STRAIGHT or new <= evaluate(list(board) + [c]):
            continue
        read.outs.append(c)
        if new[0] == FLUSH:
            flush_outs += 1
        new_tex = texture(list(board) + [c])
        if new[0] == STRAIGHT and (new_tex.flush_possible or new_tex.paired):
            read.dirty_outs.append(c)
        elif new[0] == FLUSH and new_tex.paired:
            read.dirty_outs.append(c)
        elif new[0] == FLUSH and new_tex.four_flush and made_hand(hole, list(board) + [c])[0] < MONSTER:
            read.dirty_outs.append(c)
    parts = []
    if flush_outs:
        parts.append("flush draw")
    completing = straight_completing_ranks(hole, board)
    if completing >= 2:
        parts.append("open-ended straight draw")
    elif completing == 1:
        parts.append("gutshot")
    read.draw_label = " + ".join(parts)
    if read.draw_label:
        read.draw_label += f" ({len(read.outs)} outs)"
    return read


# Clarke Fig 20: equity of a draw with two cards to come, by number of outs.
OUTS_EQUITY_2 = (0, 4, 8, 12, 16, 20, 24, 28, 31, 35, 38, 42, 45, 48, 51, 54, 57, 60)


def outs_equity(outs: float, cards_to_come: int) -> float:
    """Chance to hit by the river (two cards, Fig 20) or on the next card (outs / unseen)."""
    if cards_to_come >= 2:
        k = min(int(round(outs)), len(OUTS_EQUITY_2) - 1)
        return OUTS_EQUITY_2[k] / 100
    return outs / 46


def backdoors(hole, board) -> tuple[bool, bool]:
    """(backdoor flush draw, backdoor straight draw) on the flop, using at least one hole card."""
    if len(board) != 3:
        return False, False
    cards = list(hole) + list(board)
    bdfd = any(sum(1 for c in cards if suit(c) == s) == 3 and any(suit(h) == s for h in hole) for s in range(4))
    mask = 0
    for c in cards:
        mask |= 1 << rank(c)
        if rank(c) == 14:
            mask |= 1 << 1
    hole_mask = 0
    for h in hole:
        hole_mask |= 1 << rank(h)
    bdsd = any(bin(mask & (0b11111 << lo)).count("1") >= 3 and mask & hole_mask & (0b11111 << lo)
               for lo in range(1, 11))
    return bdfd, bdsd


def sdv_class(read: "HandRead", tex: Texture) -> str:
    """Clarke Fig 21 showdown value: 'none', 'vulnerable', 'stable' or 'value'."""
    if read.tier >= STRONG:
        return "value"
    if read.tier == MEDIUM:
        return "stable" if tex.grade_rank <= GRADES.index("semi_wet") else "vulnerable"
    if read.tier == WEAK:
        return "vulnerable"
    return "none"


def outs_str(cards) -> str:
    return " ".join(card_str(c) for c in cards)
