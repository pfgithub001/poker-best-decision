"""State of one hand: seats, blinds, pot, betting rounds and action order."""

from dataclasses import dataclass, field

from .ranges import TABLES

PREFLOP, FLOP, TURN, RIVER = range(4)
STREET_NAMES = ("preflop", "flop", "turn", "river")
PLAYER_TYPES = ("unknown", "tag", "lag", "nit", "fish", "station", "maniac", "whale")


@dataclass
class Seat:
    label: str
    chart: str
    stack: float  # chips behind (not yet put in the pot)
    is_hero: bool = False
    ptype: str = "unknown"
    folded: bool = False
    street_bet: float = 0.0
    total: float = 0.0

    @property
    def all_in(self) -> bool:
        return self.stack <= 1e-9 and not self.folded

    @property
    def name(self) -> str:
        return "You" if self.is_hero else self.label


@dataclass
class Action:
    street: int
    seat: int
    kind: str  # post, fold, check, call, bet, raise
    amount: float  # chips put in by this action
    to: float  # player's street total after the action
    all_in: bool = False


@dataclass
class Hand:
    n: int
    sb: float
    bb: float
    seats: list[Seat]
    hero: int
    hole: list[int]
    board: list[int] = field(default_factory=list)
    street: int = PREFLOP
    actions: list[Action] = field(default_factory=list)
    current_bet: float = 0.0
    last_raise: float = 0.0
    to_act: list[int] = field(default_factory=list)

    @classmethod
    def new(cls, n, sb, bb, hero_label, hole, stacks: dict, types: dict, default_stack: float):
        seats = [
            Seat(label, chart, stacks.get(label, default_stack), label == hero_label, types.get(label, "unknown"))
            for label, chart in TABLES[n]
        ]
        hero = next(i for i, s in enumerate(seats) if s.is_hero)
        hand = cls(n, sb, bb, seats, hero, list(hole))
        hand._post(hand.sb_seat, sb)
        hand._post(hand.bb_seat, bb)
        hand.current_bet = bb
        hand.last_raise = bb
        hand.to_act = list(range(n))  # BB acts last preflop and keeps the option
        return hand

    # --- positions -------------------------------------------------------------------------
    @property
    def sb_seat(self) -> int:
        return 0 if self.n == 2 else self.n - 2

    @property
    def bb_seat(self) -> int:
        return self.n - 1

    def postflop_order(self) -> list[int]:
        if self.n == 2:
            return [1, 0]
        return [self.n - 2, self.n - 1] + list(range(self.n - 2))

    def order(self) -> list[int]:
        return list(range(self.n)) if self.street == PREFLOP else self.postflop_order()

    # --- money -----------------------------------------------------------------------------
    @property
    def pot(self) -> float:
        return sum(s.total for s in self.seats)

    def to_call(self, i: int) -> float:
        s = self.seats[i]
        return max(0.0, min(self.current_bet - s.street_bet, s.stack))

    def _put(self, i: int, amount: float) -> float:
        s = self.seats[i]
        amount = min(amount, s.stack)
        s.stack -= amount
        s.street_bet += amount
        s.total += amount
        return amount

    def _post(self, i: int, amount: float):
        paid = self._put(i, amount)
        self.actions.append(Action(PREFLOP, i, "post", paid, self.seats[i].street_bet))

    # --- players ---------------------------------------------------------------------------
    def in_hand(self) -> list[int]:
        return [i for i, s in enumerate(self.seats) if not s.folded]

    def villains_in(self) -> list[int]:
        return [i for i in self.in_hand() if i != self.hero]

    def can_act(self) -> list[int]:
        return [i for i in self.in_hand() if not self.seats[i].all_in]

    def effective_stack(self, i: int) -> float:
        """Most chips `i` can still win or lose against the opponents still in."""
        others = [self.seats[j].stack + self.seats[j].street_bet for j in self.in_hand() if j != i]
        mine = self.seats[i].stack + self.seats[i].street_bet
        return min(mine, max(others)) if others else mine

    def in_position(self, i: int) -> bool:
        """True when `i` acts last after the flop among the players still in."""
        order = [j for j in self.postflop_order() if not self.seats[j].folded]
        return bool(order) and order[-1] == i

    def next_to_act(self):
        return self.to_act[0] if self.to_act else None

    def hand_over(self) -> bool:
        return len(self.in_hand()) <= 1

    def street_done(self) -> bool:
        return not self.to_act

    def betting_closed(self) -> bool:
        """No more betting possible this hand (at most one player still has chips)."""
        players = self.can_act()
        if len(players) >= 2:
            return False
        return not players or self.to_call(players[0]) == 0

    # --- actions ---------------------------------------------------------------------------
    def legal(self, i: int) -> list[str]:
        if self.to_call(i) > 0:
            moves = ["fold", "call"]
            if self.seats[i].stack > self.to_call(i):
                moves.append("raise")
        else:
            moves = ["check", "bet" if self.current_bet == 0 else "raise"]
        return moves

    def min_raise_to(self) -> float:
        return self.current_bet + self.last_raise if self.current_bet else self.bb

    def apply(self, i: int, kind: str, amount: float | None = None):
        """Apply an action for seat `i`. `amount` for bet/raise is the street total ('raise to')."""
        if self.next_to_act() != i:
            raise ValueError(f"It is not {self.seats[i].name}'s turn.")
        s = self.seats[i]
        need = self.to_call(i)
        max_to = s.stack + s.street_bet
        if kind == "allin":
            if max_to > self.current_bet:
                kind, amount = ("bet" if self.current_bet == 0 else "raise"), max_to
            else:
                kind = "call"
        if kind == "bet" and self.current_bet > 0:
            kind = "raise"
        if kind == "raise" and self.current_bet == 0:
            kind = "bet"

        if kind == "fold":
            s.folded = True
            self.actions.append(Action(self.street, i, "fold", 0, s.street_bet))
            self.to_act.pop(0)
        elif kind == "check":
            if need > 0:
                raise ValueError(f"Can't check: {fmt(need)} to call.")
            self.actions.append(Action(self.street, i, "check", 0, s.street_bet))
            self.to_act.pop(0)
        elif kind == "call":
            if need <= 0:
                raise ValueError("Nothing to call — use check.")
            paid = self._put(i, need)
            self.actions.append(Action(self.street, i, "call", paid, s.street_bet, s.all_in))
            self.to_act.pop(0)
        elif kind in ("bet", "raise"):
            if amount is None:
                raise ValueError(f"Say how much, e.g. '{kind[0]} {fmt(self.min_raise_to())}'.")
            amount = min(amount, max_to)
            if amount <= self.current_bet:
                raise ValueError(f"A {kind} must be more than {fmt(self.current_bet)}.")
            if amount < self.min_raise_to() and amount < max_to:
                raise ValueError(f"Minimum {kind} is to {fmt(self.min_raise_to())}.")
            increment = amount - self.current_bet
            self.last_raise = max(self.last_raise, increment)
            self.current_bet = amount
            paid = self._put(i, amount - s.street_bet)
            self.actions.append(Action(self.street, i, kind, paid, s.street_bet, s.all_in))
            order = self.order()
            pos = order.index(i)
            after = order[pos + 1:] + order[:pos]
            self.to_act = [j for j in after if not self.seats[j].folded and not self.seats[j].all_in]
        else:
            raise ValueError(f"Unknown action '{kind}'.")
        if self.hand_over():
            self.to_act = []
        if not self.to_act:
            self._return_uncalled()

    def _return_uncalled(self):
        """Give back the part of the biggest bet nobody could match."""
        bets = sorted((s.street_bet for s in self.seats if not s.folded), reverse=True)
        if len(bets) < 2 or bets[0] <= bets[1]:
            return
        top = next(s for s in self.seats if not s.folded and s.street_bet == bets[0])
        excess = bets[0] - bets[1]
        top.stack += excess
        top.street_bet -= excess
        top.total -= excess
        self.current_bet = bets[1]

    def next_street(self):
        self.street += 1
        for s in self.seats:
            s.street_bet = 0.0
        self.current_bet = 0.0
        self.last_raise = self.bb
        players = [j for j in self.postflop_order() if j in self.can_act()]
        self.to_act = players if len(players) >= 2 else []

    # --- history queries -------------------------------------------------------------------
    def street_actions(self, street: int, before: int | None = None) -> list[Action]:
        acts = self.actions if before is None else self.actions[:before]
        return [a for a in acts if a.street == street and a.kind != "post"]

    def aggressor(self, street: int):
        """Seat that made the last bet or raise on `street`, or None."""
        for a in reversed(self.street_actions(street)):
            if a.kind in ("bet", "raise"):
                return a.seat
        return None

    def preflop_raises(self) -> int:
        return sum(1 for a in self.street_actions(PREFLOP) if a.kind == "raise")


def fmt(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".") if x != int(x) else str(int(x))
