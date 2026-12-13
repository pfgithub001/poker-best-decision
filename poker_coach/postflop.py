"""Flop, turn and river decisions: Clarke's Grinder's Manual (ch.4-5, 7-8, 12-14), Vosti and S&M as backup."""

from dataclasses import dataclass

from .advice import Advice, CLARKE, VOSTI, SM, round_chips
from .board import (
    AIR, WEAK, MEDIUM, STRONG, MONSTER, HandRead, Texture, analyze, backdoors, outs_equity, sdv_class, texture,
)
from .cards import rank, suit
from .game import Hand, PREFLOP, FLOP, TURN, RIVER, fmt
from .profiles import is_fish, passive_fish, profile


@dataclass
class Spot:
    hand: Hand
    hero: int
    read: HandRead
    tex: Texture
    equity: float
    pot: float
    to_call: float
    eff: float
    villains: list[int]
    pfa: int | None  # preflop aggressor
    ip: bool
    eq_call: float | None = None  # equity vs the range that calls a bet (Clarke §5.1)
    air: float | None = None  # weak share of the bettor's range (Clarke §7.1 Q2)

    @property
    def bb(self):
        return self.hand.bb

    @property
    def street(self):
        return self.hand.street

    @property
    def n_opp(self):
        return len(self.villains)

    @property
    def types(self) -> list[str]:
        return [self.hand.seats[v].ptype for v in self.villains]

    @property
    def all_fish(self):
        return all(is_fish(t) for t in self.types)

    @property
    def any_caller(self):
        """A station-like player who rarely folds is in the pot."""
        return any(t in ("station", "whale", "maniac") for t in self.types)

    @property
    def limped(self):
        return self.pfa is None

    @property
    def three_bet_pot(self):
        return self.hand.preflop_raises() >= 2

    @property
    def spr(self):
        """Stack-to-pot ratio at the start of this street (before this street's bets)."""
        start_pot = self.pot - sum(s.street_bet for s in self.hand.seats)
        return self.eff / start_pot if start_pot else 99

    @property
    def unseen(self):
        return 52 - 2 - len(self.hand.board)

    @property
    def sdv(self) -> str:
        return sdv_class(self.read, self.tex)

    @property
    def fold_equity(self) -> float:
        """Chance everyone folds to a c-bet: each player's fold-to-c-bet, multiplied (Clarke §4.1)."""
        fe = 1.0
        for t in self.types:
            fe *= profile(t).fold_to_cbet / 100
        return fe

    @property
    def value_eq(self) -> float:
        return self.eq_call if self.eq_call is not None else self.equity

    def outs_for_betting(self) -> float:
        """Effective outs plus overcard outs for unpaired hands (Clarke §4.1: two overcards ~6 outs)."""
        outs = self.read.effective_outs
        if self.read.tier <= WEAK and self.street < RIVER and self.read.value[0] == 0:
            top = max(rank(c) for c in self.hand.board)
            outs += 3 * sum(1 for c in self.hand.hole if rank(c) > top)
        return outs


def bet(spot: Spot, frac: float, headline: str) -> Advice:
    hand, s = spot.hand, spot.hand.seats[spot.hero]
    max_to = s.stack + s.street_bet
    if hand.current_bet == 0:
        to = round_chips(spot.pot * frac, spot.bb)
    else:  # raise: 3x a bet, 2.5x a raise
        facing_raise = any(a.kind == "raise" for a in hand.street_actions(hand.street))
        to = round_chips(hand.current_bet * (2.5 if facing_raise else 3), spot.bb)
    pot_if_called = spot.pot + (to - s.street_bet) + (to - hand.current_bet)
    wants_stacks = spot.read.tier >= STRONG or spot.read.effective_outs >= 8
    if to >= max_to or to - s.street_bet >= 0.6 * s.stack or (wants_stacks and max_to - to < pot_if_called):
        adv = Advice("allin", max_to, f"ALL-IN ({fmt(max_to)})")
        if to < max_to:
            adv.why("What's left behind would be less than the pot: just move all-in.", f"{SM}: bet-sizing")
        return adv
    kind = "bet" if hand.current_bet == 0 else "raise"
    pct = f" (~{frac * 100:.0f}% pot)" if kind == "bet" else ""
    return Advice(kind, to, f"{headline} {fmt(to)}{pct}")


def advise(hand: Hand, hero: int, equity: float, eq_call: float | None = None, air: float | None = None) -> Advice:
    read = analyze(hand.hole, hand.board)
    spot = Spot(
        hand=hand, hero=hero, read=read, tex=texture(hand.board), equity=equity,
        pot=hand.pot, to_call=hand.to_call(hero), eff=hand.effective_stack(hero),
        villains=hand.villains_in(), pfa=hand.aggressor(PREFLOP), ip=hand.in_position(hero),
        eq_call=eq_call, air=air,
    )
    adv = _facing_bet(spot) if spot.to_call > 0 else _no_bet(spot)
    if spot.eff / spot.bb >= 200 and read.one_pair and read.tier >= MEDIUM:
        adv.why("Deep stacked (200bb+): don't build a huge pot with one pair.", f"{CLARKE} §14.3 / {VOSTI} ch.30")
    return adv


# --------------------------------------------------------------------------------- sizing
def cbet_size(sp: Spot, value: bool) -> tuple[float, str]:
    """Clarke Fig 22: small on dry boards, large on wet ones; unbalanced vs fish (§4.2, §5.6)."""
    if sp.three_bet_pot:
        return 0.5, "about 1/2 pot in a 3-bet pot: that still gets stacks in by the river (§13.1)"
    if sp.all_fish and value:
        return 0.8, "big for value vs a fish: his range is inelastic, he calls anyway (§5.6)"
    if sp.types and all(t == "fish" for t in sp.types) and not value:
        return 0.4, "small with air vs a fit-or-fold fish: he folds his misses to any size (§4.2)"
    g = sp.tex.grade
    if g in ("bone_dry", "dry"):
        return 0.5, f"1/2 pot on a {g.replace('_', ' ')} board (§4.2 Fig 22)"
    if g == "semi_wet":
        return 0.62, "~3/5-2/3 pot on a semi-wet board (§4.2 Fig 22)"
    return 0.75, f"2/3 to full pot on a {g.replace('_', ' ')} board: charge the draws (§4.2 Fig 22)"


def _value_size(sp: Spot, default: float) -> float:
    if sp.any_caller or sp.all_fish:
        return max(default, 0.8)
    return default


# --------------------------------------------------------------------------------- no bet to call
def _no_bet(sp: Spot) -> Advice:
    hand, r = sp.hand, sp.read
    hero_pfa = sp.pfa == sp.hero
    prev_aggr = hand.aggressor(sp.street - 1) if sp.street > FLOP else sp.pfa
    barrel_spot = prev_aggr == sp.hero

    if sp.street == RIVER:
        return _river_no_bet(sp, barrel_spot)

    if r.tier >= STRONG and sp.spr <= 3:
        adv = bet(sp, 0.75, "BET")
        return adv.why(f"{r.describe()} with a low stack-to-pot ratio ({sp.spr:.1f}): bet and be happy "
                       "to get it all in.", f"{CLARKE} §14.4 / {SM}: pot size")

    if sp.street == FLOP and hero_pfa:
        return _cbet(sp)
    if sp.street == TURN and barrel_spot:
        return _barrel(sp)
    flop_acts = hand.street_actions(FLOP)
    flop_checked = sp.street == TURN and bool(flop_acts) and all(a.kind == "check" for a in flop_acts)
    if flop_checked and hero_pfa:
        return _delayed_cbet(sp)
    if flop_checked and sp.pfa is not None and not hero_pfa:
        adv = _probe(sp)
        if adv:
            return adv
    return _not_aggressor(sp)


def _cbet(sp: Spot) -> Advice:
    r, tex = sp.read, sp.tex
    sdv = sp.sdv
    if sdv == "value":
        # Fig 24 Q3: slowplay only in special spots
        aggro = all(t in ("lag", "maniac") for t in sp.types)
        if r.tier == MONSTER and not sp.ip and aggro and tex.grade_rank <= 1 and sp.n_opp == 1:
            adv = Advice("check", headline="CHECK (trap)")
            adv.why(f"{r.describe()} out of position vs an aggressive player on a dry board: let him bet, then "
                    "raise or call.", f"{CLARKE} §5.4 slowplaying")
            return adv
        frac, why = cbet_size(sp, True)
        adv = bet(sp, _value_size(sp, frac), "C-BET")
        adv.why(f"{r.describe()}: value bet. You want to build the pot (Q2), and slowplaying gains little.",
                f"{CLARKE} §5.1-5.4 value betting")
        adv.why(f"Size: {why}.", f"{CLARKE} §4.2")
        return adv
    if sdv == "stable" and sp.n_opp <= 2:
        adv = Advice("check", headline="CHECK (pot control)")
        adv.why(f"{r.describe()} has stable showdown value: worse hands fold to a bet and better hands call. "
                "Check to control the pot and let him bluff.", f"{CLARKE} §4.1 Fig 21 / {VOSTI} ch.26")
        return adv

    outs = sp.outs_for_betting()
    bdfd, bdsd = backdoors(sp.hand.hole, sp.hand.board)
    score, pros, cons = 0, [], []

    def f(points, text):
        nonlocal score
        score += points
        if points:
            (pros if points > 0 else cons).append(text)

    g = tex.grade
    f({"bone_dry": 2, "dry": 1, "semi_wet": 0, "wet": -1, "soaking": -2}[g], f"{g.replace('_', '-')} board")
    if outs >= 9 and (sp.n_opp <= 2 or outs >= 12):
        adv = bet(sp, cbet_size(sp, False)[0] if not sp.ip or outs < 12 else 0.75, "C-BET (semibluff)")
        adv.why(f"{r.draw_label or 'overcards and draws'} (~{outs:g} outs, {outs_equity(outs, 2) * 100:.0f}% by "
                "the river): with 9+ outs a bet makes money even if he never folds.", f"{CLARKE} §4.1 equity")
        return adv
    if outs >= 4:
        f(1, f"~{outs:g} outs if called")
    elif outs <= 2 and not (bdfd or bdsd):
        f(-1, "little equity if called")
    fe = sp.fold_equity
    f(1 if fe >= 0.5 else (0 if fe >= 0.4 else (-1 if fe >= 0.3 else -2)), f"fold equity ~{fe * 100:.0f}%")
    if sdv == "none":
        f(1, "no showdown value to protect")
    f(1 if sp.n_opp == 1 else (-1 if sp.n_opp == 2 else -2), "heads-up" if sp.n_opp == 1 else f"{sp.n_opp} opponents")
    if bdfd or bdsd:
        f(1, "backdoor draws for the turn")
    f(1 if sp.ip else -1, "in position" if sp.ip else "out of position")
    if "maniac" in sp.types and outs < 4:
        f(-1, "an aggro fish raises c-bets")

    if g == "soaking" and outs < 4:
        score = min(score, 1)
    if score >= 2:
        frac, why = cbet_size(sp, False)
        adv = bet(sp, frac, "C-BET")
        adv.why(f"Light c-bet. For: {', '.join(pros)}." + (f" Against: {', '.join(cons)}." if cons else ""),
                f"{CLARKE} §4.1 Fig 19 light c-bet factors")
        adv.why(f"Size: {why}.", f"{CLARKE} §4.2")
        if r.draw_label:
            adv.why(f"Plus you have {r.draw_label}: a semibluff.", f"{CLARKE} §4.1 equity")
        adv.plan = "Called: barrel good turn cards (overcards, your draws), otherwise give up."
        return adv
    adv = Advice("check", headline="CHECK (give up)" if sdv == "none" else "CHECK")
    adv.why(f"Don't c-bet. Against: {', '.join(cons) or 'not enough going for it'}." +
            (f" For: {', '.join(pros)}." if pros else ""), f"{CLARKE} §4.1 Fig 19 light c-bet factors")
    if g == "soaking":
        adv.why("On a soaking-wet board almost never c-bet without good equity.", f"{CLARKE} §4.1")
    adv.plan = "If he checks the turn too, a delayed c-bet can work (§12.3)."
    return adv


def _turn_scare(sp: Spot) -> tuple[bool, str]:
    """Does the turn card improve the raiser's range / look scary? (Clarke §12.1)"""
    board = sp.hand.board
    flop_high = max(rank(c) for c in board[:3])
    t = board[3]
    if rank(t) > flop_high and rank(t) >= 12:
        return True, "the turn overcard hits the preflop raiser's range"
    flop_suits = [suit(c) for c in board[:3]]
    if flop_suits.count(suit(t)) == 2:
        return True, "the turn completes the flush draw"
    return False, ""


def _barrel(sp: Spot) -> Advice:
    r = sp.read
    if r.tier >= STRONG:
        adv = bet(sp, _value_size(sp, 0.7), "BET")
        return adv.why(f"{r.describe()}: keep betting for value; bet the turn rather than wait for the river — "
                       "draws still call now.", f"{CLARKE} §5.5 thick value / §5.3 the exponential mistake")
    scare, scare_why = _turn_scare(sp)
    outs = r.effective_outs
    score, pros, cons = 0, [], []

    def f(points, text):
        nonlocal score
        score += points
        if points:
            (pros if points > 0 else cons).append(text)

    if sp.all_fish:
        if not scare or sp.any_caller:
            if r.tier == MEDIUM:
                return Advice("check", headline="CHECK (pot control)").why(
                    f"{r.describe()}: check vs the fish and get to showdown.", f"{CLARKE} §12.1")
            adv = Advice("check", headline="CHECK (give up)")
            return adv.why("Vs fish, bet the turn for value only — don't bluff a non-scary turn.",
                           f"{CLARKE} §12.1 / §13 'don't bluff fish on non-board-changing turns'")
        if outs < 4:
            return Advice("check", headline="CHECK (give up)").why(
                "Even on a scary turn, vs a fish only semibluff with a real draw.", f"{CLARKE} §12.1")
        adv = bet(sp, 0.7, "BET (semibluff)")
        return adv.why(f"{scare_why} and you have {r.draw_label}: a timid fish can fold here, and you can hit.",
                       f"{CLARKE} §12.1 Fig 73")

    if scare:
        f(1, scare_why)
    if outs >= 8:
        f(2, f"{r.draw_label}")
    elif outs >= 4:
        f(1, f"{r.draw_label}")
    else:
        f(-1, "no draw")
    if sp.tex.wet:
        f(1, "missed draws give river fold equity")
    vt = sp.types[0] if sp.n_opp == 1 else "multi"
    if vt in ("tag", "nit", "unknown"):
        f(1, "a fit-or-fold reg")
    elif vt == "lag":
        f(-1, "a warring reg")
    if sp.n_opp > 1:
        f(-2, "multiway")
    if r.tier >= WEAK and r.tier <= MEDIUM:
        f(-2, "you have showdown value")
    else:
        f(1, "no showdown value")
    if score >= 3:
        adv = bet(sp, 0.7, "BET (double barrel)")
        adv.why(f"Double barrel. For: {', '.join(pros)}." + (f" Against: {', '.join(cons)}." if cons else ""),
                f"{CLARKE} §12.1 Fig 73")
        adv.why("Size 2/3-3/4 pot.", f"{CLARKE} §12.1")
        adv.plan = "River: keep bluffing only if the card helps your story and you have no showdown value."
        return adv
    if r.tier == MEDIUM:
        adv = Advice("check", headline="CHECK (pot control)")
        return adv.why(f"{r.describe()} has showdown value: don't turn it into a bluff.", f"{CLARKE} §12.1 SDV")
    adv = Advice("check", headline="CHECK (give up)")
    return adv.why(f"Not a good barrel. Against: {', '.join(cons)}." + (f" For: {', '.join(pros)}." if pros else ""),
                   f"{CLARKE} §12.1 Fig 73")


def _delayed_cbet(sp: Spot) -> Advice:
    r = sp.read
    if r.tier >= STRONG:
        adv = bet(sp, _value_size(sp, 0.66), "BET")
        return adv.why(f"{r.describe()}: bet for value now.", f"{CLARKE} §5.1")
    villain_checked = any(a.kind == "check" and a.seat != sp.hero for a in sp.hand.street_actions(TURN))
    scare, scare_why = _turn_scare(sp)
    if (sp.n_opp == 1 and r.tier <= WEAK and not sp.any_caller and (villain_checked or sp.ip)
            and (r.effective_outs >= 4 or scare)):
        adv = bet(sp, 0.55, "BET (delayed c-bet)")
        adv.why("He checked twice: his range is capped. A delayed c-bet with equity and no showdown value "
                "takes it down often." + (f" Also, {scare_why}." if scare else ""), f"{CLARKE} §12.3")
        return adv
    if r.tier == MEDIUM:
        return Advice("check", headline="CHECK").why(f"{r.describe()}: showdown value, keep the pot small.",
                                                     f"{CLARKE} §12.3 (don't delay-bet hands that win at showdown)")
    return Advice("check", headline="CHECK").why("No equity and no reason to bluff now.", f"{CLARKE} §12.3")


def _probe(sp: Spot):
    """Turn probe after the preflop raiser checked back the flop (Clarke §12.4)."""
    r = sp.read
    if sp.ip or sp.n_opp != 1:
        return None
    pfa_type = sp.hand.seats[sp.pfa].ptype if sp.pfa is not None else "unknown"
    turn = sp.hand.board[3]
    flop_tex = texture(sp.hand.board[:3])
    air_weighted = flop_tex.grade_rank >= 2 or pfa_type in ("fish", "nit", "whale")
    if r.tier >= STRONG:
        adv = bet(sp, _value_size(sp, 0.66), "BET (probe)")
        return adv.why(f"{r.describe()}: the raiser checked back the flop — lead for value, he may not bet again.",
                       f"{CLARKE} §12.4")
    if rank(turn) == 14:
        return Advice("check", headline="CHECK").why(
            "An ace improves his check-back range: check your whole range here.", f"{CLARKE} §12.4")
    if r.tier == MEDIUM:
        return None
    if air_weighted and (r.effective_outs >= 4 or r.tier == AIR) and pfa_type not in ("station", "maniac"):
        adv = bet(sp, 0.6, "BET (probe)")
        adv.why("The preflop raiser checked back the flop: on this board/opponent his check-back range is mostly "
                "air. Probe the turn.", f"{CLARKE} §12.4 Fig 75")
        adv.plan = "Called: keep firing blank rivers, give up when his draw completes."
        return adv
    return None


def _not_aggressor(sp: Spot) -> Advice:
    hand, r = sp.hand, sp.read
    draw8 = r.effective_outs >= 8 and sp.street < RIVER
    if r.tier >= STRONG:
        if r.tier == MONSTER and not sp.tex.wet and not sp.ip and sp.pfa not in (None, sp.hero) \
                and sp.street == FLOP:
            adv = Advice("check", headline="CHECK (plan: check-raise)")
            return adv.why(f"{r.describe()} on a dry board, out of position vs the preflop raiser: check to "
                           "the raiser and raise his c-bet.", f"{CLARKE} §5.1 procedural check / {SM}")
        frac = 0.5 if sp.limped else 0.66
        adv = bet(sp, _value_size(sp, frac), "BET")
        return adv.why(f"{r.describe()}: bet for value and protection.", f"{CLARKE} §5.1-5.3")
    if draw8 and passive_fish_all(sp):
        adv = Advice("check", headline="CHECK (free card)")
        return adv.why(f"{r.draw_label}: a fish rarely folds, so a semibluff has only one way to win. "
                       "Take the free card and bet big when you hit.", f"{CLARKE} §12.1 / {VOSTI} ch.17")
    if draw8:
        adv = bet(sp, 0.6, "BET (semibluff)")
        return adv.why(f"{r.draw_label}: bet as a semibluff (two ways to win).", f"{CLARKE} §4.1 equity")
    if sp.limped and r.label.startswith("top pair") and sp.n_opp == 1:
        adv = bet(sp, 0.5, "BET")
        return adv.why("Top pair with a weak kicker in a limped pot is worth one bet at most.",
                       f"{VOSTI} ch.15 Limped pots")
    pfa_checked = any(a.seat == sp.pfa and a.kind == "check" for a in hand.street_actions(sp.street))
    if sp.ip and sp.n_opp == 1 and r.tier <= WEAK and not sp.any_caller and (pfa_checked or sp.limped):
        adv = bet(sp, 0.5, "BET (stab)")
        return adv.why("Your opponent checked and showed weakness: a half-pot stab wins often heads-up.",
                       f"{CLARKE} §12.4 / {VOSTI} ch.23")
    if not sp.ip and sp.pfa not in (None, sp.hero):
        adv = Advice("check", headline="CHECK (to the raiser)")
        return adv.why("Out of position as the caller: check to the preflop raiser and react.",
                       f"{CLARKE} §5.1 procedural check")
    adv = Advice("check", headline="CHECK")
    if sp.limped and r.tier <= WEAK:
        adv.why("Don't bluff into limped pots, especially multiway.", f"{VOSTI} ch.15 Limped pots")
    elif r.tier == MEDIUM:
        adv.why(f"{r.describe()}: keep the pot small.", f"{CLARKE} Fig 21 stable SDV")
    else:
        adv.why("Nothing worth betting.")
    return adv


def passive_fish_all(sp: Spot) -> bool:
    return bool(sp.types) and all(passive_fish(t) for t in sp.types)


def _river_no_bet(sp: Spot, barrel_spot: bool) -> Advice:
    r = sp.read
    veq = sp.value_eq
    aggro = sp.n_opp == 1 and sp.types[0] in ("lag", "maniac")
    if r.tier >= MEDIUM and veq >= 0.5:
        thick = veq >= 0.65
        if not sp.ip and aggro and not barrel_spot and r.tier < MONSTER:
            adv = Advice("check", headline="CHECK (plan: call)")
            return adv.why(f"Vs an aggressive player his betting range is weaker than his calling range: "
                           "check and call.", f"{CLARKE} §5.4 OOP river lines")
        if sp.any_caller or sp.all_fish:
            frac = 0.85 if thick else 0.6
        else:
            frac = 0.66 if thick else 0.45
        adv = bet(sp, frac, "VALUE BET" if thick else "THIN VALUE BET")
        adv.why(f"{veq * 100:.0f}% vs the hands that call: a value bet needs >50% against the calling range.",
                f"{CLARKE} §5.1-5.5 value betting")
        if sp.any_caller or sp.all_fish:
            adv.why("Fish ranges are inelastic: bet bigger for value.", f"{CLARKE} §5.6 elasticity")
        elif not thick:
            adv.why("Thin value: smaller size so worse hands can call.", f"{CLARKE} §5.5-5.6")
        return adv
    if r.tier <= WEAK and r.value[0] == 0 and barrel_spot and sp.n_opp == 1:
        vt = sp.types[0]
        scary, blocker = _river_story(sp)
        good_type = vt in ("tag", "nit", "unknown", "fish")
        if good_type and scary and (blocker or vt == "fish"):
            adv = bet(sp, 0.7, "BET (triple-barrel bluff)")
            adv.why(f"Triple barrel: {scary}; no showdown value; {_vs_word(vt)}"
                    + (f"; {blocker}." if blocker else "."), f"{CLARKE} §12.2 Fig 74")
            return adv
    adv = Advice("check", headline="CHECK")
    if r.tier >= WEAK:
        adv.why(f"{r.describe()} has some showdown value; betting only gets called by better.",
                f"{CLARKE} §5.2 relative hand strength")
    else:
        adv.why("You have nothing and the river doesn't help your story: give up.", f"{CLARKE} §12.2")
    return adv


def _vs_word(t: str) -> str:
    return {"fish": "a timid fish folds to scary cards", "nit": "a nit folds a lot"}.get(t, "a fit-or-fold reg")


def _river_story(sp: Spot) -> tuple[str, str]:
    """(why the river is scary, which blocker hero holds) — Clarke §12.2."""
    board, hole = sp.hand.board, sp.hand.hole
    river = board[4]
    scary = ""
    prev_high = max(rank(c) for c in board[:4])
    if rank(river) > prev_high and rank(river) >= 12:
        scary = "an overcard on the river"
    suits = [suit(c) for c in board]
    if suits.count(suit(river)) == 3 and [suit(c) for c in board[:4]].count(suit(river)) == 2:
        scary = "the flush came in"
    tex = sp.tex
    if tex.four_straight and not texture(board[:4]).four_straight:
        scary = "the straight came in"
    blocker = ""
    if scary == "the flush came in" and any(suit(c) == suit(river) for c in hole):
        blocker = "you hold a card of the flush suit (blocks his flushes)"
    elif scary == "an overcard on the river" and any(rank(c) == rank(river) for c in hole):
        blocker = "you block the top pair he would call with"
    elif any(rank(c) == 14 for c in hole) and scary:
        blocker = "your ace blocks his best hands"
    return scary, blocker


# --------------------------------------------------------------------------------- facing a bet
def _facing_bet(sp: Spot) -> Advice:
    hand, r = sp.hand, sp.read
    need = sp.to_call / (sp.pot + sp.to_call)
    hero_seat = hand.seats[sp.hero]
    bettor = hand.aggressor(sp.street)
    btype = hand.seats[bettor].ptype if bettor is not None else "unknown"
    hero_was_aggr = any(a.seat == sp.hero and a.kind in ("bet", "raise") for a in hand.street_actions(sp.street))
    all_in_call = sp.to_call >= hero_seat.stack * 0.95 or all(hand.seats[v].all_in for v in sp.villains)
    draw_hand = r.tier <= WEAK and r.outs and sp.street < RIVER
    bet_frac = sp.to_call / max(sp.pot - sp.to_call, 1e-9)
    donk = (sp.pfa == sp.hero and bettor is not None and bettor != sp.hero and not hero_was_aggr
            and sp.street == FLOP)
    deep_oop = sp.eff / sp.bb >= 200 and not sp.ip

    if draw_hand and not all_in_call:
        eq = r.effective_outs / sp.unseen
        eq_label = f"next-card hit {eq * 100:.0f}% ({r.effective_outs:g} effective outs)"
    else:
        eq = sp.equity
        real = 1.0
        notes = []
        if sp.street < RIVER and not all_in_call:
            if not sp.ip:
                real *= 0.85
                notes.append("out of position")
            if r.tier <= WEAK and len(r.outs) <= 2:
                real *= 0.7
                notes.append("vulnerable, few outs when behind")
        if donk:
            real *= 1.1
            notes.append("a donk bet is usually weaker than a c-bet")
        if sp.n_opp >= 2 and bettor is not None and not donk and sp.pfa != bettor:
            real *= 0.9
            notes.append("a multiway lead deserves credit")
        eq = min(1.0, eq * real)
        eq_label = f"{eq * 100:.0f}% vs estimated range"
        if notes:
            eq_label += f" (raw {sp.equity * 100:.0f}%, adjusted: {', '.join(notes)})"

    # ---- donk bets, Clarke §8.4
    if donk and sp.n_opp == 1:
        adv = _vs_donk(sp, btype, bet_frac)
        if adv:
            return adv

    # ---- raises
    if r.tier == MONSTER:
        slow = (sp.ip and sp.tex.grade_rank <= 1 and btype in ("tag", "nit", "unknown") and sp.street == FLOP
                and not hero_was_aggr)
        if btype in ("lag", "maniac") and sp.street < RIVER and sp.tex.grade_rank <= 1:
            slow = True
        if slow:
            adv = Advice("call", hand.current_bet, f"CALL {fmt(sp.to_call)} (slowplay)")
            adv.why(f"{r.describe()} on a dry board: call. It protects your calling range, keeps his bluffs in, "
                    "and position lets you grow the pot later.", f"{CLARKE} §8.1 slowplaying sets")
            return adv
        adv = bet(sp, 0, "RAISE to")
        adv.why(f"{r.describe()}: raise for value — many turn cards kill your action.", f"{CLARKE} §8.1")
        if passive_fish(btype):
            adv.why("Vs a passive fish, play big hands fast.", f"{CLARKE} §8.1")
        return adv
    if r.tier >= STRONG and sp.spr <= 3:
        s = hero_seat
        adv = Advice("allin", s.stack + s.street_bet, f"ALL-IN ({fmt(s.stack + s.street_bet)})")
        return adv.why(f"Low SPR ({sp.spr:.1f}) with {r.describe()}: you are committed, get it in.",
                       f"{CLARKE} §13.2 / §14.4 / {SM}")
    if (r.effective_outs >= 12 and sp.street == FLOP and not hero_was_aggr and sp.n_opp == 1
            and (not sp.limped or r.effective_outs >= 15)):
        adv = bet(sp, 0, "RAISE to")
        adv.why(f"{r.draw_label}: very high equity draw — raise; you are often a favourite and happy to get it in.",
                f"{CLARKE} §8.2 Fig 43")
        return adv
    if (sp.street == FLOP and not hero_was_aggr and sp.n_opp == 1 and draw_hand and 4 <= r.effective_outs <= 5
            and btype in ("tag", "nit", "unknown") and not deep_oop and need > 0.2):
        bdfd, _ = backdoors(hand.hole, hand.board)
        if bdfd:
            adv = bet(sp, 0, "RAISE to (bluff)")
            adv.why(f"Weak draw ({r.draw_label}) plus a backdoor flush draw: too weak to call, but a good raise vs a "
                    "reg who folds — raise/fold.", f"{CLARKE} §8.2 Fig 43")
            return adv
    if (r.tier == STRONG and not r.one_pair and passive_fish(btype) and not hero_was_aggr and sp.street < RIVER):
        adv = bet(sp, 0, "RAISE to")
        return adv.why(f"{r.describe()} vs a passive fish: he calls raises with worse — raise for value.",
                       f"{CLARKE} §8.1 / {VOSTI} ch.17")
    if (r.tier == STRONG and sp.street == FLOP and not hero_was_aggr and sp.tex.grade_rank >= 3
            and sp.value_eq >= 0.55 and not (r.one_pair and is_fish(btype)) and not deep_oop):
        adv = bet(sp, 0, "RAISE to")
        return adv.why(f"{r.describe()} on a {sp.tex.grade.replace('_', '-')} board, ahead of the range that "
                       "continues: raise — value is urgent here.", f"{CLARKE} §8.2 Fig 44")

    # ---- getting raised / deep
    if hero_was_aggr and r.one_pair and sp.street >= TURN and btype in ("tag", "nit", "unknown"):
        adv = Advice("fold", headline="FOLD")
        adv.why("You bet one pair and got raised on the turn/river by a solid player: let it go. "
                "Low-stakes regs bluff-raise here much less than they should.", f"{VOSTI} ch.8 / {CLARKE} §7.1 Q4")
        return adv
    if sp.eff / sp.bb >= 200 and r.one_pair and sp.to_call >= 0.7 * (sp.pot - hand.current_bet) and sp.street >= TURN:
        adv = Advice("fold", headline="FOLD")
        return adv.why("Deep stacked and facing big action with one pair: you're usually beat.",
                       f"{CLARKE} §14.3 / {VOSTI} ch.30")

    # ---- river bluff-catching, Clarke §7.1
    if sp.street == RIVER and r.tier <= MEDIUM:
        adv = _bluff_catch(sp, bettor, btype, need, eq, bet_frac)
        if adv:
            return adv

    if eq >= need:
        adv = Advice("call", hand.current_bet, f"CALL {fmt(sp.to_call)}")
        adv.why(f"You need {need * 100:.0f}% to call ({fmt(sp.to_call)} to win {fmt(sp.pot)}); "
                f"you have {eq_label}.", f"{CLARKE} §7.1 required equity / Fig 41")
        if sp.street == RIVER and r.tier <= MEDIUM:
            adv.why("A river bluff-catch: the price makes it profitable even if you're often beat.",
                    f"{CLARKE} §7.1")
        if draw_hand and r.dirty_outs:
            adv.why(f"{len(r.dirty_outs)} of your outs may not win (they also help better hands).",
                    f"{VOSTI} ch.14 'outs to the nuts'")
        return adv
    if draw_hand and not all_in_call:
        behind = hand.seats[bettor].stack if bettor is not None else 0
        share = 1 / 3 if passive_fish(btype) else (1 / 4 if btype == "maniac" else 1 / 6)
        implied = behind * share
        rre = sp.to_call / (sp.to_call + sp.pot + implied)
        if r.effective_outs >= 4 and eq >= rre:
            adv = Advice("call", hand.current_bet, f"CALL {fmt(sp.to_call)} (implied odds)")
            adv.why(f"Pot odds alone aren't enough ({eq_label}, need {need * 100:.0f}%), but counting what you win "
                    f"when you hit (~{fmt(implied)}) you need only {rre * 100:.0f}%.",
                    f"{CLARKE} §8.2 required realisable equity")
            if not passive_fish(btype):
                adv.why("Regs pay off less: don't overestimate implied odds.", f"{CLARKE} §8.2 / {VOSTI} ch.25")
            return adv
    adv = Advice("fold", headline="FOLD")
    adv.why(f"You need {need * 100:.0f}% to call but have {eq_label}.", f"{CLARKE} §7.1 / §8.1 Fig 41")
    if draw_hand:
        adv.why("Not enough implied odds to chase.", f"{CLARKE} §8.2")
    return adv


def _vs_donk(sp: Spot, btype: str, bet_frac: float):
    r = sp.read
    hand = sp.hand
    if btype == "maniac":
        if r.tier >= MEDIUM:
            adv = Advice("call", hand.current_bet, f"CALL {fmt(sp.to_call)}")
            return adv.why("Vs an aggro fish's donk: call with showdown value and slowplay big hands — he keeps "
                           "betting for you.", f"{CLARKE} §8.4")
        return None
    min_donk = bet_frac <= 0.35
    if is_fish(btype) and min_donk:
        would_bet = r.tier >= STRONG or r.effective_outs >= 8 or (
            sp.tex.grade_rank <= 1 and r.tier != MEDIUM)
        hopeless = r.tier == AIR and r.effective_outs < 4 and sp.outs_for_betting() < 4
        if r.tier >= MEDIUM and r.tier < STRONG and passive_fish(btype):
            would_bet = r.label.startswith("top pair") or r.label == "overpair"
        if would_bet and not hopeless:
            adv = bet(sp, 0, "RAISE to")
            return adv.why("Min-donk rule: vs a fish's tiny donk bet, raise every hand you would have c-bet.",
                           f"{CLARKE} §8.4 min-donk rule")
        if not hopeless:
            adv = Advice("call", hand.current_bet, f"CALL {fmt(sp.to_call)}")
            return adv.why("Min-donk rule: call the hands you would have checked back — the price is tiny.",
                           f"{CLARKE} §8.4 min-donk rule")
        return None
    if passive_fish(btype) and r.tier >= STRONG and r.tier < MONSTER:
        adv = bet(sp, 0, "RAISE to")
        return adv.why(f"{r.describe()} vs a passive fish's donk: his range is capped and he calls with worse — "
                       "raise for value.", f"{CLARKE} §8.4 donk ranges are capped")
    return None


def _bluff_catch(sp: Spot, bettor, btype: str, need: float, eq: float, bet_frac: float):
    hand, r = sp.hand, sp.read
    if bettor is None:
        return None
    # Q2: can he have air? A passive fish's big river bet is rarely a bluff.
    if sp.air is not None and sp.air < 0.1 and passive_fish(btype):
        adv = Advice("fold", headline="FOLD")
        return adv.why(f"Only ~{sp.air * 100:.0f}% of his range is weak: a passive fish's river bet has no air. "
                       "Quick fold.", f"{CLARKE} §7.1 Q2")
    # Q3: does his line make sense for value? Checked the turn, then a big river bet from an aggressive player.
    checked_turn = any(a.seat == bettor and a.kind == "check" for a in hand.street_actions(TURN))
    if checked_turn and btype in ("lag", "maniac") and bet_frac >= 0.9 and r.tier >= WEAK:
        adv = Advice("call", hand.current_bet, f"CALL {fmt(sp.to_call)}")
        return adv.why("He checked the turn and now bets big: an aggressive player bets his strong hands on the "
                       "turn, so the line makes little sense for value. Bluff-catch.", f"{CLARKE} §7.1 Q3")
    # Q4: low-stakes regs who barrel three streets are mostly value.
    barrels = sum(1 for st in (FLOP, TURN, RIVER) if any(
        a.seat == bettor and a.kind in ("bet", "raise") for a in hand.street_actions(st)))
    if barrels == 3 and btype in ("tag", "nit", "unknown") and eq < need + 0.15:
        adv = Advice("fold", headline="FOLD")
        return adv.why("Three streets of bets from a solid reg are mostly value at these stakes: fold your "
                       "bluff-catcher.", f"{CLARKE} §7.1 Q4 population reads")
    return None
