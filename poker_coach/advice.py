"""The recommendation shown at hero's turn."""

from dataclasses import dataclass, field

VOSTI = "Vosti"
SM = "Sklansky & Miller"
CLARKE = "Clarke"


@dataclass
class Advice:
    action: str  # fold, check, call, bet, raise, allin
    amount: float | None = None  # street total for bet/raise/allin ("to")
    headline: str = ""
    reasons: list[str] = field(default_factory=list)
    numbers: list[tuple[str, str]] = field(default_factory=list)
    plan: str = ""
    ranges: list[str] = field(default_factory=list)  # how each opponent's range was estimated

    def why(self, text: str, source: str = ""):
        self.reasons.append(f"{text} [{source}]" if source else text)
        return self


def round_chips(x: float, bb: float) -> float:
    step = bb / 2
    return max(step, round(x / step) * step)
