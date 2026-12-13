"""Monte Carlo equity against weighted ranges, plus pot-odds helpers."""

import itertools
import random
from bisect import bisect

from .cards import DECK
from .evaluator import evaluate


def _prepare(rng: dict, dead: set):
    combos, cum, total = [], [], 0.0
    for combo, w in rng.items():
        if w > 0 and combo[0] not in dead and combo[1] not in dead:
            total += w
            combos.append(combo)
            cum.append(total)
    if not combos:  # range emptied by card removal: fall back to any two live cards
        combos = [c for c in itertools.combinations(DECK, 2) if c[0] not in dead and c[1] not in dead]
        cum = list(range(1, len(combos) + 1))
        total = float(len(combos))
    return combos, cum, total


def equity(hero, board, villain_ranges: list[dict], iterations: int = 4000, seed=None) -> float:
    """Hero's share of the pot (ties split) against each villain's weighted range."""
    rnd = random.Random(seed)
    dead = set(hero) | set(board)
    prepared = [_prepare(r, dead) for r in villain_ranges]
    need = 5 - len(board)
    won = 0.0
    done = 0
    for _ in range(iterations):
        used = set(dead)
        hands = []
        combo = ()
        for combos, cum, total in prepared:
            for _try in range(30):
                combo = combos[bisect(cum, rnd.random() * total)]
                if combo[0] not in used and combo[1] not in used:
                    break
            else:
                combo = None
                break
            used.update(combo)
            hands.append(combo)
        if combo is None:
            continue
        stub = [c for c in DECK if c not in used]
        runout = list(board) + rnd.sample(stub, need)
        hero_val = evaluate(list(hero) + runout)
        best, ties = True, 1
        for h in hands:
            v = evaluate(list(h) + runout)
            if v > hero_val:
                best = False
                break
            if v == hero_val:
                ties += 1
        if best:
            won += 1.0 / ties
        done += 1
    return won / done if done else 0.0


def pot_odds(to_call: float, pot: float) -> float:
    """Share of the final pot you put in: the equity you need to call. `pot` includes the bet faced."""
    return to_call / (pot + to_call) if to_call > 0 else 0.0


def rule_of_2_and_4(outs: int, cards_to_come: int) -> float:
    """Vosti ch.14: outs x4 on the flop (two cards to come), outs x2 on the turn."""
    return min(outs * (4 if cards_to_come == 2 else 2), 100) / 100


def one_card_hit(outs: int, unseen: int) -> float:
    return outs / unseen if unseen else 0.0


def implied_needed(to_call: float, pot: float, hit: float) -> float:
    """Extra chips you must win later, when you hit, to make a call break even (S&M implied odds)."""
    if hit <= 0:
        return float("inf")
    return max(0.0, to_call / hit - (pot + to_call))
