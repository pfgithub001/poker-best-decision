"""The table across hands: who sits where, their stacks and types, and the button moving."""

from dataclasses import dataclass

from .game import Hand, fmt
from .ranges import TABLES


@dataclass
class Player:
    stack: float
    ptype: str = "unknown"
    is_hero: bool = False


class Table:
    """Players in preflop order for the next hand: players[i] sits at TABLES[n][i]."""

    def __init__(self, players: list[Player], default_stack: float):
        self.players = players
        self.default_stack = default_stack

    @classmethod
    def new(cls, n, hero_label, stacks: dict, types: dict, default_stack: float):
        players = [
            Player(stacks.get(label, default_stack), types.get(label, "unknown"), label == hero_label)
            for label, _ in TABLES[n]
        ]
        return cls(players, default_stack)

    # --- views -----------------------------------------------------------------------------
    @property
    def n(self) -> int:
        return len(self.players)

    @property
    def labels(self) -> list[str]:
        return [label for label, _ in TABLES[self.n]]

    @property
    def hero_label(self) -> str:
        return self.labels[self._hero_idx()]

    def _hero_idx(self) -> int:
        return next(i for i, p in enumerate(self.players) if p.is_hero)

    def _idx(self, label: str, labels=None) -> int:
        labels = labels or self.labels
        for i, l in enumerate(labels):
            if l.lower() == label.lower():
                return i
        raise ValueError(f"No seat {label} at {len(labels)} players. Seats: {', '.join(labels)}.")

    def player(self, label: str) -> Player:
        return self.players[self._idx(label)]

    def stacks(self) -> dict:
        return {l: p.stack for l, p in zip(self.labels, self.players)}

    def types(self) -> dict:
        return {l: p.ptype for l, p in zip(self.labels, self.players)}

    def describe(self) -> str:
        parts = []
        for l, p in zip(self.labels, self.players):
            tag = " (You)" if p.is_hero else ("" if p.ptype == "unknown" else f" ({p.ptype})")
            parts.append(f"{l}{tag} {fmt(p.stack)}")
        return " · ".join(parts)

    # --- changes ---------------------------------------------------------------------------
    def rotate(self):
        """The button moves one seat: each player's preflop index drops by one (UTG becomes BB)."""
        self.players = self.players[1:] + self.players[:1]

    def seat_hero(self, label: str):
        """Rotate everyone so the hero sits at `label`, keeping the seating order."""
        shift = (self._hero_idx() - self._idx(label)) % self.n
        self.players = self.players[shift:] + self.players[:shift]

    def add(self, label: str, stack: float, ptype: str = "unknown"):
        if self.n >= 9:
            raise ValueError("The table is full (9 players).")
        idx = self._idx(label, [l for l, _ in TABLES[self.n + 1]])
        self.players.insert(idx, Player(stack, ptype))

    def remove(self, labels: list[str]):
        gone = [self.player(l) for l in labels]
        if any(p.is_hero for p in gone):
            raise ValueError("You can't leave the table — quit instead.")
        if self.n - len(set(map(id, gone))) < 2:
            raise ValueError("At least 2 players must stay.")
        self.players = [p for p in self.players if all(p is not g for g in gone)]

    def settle(self, hand: Hand, winners: list[int]) -> list[str]:
        """Carry stacks and types out of a finished hand; the winners split the pot.

        Busted players are assumed to rebuy for the default stack. Returns their labels.
        """
        share = hand.pot / len(winners) if winners else 0.0
        busted = []
        for i, (p, s) in enumerate(zip(self.players, hand.seats)):
            p.stack = s.stack + (share if i in winners else 0.0)
            p.ptype = s.ptype
            if p.stack <= 1e-9:
                p.stack = self.default_stack
                busted.append(s.label)
        return busted
