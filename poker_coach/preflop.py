"""Preflop decisions: Clarke's Grinder's Manual charts and rules (ch.2-3, 6, 10-11, 14), Vosti/S&M as backup."""

from dataclasses import dataclass

from . import charts as C
from .advice import Advice, CLARKE, SM, round_chips
from .game import Hand, PREFLOP, fmt
from .profiles import is_fish, passive_fish, profile
from .ranges import combo_count, expand, hand_class

PAIRS = {r * 2 for r in "23456789TJQKA"}


def aggressive(hand: Hand, i: int, to: float, headline: str, commit_frac: float = 0.4) -> Advice:
    """Bet/raise to `to`, or move all-in when that would commit a big part of the stack anyway."""
    s = hand.seats[i]
    max_to = s.stack + s.street_bet
    to = round_chips(to, hand.bb)
    if to >= max_to or (to - s.street_bet) >= commit_frac * (s.stack):
        return Advice("allin", max_to, f"ALL-IN ({fmt(max_to)})")
    kind = "bet" if hand.current_bet == 0 else "raise"
    return Advice(kind, to, f"{headline} to {fmt(to)} ({fmt(to / hand.bb)}bb)")


def _summary(hand: Hand, hero: int):
    limpers, callers, raisers = [], [], []
    for a in hand.street_actions(PREFLOP):
        if a.seat == hero:
            continue
        if a.kind == "raise":
            raisers.append(a.seat)
            callers = []
        elif a.kind == "call":
            (callers if raisers else limpers).append(a.seat)
    hero_raised = any(a.seat == hero and a.kind == "raise" for a in hand.street_actions(PREFLOP))
    return limpers, callers, raisers, hero_raised


def _vs(hand: Hand, seat: int) -> str:
    s = hand.seats[seat]
    t = "" if s.ptype == "unknown" else f" ({s.ptype.upper()})"
    return f"{s.label}{t}"


@dataclass
class Ctx:
    hand: Hand
    hero: int
    cls: str
    pos: str  # Clarke position of hero: EP UTG HJ CO BU SB BB
    limpers: list
    callers: list
    raisers: list
    hero_raised: bool

    @property
    def bb(self):
        return self.hand.bb

    @property
    def seat(self):
        return self.hand.seats[self.hero]

    @property
    def to_call(self):
        return self.hand.to_call(self.hero)

    @property
    def eff_bb(self):
        return self.hand.effective_stack(self.hero) / self.bb

    @property
    def is_bb(self):
        return self.hero == self.hand.bb_seat

    @property
    def is_sb(self):
        return self.hero == self.hand.sb_seat and self.hand.n > 2

    def behind(self) -> list[int]:
        """Seats still to act after hero preflop."""
        return [j for j in range(self.hero + 1, self.hand.n) if not self.hand.seats[j].folded]

    def types(self, seats) -> list[str]:
        return [self.hand.seats[j].ptype for j in seats]

    def ip_vs(self, seats) -> bool:
        order = self.hand.postflop_order()
        return all(order.index(self.hero) > order.index(j) for j in seats)

    def stack_bb(self, j: int) -> float:
        s = self.hand.seats[j]
        return (s.stack + s.street_bet) / self.bb


def advise(hand: Hand, hero: int) -> Advice:
    seat = hand.seats[hero]
    ctx = Ctx(hand, hero, hand_class(*hand.hole), C.pos(seat.chart), *_summary(hand, hero))
    raises = hand.preflop_raises()
    if raises == 0:
        return _iso(ctx) if ctx.limpers else _open(ctx)
    if raises == 1:
        return _facing_open(ctx)
    if raises == 2:
        if ctx.hero_raised:
            return _facing_3bet(ctx)
        return _cold_3bet(ctx)
    return _facing_4bet_plus(ctx)


# ----------------------------------------------------------------------------------------- opening, ch.2
def _open(ctx: Ctx) -> Advice:
    hand, cls, p = ctx.hand, ctx.cls, ctx.pos
    if ctx.is_bb:
        return Advice("check", headline="CHECK (you win the blinds or see a free flop)")
    behind = ctx.behind()
    blinds = [j for j in (hand.sb_seat, hand.bb_seat) if j in behind]
    blind_types = ctx.types(blinds)
    fish_in_blinds = any(is_fish(t) for t in blind_types)
    light_3bettors = any(t in ("lag", "maniac") for t in ctx.types(behind))
    btn = next((j for j in behind if hand.seats[j].chart == "BTN"), None)

    chart, note = C.OPEN[p], f"{p} opening chart"
    if fish_in_blinds and p in C.OPEN_HUNT:
        chart, note = C.OPEN_HUNT[p], f"{p} 'fish hunting' chart (a fish is in the blinds)"
    elif p == "CO" and btn is not None and hand.seats[btn].ptype == "nit":
        chart, note = C.OPEN_CO_VS_NIT_BU, "CO chart for when the button is a nit (it rarely 3-bets or calls)"
    elif light_3bettors and p in C.OPEN_DEFENSIVE:
        chart, note = C.OPEN_DEFENSIVE[p], f"defensive {p} chart (light 3-bettors behind)"

    if cls not in chart:
        adv = Advice("fold", headline="FOLD")
        adv.why(f"{cls} is not in the {note}. Never open-limp: raise or fold.", f"{CLARKE} §2")
        return adv

    # Sizes, §2.3-2.7
    fishy_table = sum(is_fish(t) for t in ctx.types(behind)) >= 2
    if p in ("EP", "UTG", "HJ"):
        size, why = (4, "4x at a fishy table") if fishy_table else (3, "3x from early position")
    elif p == "CO":
        size, why = (3, "3x with a fish in the blinds") if fish_in_blinds else (2.5, "2.5x from the CO")
    elif p == "BU":
        size, why = (3, "3x to target the fish in the blinds") if fish_in_blinds else (2, "2x vs regs in the blinds")
    else:  # SB
        size, why = (3, "3x vs a fish in the BB") if fish_in_blinds else (2.5, "2.5x from the SB")
    if ctx.eff_bb <= 25:
        size, why = 2, "2x with short stacks"
    adv = aggressive(hand, ctx.hero, ctx.bb * size, "RAISE")
    adv.why(f"{cls} is in the {note} (~{C.range_percent(chart) * 100:.0f}% of hands): open-raise, {why}.",
            f"{CLARKE} §2.3-2.7")
    if p in ("CO", "BU", "SB"):
        rfe = size - (0.5 if p == "SB" else 0)
        rfe = rfe / (rfe + 1.5)
        adv.why(f"A steal risks {fmt(size)}bb to win 1.5bb: it needs the blinds to fold ~{rfe * 100:.0f}%, "
                "less in practice because you also win postflop.", f"{CLARKE} §2.6 required fold equity")
    if p == "EP":
        adv.why("Seats 7-9 use a tightened UTG chart (extrapolated, not in the book).")
    return adv


# ----------------------------------------------------------------------------------------- limpers, ch.3
def _iso(ctx: Ctx) -> Advice:
    hand, cls = ctx.hand, ctx.cls
    limpers = ctx.limpers
    ltypes = ["fish" if t == "unknown" else t for t in ctx.types(limpers)]  # limpers are usually fish
    ip = ctx.ip_vs(limpers) and not (ctx.is_sb or (ctx.is_bb and limpers != [hand.sb_seat]))
    behind_types = ctx.types(ctx.behind())

    level = C.iso_level(cls)
    allowed, factors = 3, []
    allowed += 1 if ip else -2
    factors.append("in position" if ip else "out of position")
    if "whale" in ltypes:
        allowed += 2
        factors.append("a whale limped")
    elif any(t in ("station", "maniac") for t in ltypes):
        allowed -= 1
        factors.append("the limper doesn't fold")
    elif all(t == "fish" for t in ltypes):
        allowed += 1
        factors.append("fit-or-fold limper")
    if len(limpers) == 1:
        allowed += 1
        factors.append("one limper")
    else:
        allowed -= 1 if len(limpers) == 2 else 2
        factors.append(f"{len(limpers)} limpers")
    if any(t in ("lag", "maniac") for t in behind_types):
        allowed -= 1
        factors.append("aggressive players behind")
    elif all(t in ("nit", "fish", "whale") for t in behind_types):
        allowed += 1
        factors.append("nobody active behind")

    if level <= allowed:
        size = 3 + len(limpers) + (0 if ip else 1)
        if any(t in ("fish", "station", "whale") for t in behind_types):
            size += 1
        elif any(t in ("lag", "maniac") for t in behind_types):
            size -= 1
        adv = aggressive(hand, ctx.hero, ctx.bb * max(3, size), "RAISE (isolate)")
        adv.why(f"ISO triangle: {cls} has enough frequent strength (level {level} of 7) given "
                f"{', '.join(factors)}.", f"{CLARKE} §3.1-3.4 (ladder approximated)")
        adv.why("Size: 3bb + 1bb per limper, +1bb out of position, +1bb with fish behind, -1bb with "
                "aggressive players behind.", f"{CLARKE} §3.6")
        if "fish" in ltypes:
            adv.plan = "Fit-or-fold fish: c-bet most flops."
        elif any(t in ("station", "whale") for t in ltypes):
            adv.plan = "Vs a station: value bet relentlessly, don't bluff."
        return adv

    # Limping triangle: pot odds, implied odds, steal potential (§3.5)
    if ctx.is_bb:
        adv = Advice("check", headline="CHECK (free flop)")
        return adv.why(f"{cls} isn't strong enough to raise out of position; see the flop for free.",
                       f"{CLARKE} §3.5")
    suited_or_pair = cls in PAIRS or cls.endswith("s")
    if suited_or_pair and (ctx.is_sb or (ip and ctx.eff_bb >= 50 and len(limpers) >= 1)):
        what = "COMPLETE" if ctx.is_sb else "CALL"
        adv = Advice("call", hand.current_bet, f"{what} {fmt(ctx.to_call)} (limp behind)")
        adv.why(f"Too weak to isolate ({', '.join(factors)}), but the price is good and {cls} can flop big: "
                "limp behind.", f"{CLARKE} §3.5 limping triangle")
        adv.plan = "Postflop: play your strong hands and draws; fit-or-fold limpers give up a lot to a bet."
        return adv
    adv = Advice("fold", headline="FOLD")
    return adv.why(f"{cls} is too weak to isolate ({', '.join(factors)}) and not a good hand to limp behind.",
                   f"{CLARKE} §3.1-3.5")


# ----------------------------------------------------------------------------------------- facing an open
_SIZES = {  # Fig 62 3-bet sizes vs regs at 100bb: open -> (OOP, OOP squeeze, IP, IP squeeze)
    2.0: (7, 9, 6.5, 8), 2.5: (8, 11, 7, 10), 3.0: (10, 12, 8, 11), 4.0: (12, 13, 11, 12)}


def _three_bet_size(ctx: Ctx, open_to: float, ip: bool, squeeze: bool, vs_fish: bool) -> float:
    open_bb = open_to / ctx.bb
    if vs_fish:
        return open_to * 4 + open_to * len(ctx.callers)
    key = min(_SIZES, key=lambda k: abs(k - open_bb))
    row = _SIZES[key]
    size = row[(2 if ip else 0) + (1 if squeeze else 0)] * open_bb / key
    if squeeze and len(ctx.callers) > 1:
        size += open_bb * (len(ctx.callers) - 1)
    return size * ctx.bb


def _key(p: str) -> str:
    return {"EP": "early", "UTG": "early", "HJ": "HJ", "CO": "CO"}.get(p, "late")


def _bluffs(key: str, exclude: set, value: set, ratio: float) -> set:
    target = sum(combo_count(c) for c in value) * ratio
    out, total = set(), 0
    for cls in C.BLUFF_3BET[key]:
        if total >= target:
            break
        if cls in exclude:
            continue
        out.add(cls)
        total += combo_count(cls)
    return out


def _facing_open(ctx: Ctx) -> Advice:
    hand, cls = ctx.hand, ctx.cls
    raiser = ctx.raisers[-1]
    rseat = hand.seats[raiser]
    rp = C.pos(rseat.chart)
    if raiser == hand.bb_seat and hand.n > 2:
        rp = "BB"
    rtype = rseat.ptype
    prof = profile(rtype)
    open_to = hand.current_bet
    open_bb = open_to / ctx.bb
    ip = ctx.ip_vs([raiser] + ctx.callers)
    squeeze = bool(ctx.callers)
    vs_raiser = min(ctx.stack_bb(ctx.hero), ctx.stack_bb(raiser))
    key = _key(rp)

    # Hero limped and got isolated: continue only with pairs/suited hands at a good price, or 3-bet big hands.
    if ctx.limpers and any(a.seat == ctx.hero and a.kind == "call" for a in hand.street_actions(PREFLOP)) \
            or rp == "BB":
        if cls in expand("QQ+ AKs AKo"):
            adv = aggressive(hand, ctx.hero, open_to * 3, "RE-RAISE")
            return adv.why(f"{cls} is too strong to just call the isolation raise.", f"{CLARKE} §10.1")
        if (cls in PAIRS or cls in expand("A2s+ KTs+ QTs+ JTs T9s 98s 87s")) and ctx.to_call * 8 <= vs_raiser * ctx.bb:
            adv = Advice("call", hand.current_bet, f"CALL {fmt(ctx.to_call)}")
            return adv.why("You already invested; a pair or suited hand can call the isolation raise.",
                           f"{CLARKE} ch.6 reasons to call")
        return Advice("fold", headline="FOLD").why("Weak hand vs the isolation raise: fold.", f"{CLARKE} ch.6")

    # Short stacks: 3-bet shove or fold (§14.2)
    if vs_raiser <= 25:
        shove = expand("55+ A9s+ KJs+ ATo+ KQo")
        if cls in shove:
            adv = Advice("allin", ctx.seat.stack + ctx.seat.street_bet, f"ALL-IN ({fmt(ctx.seat.stack + ctx.seat.street_bet)})")
            return adv.why(f"Only {vs_raiser:.0f}bb effective: no flatting range, 3-bet shove or fold.",
                           f"{CLARKE} §14.2 playing shallow")
        return Advice("fold", headline="FOLD").why(
            f"Only {vs_raiser:.0f}bb effective: {cls} is not strong enough to shove.", f"{CLARKE} §14.2")

    # Which flatting range does hero have?
    flat, flat_note = set(), ""
    if ctx.is_bb:
        if rp == "SB":
            size_key = min(C.BB_VS_SB, key=lambda k: abs(k - open_bb))
            flat, flat_note = C.BB_VS_SB[size_key], f"BB vs SB {size_key:g}x chart (Fig 36)"
        elif rp == "BU":
            size_key = min(C.BB_VS_BU, key=lambda k: abs(k - open_bb))
            flat, flat_note = C.BB_VS_BU[size_key], f"BB vs BU {size_key:g}x chart (Fig 32)"
        else:
            flat, flat_note = C.BB_DEFEND.get(rp, C.BB_DEFEND["UTG"]), f"BB vs {rp} defence chart (Fig 31)"
    elif ctx.is_sb:
        bb_type = hand.seats[hand.bb_seat].ptype if not hand.seats[hand.bb_seat].folded else "nit"
        if rp in C.SB_FLAT_VS_EARLY:
            flat, flat_note = C.SB_FLAT_VS_EARLY[rp], f"SB vs {rp} flatting chart (Fig 33)"
        elif is_fish(bb_type) and rp in C.SB_FLAT_FISH_BB:
            flat, flat_note = C.SB_FLAT_FISH_BB[rp], "SB flatting chart with a fish in the BB (Fig 34)"
        elif bb_type == "nit" and rp in C.SB_FLAT_PASSIVE_BB:
            flat, flat_note = C.SB_FLAT_PASSIVE_BB[rp], "SB flatting chart with a passive BB (Fig 35)"
    elif ip:
        flat = C.COLD_CALL_IP.get((rp, ctx.pos), C.COLD_CALL_IP[("UTG", "HJ")])
        flat_note = f"{ctx.pos} vs {rp} cold-calling chart (Fig 28-30)"

    linear = prof.fold_to_3bet < 50
    deep_oop = ctx.eff_bb >= 200 and not ip and bool(flat) and not is_fish(rtype)
    vs_fish = is_fish(rtype)
    size = _three_bet_size(ctx, open_to, ip, squeeze, vs_fish and rtype == "fish")

    if squeeze:
        ctypes = ctx.types(ctx.callers)
        if any(is_fish(t) for t in ctypes) or linear:
            value, call = C.SQUEEZE_LINEAR, (C.SQUEEZE_CALL_LINEAR if (ip or ctx.is_bb) else set())
            mode, src = "linear squeeze (a fish called: isolate him with value)", "Fig 60"
            bluffs = set()
        else:
            value = C.SQUEEZE_VALUE[key]
            call = (flat - value) - expand("AJo KQo KJo QJo ATo KTo QTo JTo")  # offsuit broadways drop multiway
            bluffs = _bluffs(key, value | call, value, 1.5) | ({"KQo", "AJo"} - call - value)
            mode, src = "polar squeeze", "Fig 59"
        return _decide(ctx, value, call, bluffs, size, f"{mode}", src, "SQUEEZE", flat_note, vs_raiser)

    if vs_fish and linear:
        value = C.LINEAR_3BET
        call = C.LINEAR_CALL | (flat - value) if (ip or ctx.is_bb) else set()
        return _decide(ctx, value, call, set(), size,
                       f"linear vs {_vs(hand, raiser)}: fish rarely fold to 3-bets, so 3-bet for value only",
                       "§10.1 / Fig 56", "3-BET", flat_note, vs_raiser)

    if ctx.is_sb and not flat:
        return _decide(ctx, C.SB_3BET_SHOVE, set(), C.SB_3BET_FOLD, size,
                       "SB vs a late open with a reg in the BB: no flatting range, 3-bet or fold",
                       "§6.3 / Fig 57", "3-BET", "", vs_raiser)

    value = C.VALUE_3BET[key]
    if linear:  # a reg who doesn't fold enough to 3-bets (e.g. LAG): linear, value-heavy
        value = value | (C.LINEAR_3BET & flat if rp in ("CO", "BU", "SB") else set())
        call = flat - value
        bluffs = set()
        mode = f"linear vs {_vs(hand, raiser)} (folds only ~{prof.fold_to_3bet:.0f}% to 3-bets)"
    else:
        call = flat - value
        ratio = 1.25 if prof.fold_to_3bet < 60 else 1.77
        bluffs = _bluffs(key, value | call, value, ratio) if flat else set()
        mode = (f"polar vs {_vs(hand, raiser)} (folds ~{prof.fold_to_3bet:.0f}% to 3-bets): value + "
                f"blocker bluffs at ~{ratio}:1")
    if deep_oop:
        call = call | (value - expand("AA KK"))
        value, bluffs = expand("AA KK"), set()
        mode = "200bb+ deep and out of position vs a competent opener: no 3-bet range, flat"
    elif ctx.eff_bb >= 140 and ip:
        call = call | (expand("22-55 65s 76s 87s 98s T9s 86s 97s") - value)
    return _decide(ctx, value, call, bluffs, size, mode, "§10.1-10.3", "3-BET", flat_note, vs_raiser)


def _decide(ctx: Ctx, value, call, bluffs, size, mode, src, verb, flat_note, vs_raiser) -> Advice:
    hand, cls = ctx.hand, ctx.cls
    if cls in value:
        adv = aggressive(hand, ctx.hero, size, verb)
        adv.why(f"{cls} is a value {verb.lower()}: {mode}.", f"{CLARKE} {src}")
        adv.why(f"Size from the book's table: {fmt(size / ctx.bb)}bb, same size for value and bluffs.",
                f"{CLARKE} §10.5")
        adv.plan = "Facing a 4-bet: stack off with your best value hands, fold the rest."
        return adv
    if cls in call:
        investment = ctx.to_call / ctx.bb
        small_pair = cls in PAIRS and cls in expand("22-99")
        if small_pair and vs_raiser < 10 * investment:
            return Advice("fold", headline="FOLD").why(
                f"Set mining needs ~10x the call behind (you'd need {10 * investment:.0f}bb, there are "
                f"{vs_raiser:.0f}bb).", f"{CLARKE} §6.1 set-mining rule")
        adv = Advice("call", hand.current_bet, f"CALL {fmt(ctx.to_call)}")
        adv.why(f"{cls} is in the {flat_note or 'calling range'}: good shape vs the opening range, but not "
                "a value 3-bet against the hands that continue.", f"{CLARKE} §6.1-6.4")
        if mode.startswith("200bb"):
            adv.why(mode[0].upper() + mode[1:] + ".", f"{CLARKE} §14.1 playing deep")
        if small_pair:
            adv.why("Set value: you flop a set ~1 in 9 and need to win ~10x the call when you do.",
                    f"{CLARKE} §6.1 / {SM}: implied odds")
            adv.plan = "No set: usually give up unless checked to."
        return adv
    if cls in bluffs and "no flatting range" in mode:
        adv = aggressive(hand, ctx.hero, size, verb)
        adv.why(f"{cls} is in the 3-bet/fold part of the range: {mode}.", f"{CLARKE} {src}")
        adv.plan = "Fold to a 4-bet."
        return adv
    if cls in bluffs:
        adv = aggressive(hand, ctx.hero, size, f"{verb} (bluff)")
        adv.why(f"{cls} is one of the best folding hands (blockers to the big hands, playable when called): "
                f"use it as a 3-bet bluff. {mode[0].upper() + mode[1:]}.", f"{CLARKE} {src} / ch.9 Blockers")
        adv.plan = "Fold to a 4-bet."
        return adv
    adv = Advice("fold", headline="FOLD")
    adv.why(f"{cls} is not in the value, call or bluff range here ({mode}).", f"{CLARKE} {src}")
    return adv


# ----------------------------------------------------------------------------------------- facing a 3-bet, ch.11
def _facing_3bet(ctx: Ctx) -> Advice:
    hand, cls = ctx.hand, ctx.cls
    tb = ctx.raisers[-1]
    ttype = hand.seats[tb].ptype
    tb_stack = ctx.stack_bb(tb)
    ip = ctx.ip_vs([tb])
    squeezed = bool([a for a in hand.street_actions(PREFLOP)
                     if a.kind == "call" and a.seat != ctx.hero and _after_hero_raise(hand, ctx.hero, a)])
    if tb_stack <= 45:
        table, src = C.VS_SHORT_3BET, f"Fig 80 (a ~{tb_stack:.0f}bb 3-bettor: shove or fold)"
        shove = True
    elif passive_fish(ttype):
        table, src, shove = C.FACING_3BET_PASSIVE_FISH, "Fig 66 (a passive fish's 3-bet is the nuts)", False
    elif squeezed:
        table, src, shove = C.FACING_SQUEEZE, "Fig 68 (facing a squeeze)", False
    else:
        k = "early" if ctx.pos in ("EP", "UTG", "HJ") else ("late" if ctx.pos == "CO" else "steal")
        if ttype == "maniac":
            k = "steal"
        table, shove = C.FACING_3BET[k], False
        src = {"early": "§11.1 examples (early opener)", "late": "Fig 64", "steal": "Fig 65"}[k]
    four_call, call, four_fold = table
    if cls in four_call:
        if shove:
            s = ctx.seat
            adv = Advice("allin", s.stack + s.street_bet, f"ALL-IN ({fmt(s.stack + s.street_bet)})")
            return adv.why(f"{cls}: vs a short 3-bettor a 4-bet is a shove.", f"{CLARKE} §14.2 / {src}")
        adv = aggressive(hand, ctx.hero, hand.current_bet * (2.2 if ip else 2.5), "4-BET", 0.35)
        adv.why(f"{cls} is in the 4-bet/call range: build the pot and get it in vs a 5-bet.", f"{CLARKE} {src}")
        adv.plan = "Facing a 5-bet shove: call."
        return adv
    if cls in call:
        need = ctx.to_call / ctx.bb
        if cls in expand("22-88") and ctx.eff_bb < 10 * need + 10:
            return Advice("fold", headline="FOLD").why(
                "A small pair needs ~10x the call behind to set-mine vs a 3-bet.", f"{CLARKE} §11.1")
        adv = Advice("call", hand.current_bet, f"CALL {fmt(ctx.to_call)}")
        adv.why(f"{cls} is in the flatting range vs the 3-bet: playable postflop, keeps your range uncapped.",
                f"{CLARKE} {src} / Fig 63 flatting factors")
        if not ip:
            adv.why("Out of position you need more: frequent strength and versatility.", f"{CLARKE} §11.1")
        return adv
    if cls in four_fold:
        adv = aggressive(hand, ctx.hero, hand.current_bet * (2.2 if ip else 2.5), "4-BET (bluff)", 0.35)
        adv.why(f"{cls} is a 4-bet bluff: it blocks the big hands (A/K) and is too weak to call.",
                f"{CLARKE} {src} / ch.9 Blockers")
        adv.plan = "Fold to a 5-bet."
        return adv
    adv = Advice("fold", headline="FOLD")
    return adv.why(f"{cls} is not strong enough to continue vs this 3-bet.", f"{CLARKE} {src} / §11.2")


def _after_hero_raise(hand: Hand, hero: int, action) -> bool:
    acts = hand.street_actions(PREFLOP)
    hero_idx = next((k for k, a in enumerate(acts) if a.seat == hero and a.kind == "raise"), None)
    return hero_idx is not None and acts.index(action) > hero_idx and not any(
        a.kind == "raise" for a in acts[hero_idx + 1: acts.index(action)])


def _cold_3bet(ctx: Ctx) -> Advice:
    hand, cls = ctx.hand, ctx.cls
    hero_called = any(a.seat == ctx.hero and a.kind == "call" for a in hand.street_actions(PREFLOP))
    opener = ctx.raisers[0]
    op = C.pos(hand.seats[opener].chart)
    if hero_called:
        table, src = C.CALLER_VS_SQUEEZE, "Fig 69/70 (you flatted and got squeezed)"
    elif op in ("CO", "BU", "SB"):
        table, src = C.COLD_3BET_STEAL, "Fig 71 (facing a 3-bet cold in a steal spot: 4-bet or fold)"
    else:
        table, src = C.COLD_3BET_EARLY, "Fig 72 (facing a 3-bet cold vs an early open: call only)"
    four_call, call, four_fold = table
    if cls in four_call:
        adv = aggressive(hand, ctx.hero, hand.current_bet * 2.3, "4-BET", 0.35)
        return adv.why(f"{cls}: 4-bet and get it in.", f"{CLARKE} {src}")
    if cls in call:
        adv = Advice("call", hand.current_bet, f"CALL {fmt(ctx.to_call)}")
        return adv.why(f"{cls} continues by calling.", f"{CLARKE} {src}")
    if cls in four_fold:
        adv = aggressive(hand, ctx.hero, hand.current_bet * 2.3, "4-BET (bluff)", 0.35)
        adv.why(f"{cls} blocks the 3-bettor's value hands: cold 4-bet as a bluff.", f"{CLARKE} {src}")
        adv.plan = "Fold to a 5-bet."
        return adv
    return Advice("fold", headline="FOLD").why("Facing a raise and a 3-bet: fold all but the hands in the chart.",
                                                f"{CLARKE} {src}")


def _facing_4bet_plus(ctx: Ctx) -> Advice:
    hand, cls = ctx.hand, ctx.cls
    first = next(a.seat for a in hand.street_actions(PREFLOP) if a.kind == "raise")
    op = C.pos(hand.seats[first].chart)
    villain = ctx.raisers[-1]
    vtype = hand.seats[villain].ptype
    if not ctx.hero_raised:
        stack_off, why = expand("KK+"), "Cold facing a 4-bet: only AA/KK continue."
    elif passive_fish(vtype):
        stack_off, why = expand("KK+"), "A passive fish's 4-bet is almost always AA/KK."
    else:
        stack_off = C.CALL_4BET[_key(op)]
        why = f"Facing a 4-bet (or more) in a pot opened from {op}: stack off with {_range_str(stack_off)}."
    if cls in stack_off:
        s = ctx.seat
        adv = Advice("allin", s.stack + s.street_bet, f"ALL-IN ({fmt(s.stack + s.street_bet)})")
        return adv.why(why, f"{CLARKE} §11.2 / ch.9 (AK 4-bet/call)")
    adv = Advice("fold", headline="FOLD")
    adv.why(why, f"{CLARKE} §11.2")
    if ctx.hero_raised:
        adv.why("Your raise was a bluff or a 3-bet/fold hand: let it go.", f"{CLARKE} §10.1")
    return adv


def _range_str(classes) -> str:
    if classes == expand("KK+"):
        return "KK+"
    if classes == expand("KK+ AKs"):
        return "KK+ and AKs"
    if classes == expand("QQ+ AKs AKo"):
        return "QQ+ and AK"
    if classes == expand("JJ+ AKs AKo"):
        return "JJ+ and AK"
    return " ".join(sorted(classes))
