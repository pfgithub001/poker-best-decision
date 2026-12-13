"""Typical HUD stats for each player type (Clarke, The Grinder's Manual: stat boxes in ch.2-12).

The coach does not ask for stats: each type stands for the stat values below. Fish subtypes follow
Clarke §3.3 — A fit-or-fold ('fish'), B station, C aggro ('maniac'), D whale.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    vpip: float
    pfr: float
    three_bet: float  # % 3-bet preflop
    fold_to_3bet: float  # % fold to 3-bet after opening
    fold_to_cbet: float  # % fold to flop c-bet
    wtsd: float  # % went to showdown
    aggressive: bool  # bets/raises wide postflop
    reg: bool  # a thinking regular (balanced-ish) rather than a recreational player


PROFILES = {
    "tag": Profile(23, 19, 7, 55, 45, 25, False, True),
    "lag": Profile(28, 23, 11, 45, 38, 27, True, True),
    "nit": Profile(16, 11, 3, 65, 55, 22, False, True),
    "fish": Profile(40, 8, 3, 35, 60, 30, False, False),
    "station": Profile(65, 5, 2, 25, 35, 38, False, False),
    "maniac": Profile(45, 35, 15, 25, 30, 32, True, False),
    "whale": Profile(85, 10, 4, 20, 40, 40, False, False),
}
# Unknown opponents are treated as regulars (Clarke §10.3).
PROFILES["unknown"] = PROFILES["tag"]

FISH_TYPES = {"fish", "station", "maniac", "whale"}


def ptype(t: str) -> str:
    """Type used for range estimates: unknown counts as tag."""
    return "tag" if t == "unknown" else t


def profile(t: str) -> Profile:
    return PROFILES.get(t, PROFILES["tag"])


def is_fish(t: str) -> bool:
    return t in FISH_TYPES


def is_reg(t: str) -> bool:
    return not is_fish(t)


def passive_fish(t: str) -> bool:
    return t in ("fish", "station", "whale")
