"""Peter Clarke, The Grinder's Manual — 6-max preflop charts (100bb), transcribed from the book's figures.

Hand lists that are cumulative in the book (e.g. 'BU adds ...') are already merged here.
"""

from .ranges import expand as X, range_percent

# Seat.chart key -> Clarke position. 'EP' is our extra early seat at 7-9 handed tables.
POSITION = {"EP": "EP", "UTG": "UTG", "UTG+1": "HJ", "CO": "CO", "BTN": "BU", "SB": "SB", "BB": "BB"}


def pos(chart_key: str) -> str:
    return POSITION.get(chart_key, chart_key)


def group(p: str) -> str:
    """'early' (EP/UTG/HJ), 'late' (CO/BU), 'sb' or 'bb'."""
    return {"EP": "early", "UTG": "early", "HJ": "early", "CO": "late", "BU": "late"}.get(p, p.lower())


# ------------------------------------------------------------------------- opening (raise first in), §2.3-2.7
_UTG = X("77+ ATs+ KTs+ QTs+ JTs T9s AJo+ KQo")  # Fig 5, ~11%
_HJ = X("66+ A2s+ KTs+ QTs+ JTs T9s 98s ATo+ KJo+")  # Fig 7, 15.5%
_CO = X("22+ A2s+ K8s+ Q9s+ J9s+ T8s+ 97s+ 87s 76s 65s A9o+ KTo+ QTo+ JTo T9o")  # Fig 10
OPEN = {
    "EP": _UTG - X("KTs QTs AJo"),  # not in the book: 7-9 handed early seats
    "UTG": _UTG,
    "HJ": _HJ,
    "CO": _CO,
    "BU": X("22+ A2s+ K2s+ Q2s+ J6s+ T6s+ 96s+ 86s+ 75s+ 64s+ 53s+ 43s 32s "
            "A2o+ K8o+ Q8o+ J8o+ T8o+ 98o 87o"),  # Fig 15
    "SB": X("22+ A2s+ K2s+ Q7s+ J7s+ T7s+ 97s+ 86s+ 75s+ 65s 54s 43s "
            "A2o+ K9o+ Q9o+ J9o+ T8o+ 98o 87o"),  # Fig 16
}
# Wider 'fish hunting' opens when a fish is in the blinds (Fig 6, 8, 11).
OPEN_HUNT = {
    "EP": OPEN["EP"],
    "UTG": _UTG | X("ATo KJo 22-66 98s 87s A2s-A9s"),
    "HJ": _HJ | X("22-55 K9s Q9s J9s T8s 87s 76s KTo QJo"),
    "CO": _CO | X("K2s-K7s Q8s J8s 86s 75s K9o Q9o J9o A2o-A8o"),
}
# CO when the button is a nit (Fig 12).
OPEN_CO_VS_NIT_BU = _CO | X("K2s-K7s Q6s-Q8s J7s J8s T7s 86s 75s 64s 54s 43s "
                            "K9o Q9o J9o A2o-A8o K8o Q8o J8o T8o 98o K7o Q7o")
# Tighter opens with light 3-bettors behind (Fig 9, 13).
OPEN_DEFENSIVE = {
    "HJ": X("77+ A9s+ A2s-A5s KTs+ QTs+ JTs T9s AJo+ KQo"),
    "CO": X("66+ A2s+ K9s+ Q9s+ J9s+ T9s 98s 87s ATo+ KJo+ QJo"),
}

# ------------------------------------------------------------------------- calling an open, ch.6
# Hands to play (3-bet value hands included) when cold calling in position (Fig 28-30).
COLD_CALL_IP = {
    ("UTG", "HJ"): X("66+ AJs+ KQs AQo+"),
    ("UTG", "CO"): X("55+ AJs+ KQs QJs AQo+"),
    ("UTG", "BU"): X("22+ ATs+ KJs+ QJs JTs T9s AQo+"),
    ("HJ", "CO"): X("66+ ATs+ KJs+ QJs JTs T9s AJo+ KQo"),
    ("HJ", "BU"): X("22+ ATs+ KJs+ QJs QTs JTs T9s 98s AJo+ KQo"),
    ("CO", "BU"): X("66+ A8s+ KTs+ QTs+ JTs T9s 98s 87s ATo+ KJo+"),
}
COLD_CALL_IP[("EP", "HJ")] = COLD_CALL_IP[("UTG", "HJ")]
COLD_CALL_IP[("EP", "CO")] = COLD_CALL_IP[("UTG", "CO")]
COLD_CALL_IP[("EP", "BU")] = COLD_CALL_IP[("UTG", "BU")]
COLD_CALL_IP[("EP", "UTG")] = COLD_CALL_IP[("UTG", "HJ")]
COLD_CALL_IP[("UTG", "UTG")] = COLD_CALL_IP[("UTG", "HJ")]

# Big blind defence vs 3x opens (Fig 31) and vs the button by open size (Fig 32).
_BB_VS_UTG = X("66+ AJs+ KQs AQo+")
_BB_VS_HJ = _BB_VS_UTG | X("ATs KJs QJs JTs T9s AJo KQo")
_BB_VS_BU_3X = X("66+ A8s+ K9s+ Q9s+ JTs J9s T9s 98s 87s ATo+ KJo+ QJo")
_BB_VS_BU_25X = _BB_VS_BU_3X | X("A2s-A7s K8s Q8s J8s T8s 97s 86s 76s 65s 22-55 KTo QTo JTo "
                                 "A9o K9o Q9o J9o T9o A8o")
_BB_VS_BU_2X = _BB_VS_BU_25X | X("K2s-K7s Q7s J7s T7s 96s 75s 54s K8o Q8o J8o T8o 98o A7o K7o Q7o J7o "
                                 "87o 76o A2o-A6o")
BB_DEFEND = {
    "EP": _BB_VS_UTG, "UTG": _BB_VS_UTG, "HJ": _BB_VS_HJ,
    "CO": _BB_VS_HJ | X("A9s KTs QTs 98s ATo KJo"),
}
BB_VS_BU = {3.0: _BB_VS_BU_3X, 2.5: _BB_VS_BU_25X, 2.0: _BB_VS_BU_2X}

# Blind vs blind: BB vs an SB open by size, assuming the SB opens ~40% (Fig 36).
_BVB_3X = X("66+ A2s+ K6s+ Q7s+ J7s+ T7s+ 97s+ 86s+ 76s A8o+ K9o+ Q9o+ J9o+ T9o")
_BVB_25X = _BVB_3X | X("22-55 K2s-K5s Q6s 96s 75s 65s 54s A2o-A7o K7o K8o Q8o J8o T8o 98o 87o 76o")
_BVB_2X = _BVB_25X | X("Q2s-Q5s J2s-J6s T6s 85s 64s 53s 43s 32s K2o-K6o Q7o J7o T7o 97o 86o 65o")
BB_VS_SB = {3.0: _BVB_3X, 2.5: _BVB_25X, 2.0: _BVB_2X}

# Small blind flats (Fig 33-35). Without these conditions the SB plays 3-bet or fold.
SB_FLAT_VS_EARLY = {"EP": X("88+ AQs+ AKo"), "UTG": X("88+ AQs+ AKo"), "HJ": X("88+ AJs+ KQs AQo+")}
SB_FLAT_FISH_BB = {"CO": X("66+ A9s+ KTs+ QTs+ JTs T9s AJo+ KQo")}
SB_FLAT_FISH_BB["BU"] = SB_FLAT_FISH_BB["CO"] | X("A2s-A8s K9s Q9s J9s T8s 98s 97s 87s 76s 22-55 "
                                                  "ATo KJo QJo KTo")
SB_FLAT_PASSIVE_BB = {"CO": X("88+ ATs+ KJs+ QJs ATo+ KJo+")}
SB_FLAT_PASSIVE_BB["BU"] = SB_FLAT_PASSIVE_BB["CO"] | X("A9s A8s KTs QTs JTs T9s 98s 77")

# ------------------------------------------------------------------------- 3-betting, ch.10
# Polar value: hands ahead of the opener's continuing range (Fig 53, 54; Ch.6 vs UTG).
VALUE_3BET = {
    "early": X("KK+ AKs"),  # vs UTG: QQ/AKo prefer to call (Ch.6, 'good shape')
    "HJ": X("QQ+ AKs AKo"),  # Fig 53
    "CO": X("JJ+ AQs+ AKo"),  # between Fig 53 and Fig 54
    "late": X("TT+ AJs+ KQs AKo AQo"),  # Fig 54: BB vs BU
}
# Polar bluffs in order of preference: blockers, then playability (Fig 53, 54, 78; §10.1).
BLUFF_3BET = {
    "early": ["A5s", "A4s", "A3s", "A2s", "KQo", "AJo"],
    "HJ": ["AJo", "KQo", "A9s", "A5s", "QTs", "98s", "87s", "A4s"],
    "CO": ["AJo", "KQo", "A5s", "A4s", "A3s", "A2s", "KJo", "K9s", "QTs", "Q9s", "J9s", "T8s", "87s", "76s",
           "65s", "ATo"],
    "late": ["A5s", "A4s", "A3s", "A2s", "K8s", "K7s", "Q8s", "Q5s", "Q4s", "Q3s", "Q2s", "J7s", "J5s", "J4s",
             "T6s", "T5s", "85s", "74s", "64s", "53s", "43s", "A7o", "A6o", "K8o", "K7o", "87o", "76o"],
}
# Linear 3-betting vs fish who rarely fold to 3-bets (Fig 56): 3-bet these, call the rest of LINEAR_CALL.
LINEAR_3BET = X("88+ A9s+ KTs+ QTs+ JTs ATo+ KJo+")
LINEAR_CALL = X("22-77 A2s-A8s J9s T9s T8s 98s 97s 87s 76s 65s")
# SB vs a CO/BU reg with no flatting range (Fig 57).
SB_3BET_SHOVE = X("99+ AKs AKo")
SB_3BET_FOLD = X("88 A8s+ A2s-A5s KTs+ QTs+ JTs J9s T9s 98s AJo+ KQo") - SB_3BET_SHOVE

# Squeezing (Fig 59 polar vs regs; Fig 60 linear with a fish caller).
SQUEEZE_VALUE = {"early": X("QQ+ AKs AKo"), "HJ": X("QQ+ AKs AKo"), "CO": X("JJ+ AQs+ AKo AQo"),
                 "late": X("TT+ ATs+ KJs+ AJo+ KQo")}
SQUEEZE_LINEAR = X("TT+ A9s+ KTs+ AJo+ KQo")
SQUEEZE_CALL_LINEAR = X("22-99 QJs QTs JTs T9s 98s")

# ------------------------------------------------------------------------- facing a 3-bet, ch.11
# Each entry: (4-bet/call, call, 4-bet/fold).
FACING_3BET = {
    # UTG/HJ opener vs a 3-bet (§11.1 examples: KK+ for value, AQo as a 4-bet bluff, AK/AQs call)
    "early": (X("KK+"), X("QQ-99 AKs AKo AQs AJs KQs KJs QJs JTs"), X("AQo A5s")),
    # CO (or any late opener) vs a blind's 3-bet (Fig 64)
    "late": (X("QQ+ AKs AKo"), X("JJ-99 AQs AJs ATs KQs KJs QJs JTs AQo AJo KQo"), X("A9s A8s A2s-A5s KTs KJo")),
    # BU vs BB, or SB vs BB: wider vs wide 3-bets (Fig 65)
    "steal": (X("JJ+ AKs AKo"), X("77-TT A2s-AQs K9s+ QJs QTs Q9s JTs J9s T9s T8s 98s 97s 87s 76s "
                                  "ATo+ KTo+ QJo QTo"), X("K2s-K8s A9o A8o A5o K9o K8o")),
}
FACING_3BET_PASSIVE_FISH = (X("AA"), X("66-KK T9s 98s"), set())  # Fig 66
FACING_SQUEEZE = (X("JJ+ AKs AKo"), X("77-TT A9s+ KTs+ QTs+ JTs T9s 98s AJo+ KJo+"),
                  X("A2s-A8s K7s-K9s ATo"))  # Fig 68 (as the opener)
CALLER_VS_SQUEEZE = (X("QQ+ AKs AKo"), X("JJ TT AQs AJs KQs"), set())  # Fig 69/70 (as the flatter)
COLD_3BET_STEAL = (X("JJ+ AKs AKo"), set(), X("AQs AJs KQs AQo AJo KQo"))  # Fig 71
COLD_3BET_EARLY = (set(), X("JJ+ AKs AKo"), set())  # Fig 72: call only, no cold 4-bets
# Vs a ~40bb 3-bettor: shove or fold, flat the hands with pair potential (Fig 80).
VS_SHORT_3BET = (X("22+ ATs+ AQo+"), X("KTs+ QTs+ JTs T9s KQo AJo"), set())

# Stacking off vs a 4-bet after our 3-bet (Ch.9 AKo example; §11.2 standard 4-bet/call ranges).
CALL_4BET = {"early": X("KK+ AKs"), "HJ": X("QQ+ AKs AKo"), "CO": X("QQ+ AKs AKo"), "late": X("JJ+ AKs AKo")}

# ------------------------------------------------------------------------- ISO frequent-strength ladder, §3.2
# Level 1 (always) .. 7 (needs everything else): taken from the narrowest chart a hand is in.
def iso_level(cls: str) -> int:
    if cls in X("JJ+ AQs+ AKo"):
        return 1
    if cls in X("TT AJs+ KJs+ AQo"):
        return 2
    if cls in (_UTG - {"77"}) | X("KTo A5s"):
        return 3
    if cls in _HJ | X("77 87s"):
        return 4
    if cls in _CO | X("75s K8o A2o-A8o"):
        return 5
    if cls in OPEN["BU"] | X("Q7o 97o T3s"):
        return 6
    return 7


def summary() -> dict[str, float]:
    return {k: round(range_percent(v) * 100, 1) for k, v in OPEN.items()}
