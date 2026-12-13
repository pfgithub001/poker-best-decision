"""Builds the full recommendation for hero: the book decision plus the numbers behind it."""

from . import postflop, preflop
from .advice import Advice
from .board import analyze, texture, TIER_NAMES
from .equity import equity, pot_odds, rule_of_2_and_4
from .game import Hand, PREFLOP, RIVER, fmt
from .reading import continuing_range, preflop_line, villain_range, weak_share


def advise(hand: Hand, iterations: int = 4000) -> Advice:
    hero = hand.hero
    bb = hand.bb
    villains = hand.villains_in()
    if hand.street == PREFLOP:
        villains = [v for v in villains if preflop_line(hand, v) != "none"]
    ranges, stories = [], []
    for v in villains:
        rng, story = villain_range(hand, v)
        ranges.append(rng)
        stories.append(f"{hand.seats[v].label}: {story}")
    iters = max(1500, iterations // max(1, len(ranges)))
    eq = equity(hand.hole, hand.board, ranges, iters) if ranges else None

    eq_call = None
    if hand.street == PREFLOP:
        adv = preflop.advise(hand, hero)
    else:
        # Clarke §5.1: a value bet needs >50% against the range that *calls*, not the whole range.
        calling = [continuing_range(r, hand.board, hand.seats[v].ptype) for v, r in zip(villains, ranges)]
        eq_call = equity(hand.hole, hand.board, calling, iters) if calling else None
        bettor = hand.aggressor(hand.street)
        air = None
        if bettor is not None and bettor in villains:
            air = weak_share(ranges[villains.index(bettor)], hand.board)
        adv = postflop.advise(hand, hero, eq if eq is not None else 0.5, eq_call, air)

    to_call = hand.to_call(hero)
    nums = [("Pot", f"{fmt(hand.pot)} ({fmt(hand.pot / bb)}bb)")]
    if to_call:
        nums.append(("To call", f"{fmt(to_call)} → pot odds {pot_odds(to_call, hand.pot) * 100:.0f}%"))
    if eq is not None:
        nums.append(("Equity", f"{eq * 100:.0f}% vs estimated range{'s' if len(ranges) > 1 else ''}"
                     + (f", {eq_call * 100:.0f}% vs the hands that would call a bet" if eq_call is not None and not to_call else "")))
    if hand.board:
        read = analyze(hand.hole, hand.board)
        nums.append(("Hand", f"{read.describe()} [{TIER_NAMES[read.tier]}]"))
        nums.append(("Board", texture(hand.board).describe()))
        if read.draw_label and hand.street < RIVER:
            to_come = 2 if hand.street == 1 else 1
            dirty = f", {len(read.dirty_outs)} risky" if read.dirty_outs else ""
            when = "by the river" if to_come == 2 else "on the river"
            nums.append(("Outs", f"{len(read.outs)}{dirty} → rule of {4 if to_come == 2 else 2}: "
                                  f"≈{rule_of_2_and_4(len(read.outs), to_come) * 100:.0f}% {when}"))
        eff = hand.effective_stack(hero)
        start_pot = hand.pot - sum(s.street_bet for s in hand.seats)
        nums.append(("Stacks", f"effective {fmt(eff)} ({fmt(eff / bb)}bb), "
                               f"SPR {eff / start_pot:.1f} (at start of street)"))
    else:
        eff = hand.effective_stack(hero)
        nums.append(("Stacks", f"effective {fmt(eff)} ({fmt(eff / bb)}bb)"))
    adv.numbers = nums
    adv.ranges = stories
    return adv
