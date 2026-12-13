"""State behind the graphical table: six physical seats, the button, and one hand at a time.

Kept free of Tk so it can be tested. Physical seat 0 is you (bottom of the window); the seat
index grows clockwise, which is also the order of play.
"""

import copy
from dataclasses import dataclass

from . import coach
from .advice import Advice
from .cards import cards_str, parse_cards
from .cli import parse_action, parse_amount
from .game import Hand, PLAYER_TYPES, RIVER, STREET_NAMES, fmt
from .ranges import TABLES

NSEATS = 6
HERO = 0
IDLE, CARDS, ACTION, BOARD, WINNER = "idle", "cards", "action", "board", "winner"


@dataclass
class PhysSeat:
    stack: float
    enabled: bool = True
    ptype: str = "unknown"
    is_hero: bool = False


class TableState:
    def __init__(self, sb: float = 0.5, bb: float = 1.0, stack: float = 100.0):
        self.sb, self.bb = sb, bb
        self.default_stack = stack
        self.seats = [PhysSeat(stack, is_hero=i == HERO) for i in range(NSEATS)]
        self.btn = 3
        self.hand: Hand | None = None
        self.phys: list[int] = []  # hand seat index -> physical seat
        self.phase = IDLE
        self.advice: Advice | None = None
        self.log: list[str] = []
        self.history: list[dict] = []

    # --- undo ------------------------------------------------------------------------------
    def _snap(self) -> dict:
        return copy.deepcopy({k: v for k, v in vars(self).items() if k != "history"})

    def _step(self, fn):
        """Run one undoable step; on error nothing changes."""
        snap = self._snap()
        try:
            fn()
        except Exception:
            vars(self).update(snap)
            raise
        self.history.append(snap)

    def undo(self) -> bool:
        """Go back one step. Your own (automatic) moves are skipped so they are not replayed at once."""
        if not self.history:
            return False
        vars(self).update(self.history.pop())
        while self.history and self.hero_to_act():
            vars(self).update(self.history.pop())
        return True

    # --- views -----------------------------------------------------------------------------
    def active(self) -> list[int]:
        return [i for i, s in enumerate(self.seats) if s.enabled and s.stack > 0]

    def hand_index(self, phys: int):
        return self.phys.index(phys) if self.hand and phys in self.phys else None

    def label(self, phys: int) -> str:
        k = self.hand_index(phys)
        return self.hand.seats[k].label if k is not None else ""

    def name(self, phys: int) -> str:
        return "You" if phys == HERO else (self.label(phys) or f"Seat {phys}")

    def to_act(self):
        """Physical seat to act, or None."""
        if self.phase != ACTION:
            return None
        k = self.hand.next_to_act()
        return None if k is None else self.phys[k]

    def hero_to_act(self) -> bool:
        return self.to_act() == HERO

    def in_hand(self) -> list[int]:
        return [self.phys[k] for k in self.hand.in_hand()] if self.hand else []

    def prompt(self) -> str:
        h = self.hand
        if self.phase == IDLE:
            return "Space = deal a hand"
        if self.phase == CARDS:
            return f"Your cards as {self.label(HERO)} (e.g. as3c) + Enter"
        if self.phase == BOARD:
            name = STREET_NAMES[h.street + 1]
            n = "3 cards" if h.street == 0 else "1 card"
            skip = " — Enter alone = no more betting, go to the winner" if h.betting_closed() else ""
            return f"{name.capitalize()}: {n} (e.g. {'kd7h2c' if h.street == 0 else '9s'}) + Enter{skip}"
        if self.phase == WINNER:
            return f"Click the winner of {fmt(h.pot)} (Shift-click several to split, then Enter)"
        i = self.to_act()
        if i == HERO:
            return "Your turn — the coach plays it…"
        k = h.next_to_act()
        tc = h.to_call(k)
        opts = f"to call {fmt(tc)}: f / c / r <to> / a" if tc else "x / b <amount> / a" if h.current_bet == 0 \
            else "x / r <to> / a"
        return f"{self.label(i)} (stack {fmt(h.seats[k].stack)}) — {opts}"

    # --- between hands ---------------------------------------------------------------------
    def _idle_edit(self):
        if self.phase != IDLE:
            raise ValueError("Finish the hand first.")
        self.history = []

    def toggle(self, i: int):
        self._idle_edit()
        if i == HERO:
            raise ValueError("You are always at the table.")
        self.seats[i].enabled = not self.seats[i].enabled

    def set_stack(self, i: int, raw: str):
        self._idle_edit()
        self.seats[i].stack = parse_amount(raw, self.bb)

    def set_type(self, i: int, ptype: str):
        self._idle_edit()
        if ptype not in PLAYER_TYPES:
            raise ValueError(f"Types: {', '.join(PLAYER_TYPES)}.")
        self.seats[i].ptype = ptype

    def move_btn(self, i: int):
        self._idle_edit()
        self.btn = i

    def set_blinds(self, raw: str):
        self._idle_edit()
        parts = raw.replace(" ", "").split("/")
        if len(parts) != 2:
            raise ValueError("Write the blinds as small/big, e.g. 0.5/1.")
        sb, bb = float(parts[0]), float(parts[1])
        if not 0 < sb <= bb:
            raise ValueError("Small blind must be positive and not bigger than the big blind.")
        self.sb, self.bb = sb, bb

    def _next_active(self, start: int) -> int:
        active = self.active()
        return next((start + k) % NSEATS for k in range(NSEATS) if (start + k) % NSEATS in active)

    def seating(self):
        """(button seat, physical seat of each hand index) if a hand were dealt now."""
        active = self.active()
        btn = self._next_active(self.btn)
        order = [(btn + k) % NSEATS for k in range(NSEATS) if (btn + k) % NSEATS in active]
        n = len(order)
        phys = [0] * n
        for k, p in enumerate(order):  # k seats after the button
            phys[k if n == 2 else (n - 3 + k) % n] = p
        return btn, phys

    def preview_labels(self) -> dict:
        """Position each active seat would get in the next hand."""
        if len(self.active()) < 2:
            return {}
        _, phys = self.seating()
        return {p: TABLES[len(phys)][k][0] for k, p in enumerate(phys)}

    # --- one hand --------------------------------------------------------------------------
    def deal(self):
        if self.phase != IDLE:
            raise ValueError("A hand is already running.")
        active = self.active()
        if HERO not in active:
            raise ValueError("Your stack is 0 — right-click your seat to set it.")
        if len(active) < 2:
            raise ValueError("Enable at least one opponent.")
        self.history = []

        def run():
            self.btn, self.phys = self.seating()
            n = len(self.phys)
            labels = [l for l, _ in TABLES[n]]
            stacks = {labels[k]: self.seats[p].stack for k, p in enumerate(self.phys)}
            types = {labels[k]: self.seats[p].ptype for k, p in enumerate(self.phys)}
            self.hand = Hand.new(n, self.sb, self.bb, labels[self.phys.index(HERO)], [], stacks, types,
                                 self.default_stack)
            self.phase = CARDS
            self.advice = None
            self.log = [f"New hand, {n} players, blinds {fmt(self.sb)}/{fmt(self.bb)}."]
        self._step(run)

    def set_hole(self, raw: str):
        if self.phase != CARDS:
            raise ValueError("Not asking for your cards now.")
        hole = parse_cards(raw, 2)

        def run():
            self.hand.hole = hole
            self.log.append(f"You are {self.label(HERO)} with {cards_str(hole)}.")
            self._advance()
        self._step(run)

    def villain_action(self, raw: str):
        i = self.to_act()
        if i is None or i == HERO:
            raise ValueError("Not waiting for an opponent's action.")
        kind, amount = parse_action(raw, self.hand)
        self._step(lambda: self._apply(i, kind, amount))

    def hero_auto(self) -> Advice:
        """Play the coach's move for you."""
        if not self.hero_to_act():
            raise ValueError("It is not your turn.")
        h = self.hand
        adv = coach.advise(h)
        kind, amount = self.legal_move(h, adv)

        def run():
            self.advice = adv
            self._apply(HERO, kind, amount)
        self._step(run)
        return adv

    @staticmethod
    def legal_move(h: Hand, adv: Advice):
        """Turn the advice into a move the hand engine accepts."""
        kind, amount = adv.action, adv.amount
        tc = h.to_call(h.hero)
        legal = h.legal(h.hero)
        if kind == "call" and tc == 0:
            kind = "check"
        elif kind == "check" and tc > 0:
            kind = "fold"
        elif kind == "fold" and tc == 0:
            kind = "check"
        elif kind in ("bet", "raise"):
            if "bet" not in legal and "raise" not in legal:
                kind = "call"
                amount = None
            else:
                kind = "bet" if h.current_bet == 0 else "raise"
                amount = max(amount or 0.0, h.min_raise_to())
        if kind in ("fold", "check", "call"):
            amount = None
        return kind, amount

    def _apply(self, i: int, kind: str, amount):
        h = self.hand
        h.apply(self.hand_index(i), kind, amount)
        a = h.actions[-1]
        tail = " (all-in)" if a.all_in else ""
        who, s = ("You", "") if i == HERO else (self.label(i), "s")
        if a.kind in ("bet", "raise"):
            text = f"{a.kind}{s} to {fmt(a.to)}"
        elif a.kind == "call":
            text = f"call{s} {fmt(a.amount)}"
        else:
            text = a.kind + s
        self.log.append(f"{who} {text}{tail}")
        self._advance()

    def deal_street(self, raw: str):
        if self.phase != BOARD:
            raise ValueError("Not asking for board cards now.")
        h = self.hand
        if not raw.strip() and h.betting_closed():
            def skip():
                self.phase = WINNER
            self._step(skip)
            return
        cards = parse_cards(raw, 3 if h.street == 0 else 1, h.hole + h.board)

        def run():
            h.board.extend(cards)
            h.next_street()
            self.log.append(f"{STREET_NAMES[h.street].capitalize()}: {cards_str(h.board)} · pot {fmt(h.pot)}")
            self._advance()
        self._step(run)

    def _advance(self):
        """Work out what the hand needs next; a lone survivor takes the pot at once."""
        h = self.hand
        while True:
            if h.hand_over():
                self._award([h.in_hand()[0]])
                return
            if not h.street_done():
                self.phase = ACTION
                return
            if h.street == RIVER:
                self.phase = WINNER
                return
            if h.seats[h.hero].folded:
                # You are out: the board no longer matters, only the bets.
                if h.betting_closed():
                    self.phase = WINNER
                    return
                h.next_street()
                self.log.append(f"{STREET_NAMES[h.street].capitalize()} · pot {fmt(h.pot)}")
                continue
            self.phase = BOARD
            return

    def award(self, winners: list[int]):
        """Give the pot to these physical seats (several = split)."""
        if self.phase != WINNER:
            raise ValueError("The hand is not over yet.")
        ks = []
        for p in winners:
            k = self.hand_index(p)
            if k is None or self.hand.seats[k].folded:
                raise ValueError(f"{self.name(p)} is not in the hand.")
            ks.append(k)
        if not ks:
            raise ValueError("Click the winner first.")
        self._step(lambda: self._award(sorted(set(ks))))

    def _award(self, ks: list[int]):
        h = self.hand
        share = h.pot / len(ks)
        for k, p in enumerate(self.phys):
            self.seats[p].stack = h.seats[k].stack + (share if k in ks else 0.0)
        names = " & ".join("You" if self.phys[k] == HERO else h.seats[k].label for k in ks)
        self.log.append(f"{names} win{'s' if names != 'You' else ''} {fmt(h.pot)}.")
        self.phase = IDLE
        active = self.active()
        if active:
            self.btn = self._next_active((self.btn + 1) % NSEATS)
