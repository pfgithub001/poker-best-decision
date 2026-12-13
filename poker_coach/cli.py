"""Interactive terminal coach."""

import copy
import os
import sys

from . import coach
from .advice import Advice
from .cards import cards_str, parse_cards
from .evaluator import evaluate, category_name
from .game import Hand, PLAYER_TYPES, RIVER, STREET_NAMES, fmt
from .ranges import TABLES
from .table import Table

HELP = """
Actions (amounts are chips; '3bb' also works):
  f  fold     x  check     c  call     a  all-in
  6   bet 6 (no bet yet)   18  raise TO 18 (total for this street)
Commands at any prompt:
  undo / u        take back the last action or board card entry
  type CO fish    set an opponent type: tag, lag, nit, fish, station, maniac, whale, unknown
  help / ?        this help
  quit / q        exit
Cards: Ah Kd, ahkd, 10h 9h, tc9c ... (any case; suits c d h s)

Notes: side pots are not modeled; equity is a Monte Carlo estimate (±1-2%) against
ranges guessed from each player's position, type and actions — it is a teaching aid.
"""

COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def c(text, code):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def parse_amount(raw: str, bb: float) -> float:
    """Chips, or big blinds with a 'bb' suffix ('3bb')."""
    raw = raw.lower().replace(",", ".").strip()
    mult = 1.0
    if raw.endswith("bb"):
        raw, mult = raw[:-2], bb
    x = float(raw) * mult
    if x <= 0:
        raise ValueError("Amount must be positive.")
    return x


ACTION_WORDS = {"f": "fold", "fold": "fold", "x": "check", "k": "check", "check": "check",
                "c": "call", "call": "call", "b": "bet", "bet": "bet", "r": "raise", "raise": "raise",
                "a": "allin", "allin": "allin", "all-in": "allin", "shove": "allin"}


def parse_action(raw: str, hand: Hand):
    """'f', 'x', 'c', 'a', 'r 18', '18' or '3bb' → (kind, amount); a bare amount bets or raises to it."""
    parts = raw.lower().split()
    if not parts:
        raise ValueError("Enter an action (help for syntax).")
    word = parts[0]
    amount = parse_amount(parts[1], hand.bb) if len(parts) > 1 else None
    if word not in ACTION_WORDS:
        try:
            return ("bet" if hand.current_bet == 0 else "raise"), parse_amount(word, hand.bb)
        except ValueError:
            raise ValueError(f"Unknown action '{word}' (help for syntax).")
    return ACTION_WORDS[word], amount


class Undo(Exception):
    pass


class Quit(Exception):
    pass


class Session:
    def __init__(self, inp=input, out=print):
        self.input = inp
        self.print = out
        self.hand: Hand | None = None
        self.table: Table | None = None
        self.history: list[Hand] = []

    # ------------------------------------------------------------------ prompting
    def ask(self, prompt: str, default: str | None = None) -> str:
        suffix = f" [{default}]" if default not in (None, "") else ""
        while True:
            try:
                raw = self.input(c(f"{prompt}{suffix}: ", "1")).strip()
            except EOFError:
                raise Quit
            low = raw.lower()
            if low in ("q", "quit", "exit"):
                raise Quit
            if low in ("?", "help", "h"):
                self.print(HELP)
                continue
            if low in ("u", "undo"):
                raise Undo
            if low.startswith("type ") and self.hand:
                self._set_type(raw)
                continue
            return raw if raw else (default or "")

    def _set_type(self, raw: str):
        parts = raw.split()
        if len(parts) != 3 or parts[2].lower() not in PLAYER_TYPES:
            self.print(f"Usage: type <seat> <{'|'.join(PLAYER_TYPES)}>")
            return
        for s in self.hand.seats:
            if s.label.lower() == parts[1].lower() and not s.is_hero:
                s.ptype = parts[2].lower()
                self.print(f"{s.label} is now {s.ptype.upper()}.")
                return
        self.print(f"No opponent seat called {parts[1]}.")

    def ask_choice(self, prompt, fn, default=None):
        while True:
            raw = self.ask(prompt, default)
            try:
                return fn(raw)
            except ValueError as e:
                self.print(c(f"  {e}", "31"))

    # ------------------------------------------------------------------ session
    def run(self):
        self.print(c("\n♠ ♥ NLHE Coach ♦ ♣", "1;36") + " — tight, solid and aggressive, by the book.")
        self.print("Type 'help' at any prompt for commands.\n")
        try:
            self.setup()
            while True:
                self.play_hand()
                again = self.ask("\nNext hand? (Enter = yes, q = quit)", "")
                if again.lower() in ("n", "no"):
                    break
                self.table.rotate()
                self.between_hands()
        except Quit:
            pass
        self.print("Good luck at the tables!")

    def setup(self):
        def players(raw):
            n = int(raw)
            if not 2 <= n <= 9:
                raise ValueError("Between 2 and 9 players.")
            return n

        def blinds(raw):
            parts = raw.replace(" ", "").split("/")
            if len(parts) != 2:
                raise ValueError("Write the blinds as small/big, e.g. 0.5/1 or 1/2.")
            sb, bb = float(parts[0]), float(parts[1])
            if not 0 < sb <= bb:
                raise ValueError("Small blind must be positive and not bigger than the big blind.")
            return sb, bb

        while True:
            try:
                self.n = self.ask_choice("Number of players at the table (2-9)", players, "6")
                self.sb, self.bb = self.ask_choice("Blinds (small/big)", blinds, "0.5/1")
                self.default_stack = self.ask_choice(
                    "Default stack in chips", lambda r: self._amount(r), fmt(100 * self.bb))
                return
            except Undo:
                continue

    def _amount(self, raw: str) -> float:
        return parse_amount(raw, self.bb)

    # ------------------------------------------------------------------ one hand
    def play_hand(self):
        t = self.table
        labels = [l for l, _ in TABLES[self.n]]
        default = t.hero_label if t else labels[-3 if self.n > 2 else 0]
        hero_stack = t.player(t.hero_label).stack if t else self.default_stack
        self.hand = None
        self.history = []
        while True:
            try:
                menu = "  ".join(f"{i + 1}) {l}" for i, l in enumerate(labels))
                self.print(c(f"\n=== New hand ({self.n} players, blinds {fmt(self.sb)}/{fmt(self.bb)}) ===", "1;36"))
                self.print(f"Positions in preflop order: {menu}")
                pos = self.ask_choice("Your position", lambda r: self._position(r, labels), default)
                stack = self.ask_choice("Your stack", self._amount, fmt(hero_stack))
                if not t:
                    stacks = self._ask_stacks(labels, pos)
                    types = self.ask_choice(
                        "Opponent types (Enter = unknown, or e.g. 'CO fish BB lag')",
                        lambda r: self._pairs(r, labels, self._ptype), "")
                hole = self.ask_choice("Your cards (e.g. AhKd or ahkd)", lambda r: parse_cards(r, 2))
                break
            except Undo:
                continue
        if t:
            t.seat_hero(pos)
        else:
            stacks[pos] = stack
            t = self.table = Table.new(self.n, pos, stacks, types, self.default_stack)
        t.player(pos).stack = stack
        self.hand = Hand.new(self.n, self.sb, self.bb, pos, hole, t.stacks(), t.types(), self.default_stack)
        self.print(f"\nYou are {c(pos, '1')} with {c(cards_str(hole), '1;33')}. "
                   f"Blinds posted: SB {fmt(self.sb)}, BB {fmt(self.bb)}.")
        winners = self.loop()
        for label in t.settle(self.hand, winners):
            self.print(c(f"  {label} is out of chips — assuming a rebuy for {fmt(self.default_stack)} "
                         "(you can change it before the next hand).", "33"))

    # ------------------------------------------------------------------ between hands
    def between_hands(self):
        """The button has moved: show the table and ask who joined, who left and any stack changes."""
        before = copy.deepcopy(self.table)
        while True:
            try:
                self.print(c(f"\nTable for the next hand: {self.table.describe()}", "36"))
                self.table = self.ask_choice("New players? (e.g. 'CO 200', Enter = none)",
                                             self._add_players, "")
                self.table = self.ask_choice("Anyone left? (e.g. 'UTG HJ', Enter = none)",
                                             self._remove_players, "")
                self.table = self.ask_choice("Stack/type changes? (e.g. 'BTN 250 SB fish', Enter = none)",
                                             self._change_players, "")
                break
            except Undo:
                self.table = copy.deepcopy(before)
        self.n = self.table.n
        if self.table.describe() != before.describe():
            self.print(c(f"Table now: {self.table.describe()}", "36"))

    def _table_pairs(self, raw):
        parts = raw.split()
        if len(parts) % 2:
            raise ValueError("Write pairs like 'CO 200' / 'BTN 250 SB fish'.")
        return [(parts[i], parts[i + 1]) for i in range(0, len(parts), 2)]

    def _add_players(self, raw) -> Table:
        t = copy.deepcopy(self.table)
        for label, stack in self._table_pairs(raw):
            t.add(label, self._amount(stack))
        return t

    def _remove_players(self, raw) -> Table:
        t = copy.deepcopy(self.table)
        if raw.split():
            t.remove(raw.split())
        return t

    def _change_players(self, raw) -> Table:
        t = copy.deepcopy(self.table)
        for label, value in self._table_pairs(raw):
            p = t.player(label)
            if value.lower() in PLAYER_TYPES:
                if p.is_hero:
                    raise ValueError("Types are for opponents.")
                p.ptype = value.lower()
            else:
                p.stack = self._amount(value)
        return t

    def ask_winner(self, guess: list[int]) -> list[int]:
        """Ask who took the pot. Positions are this hand's labels; 'me'/'you' is the hero."""
        h = self.hand

        def winners(raw):
            out = []
            for word in raw.split():
                if word.lower() in ("me", "you"):
                    i = h.hero
                else:
                    i = next((j for j, s in enumerate(h.seats) if s.label.lower() == word.lower()), None)
                    if i is None:
                        raise ValueError(f"No seat called {word}.")
                if h.seats[i].folded:
                    raise ValueError(f"{h.seats[i].name} folded this hand.")
                out.append(i)
            if not out:
                raise ValueError("Type the winner's position (several for a split pot).")
            return sorted(set(out))

        default = " ".join("you" if i == h.hero else h.seats[i].label for i in guess)
        while True:
            try:
                return self.ask_choice(f"Pot of {fmt(h.pot)} won by (position, 'you', several = split)",
                                       winners, default or None)
            except Undo:
                continue

    def ask_winner_folded(self) -> list[int]:
        """You folded: pick the winner by seat number, counted clockwise from you; 's' splits."""
        h = self.hand
        offs = {(j - h.hero) % h.n: j for j in h.in_hand()}
        menu = "  ".join(f"{o}) {h.seats[j].label}" for o, j in sorted(offs.items()))

        def seat(word):
            if word.isdigit():
                if int(word) not in offs:
                    raise ValueError(f"Choose one of: {menu}.")
                return offs[int(word)]
            i = next((j for j in offs.values() if h.seats[j].label.lower() == word.lower()), None)
            if i is None:
                raise ValueError(f"Choose one of: {menu} (or s to split).")
            return i

        def winners(raw):
            words = raw.split()
            if not words:
                raise ValueError(f"Type the winner's number ({menu}) or s to split.")
            if words[0].lower() == "s":
                return sorted({seat(w) for w in words[1:]} or offs.values())
            if len(words) > 1:
                raise ValueError("One winner, or 's' (optionally followed by numbers) for a split.")
            return [seat(words[0])]

        while True:
            try:
                return self.ask_choice(f"\nPot of {fmt(h.pot)} won by — {menu}  (s = split)", winners)
            except Undo:
                continue

    def _ask_stacks(self, labels, pos) -> dict:
        """Ask each opponent's stack clockwise from your left; undo steps back one seat."""
        k = labels.index(pos)
        seats = labels[k + 1:] + labels[:k]
        stacks = {}
        self.print(f"Opponent stacks (Enter = {fmt(self.default_stack)}):")
        i = 0
        while i < len(seats):
            try:
                stacks[seats[i]] = self.ask_choice(f"  {seats[i]} stack", self._amount, fmt(self.default_stack))
                i += 1
            except Undo:
                if i == 0:
                    raise
                i -= 1
        return stacks

    def _position(self, raw, labels):
        if raw.isdigit() and 1 <= int(raw) <= len(labels):
            return labels[int(raw) - 1]
        for l in labels:
            if l.lower() == raw.lower():
                return l
        raise ValueError(f"Choose one of: {', '.join(labels)} (or its number).")

    def _pairs(self, raw, labels, conv):
        out = {}
        parts = raw.split()
        if len(parts) % 2:
            raise ValueError("Write pairs like 'BTN 250 SB 80' / 'CO fish'.")
        for i in range(0, len(parts), 2):
            label = self._position(parts[i], labels)
            out[label] = conv(parts[i + 1])
        return out

    @staticmethod
    def _ptype(raw):
        if raw.lower() not in PLAYER_TYPES:
            raise ValueError(f"Types: {', '.join(PLAYER_TYPES)}.")
        return raw.lower()

    def snapshot(self):
        self.history.append(copy.deepcopy(self.hand))

    def undo(self):
        if not self.history:
            self.print("  Nothing to undo in this hand.")
            return
        self.hand = self.history.pop()
        self.print(c("  ↩ undone.", "33"))

    def loop(self) -> list[int]:
        """Play the hand out; returns the seats that won the pot."""
        while True:
            h = self.hand
            try:
                if h.hand_over():
                    winner = h.seats[h.in_hand()[0]]
                    self.print(c(f"\n{winner.name} win{'s' if not winner.is_hero else ''} the pot of {fmt(h.pot)}.", "1;32"))
                    return h.in_hand()
                if h.street_done():
                    if h.street == RIVER:
                        if h.seats[h.hero].folded:
                            return self.ask_winner_folded()
                        return self.ask_winner(self.showdown())
                    if not self.deal_next():
                        return self.ask_winner_folded() if h.seats[h.hero].folded else self.ask_winner([])
                    continue
                i = h.next_to_act()
                if i == h.hero:
                    self.hero_turn()
                else:
                    self.villain_turn(i)
            except Undo:
                self.undo()

    def deal_next(self) -> bool:
        h = self.hand
        count = 3 if h.street == 0 else 1
        name = STREET_NAMES[h.street + 1]
        closed = h.betting_closed()
        if h.seats[h.hero].folded:
            # You folded: the board doesn't matter any more, only the bets. No snapshot,
            # so undo goes back to the last action instead of this automatic step.
            if closed:
                return False
            h.next_street()
            self.print(c(f"--- {name.upper()} · pot {fmt(h.pot)} "
                         f"({fmt(h.pot / h.bb)}bb) · {len(h.in_hand())} players ---", "1;36"))
            return True
        extra = " (Enter to skip: no more betting)" if closed else ""
        raw = self.ask_choice(f"\n{name.capitalize()} card{'s' if count > 1 else ''}{extra}",
                              lambda r: [] if (closed and not r) else parse_cards(r, count, h.hole + h.board),
                              None)
        if not raw:
            self.print(f"Pot {fmt(h.pot)} goes to showdown.")
            return False
        self.snapshot()
        h.board.extend(raw)
        h.next_street()
        self.print(c(f"--- {name.upper()}: {cards_str(h.board)} · pot {fmt(h.pot)} "
                     f"({fmt(h.pot / h.bb)}bb) · {len(h.in_hand())} players ---", "1;36"))
        return True

    def describe_options(self, i):
        h = self.hand
        tc = h.to_call(i)
        if tc:
            return f"to call {fmt(tc)}: f / c / <raise to> / a"
        return "x / <bet> / a" if h.current_bet == 0 else "x / <raise to> / a"

    def parse_action(self, raw: str):
        return parse_action(raw, self.hand)

    def act(self, i, raw):
        kind, amount = self.parse_action(raw)
        before = copy.deepcopy(self.hand)
        self.hand.apply(i, kind, amount)
        self.history.append(before)
        return self.hand.actions[-1]

    def villain_turn(self, i):
        h = self.hand
        s = h.seats[i]
        tag = "" if s.ptype == "unknown" else f" {s.ptype.upper()}"
        while True:
            raw = self.ask(f"  {s.label}{tag} (stack {fmt(s.stack)}) — {self.describe_options(i)}")
            try:
                a = self.act(i, raw)
                self.print(f"    {s.label} {self._said(a, third_person=True)}")
                return
            except ValueError as e:
                self.print(c(f"  {e}", "31"))

    def hero_turn(self):
        h = self.hand
        self.print("")
        self.print(c(f"──── YOUR TURN · {STREET_NAMES[h.street].upper()} · "
                     f"{cards_str(h.hole)}{'  on  ' + cards_str(h.board) if h.board else ''} ────", "1;35"))
        adv = coach.advise(h)
        self.render(adv)
        while True:
            raw = self.ask(f"  You (stack {fmt(h.seats[h.hero].stack)}) — {self.describe_options(h.hero)}")
            try:
                a = self.act(h.hero, raw)
            except ValueError as e:
                self.print(c(f"  {e}", "31"))
                continue
            self.print(f"    You {self._said(a)}")
            self.coach_note(adv, a)
            if a.kind == "fold" and not h.hand_over():
                self.print(c("    You folded — keep entering the others' actions "
                             "so the stacks stay right.", "36"))
            return

    def render(self, adv: Advice):
        for k, v in adv.numbers:
            self.print(f"  {c(k + ':', '2'):<18} {v}")
        for story in adv.ranges:
            self.print(f"  {c('Range:', '2'):<18} {story}")
        self.print(c(f"  >>> {adv.headline}", "1;32"))
        for r in adv.reasons:
            self.print(f"    • {r}")
        if adv.plan:
            self.print(c(f"    Plan: {adv.plan}", "36"))

    def coach_note(self, adv: Advice, a):
        def norm(kind):
            return "aggressive" if kind in ("bet", "raise", "allin") else kind
        if adv.action == "allin" and a.all_in:
            return
        if norm(a.kind) != norm(adv.action):
            did = a.kind
            self.print(c(f"    Coach: the book play was '{adv.headline}', you chose to {did}. "
                         "Re-read the reasons above and compare at showdown.", "33"))
        elif adv.amount and a.kind in ("bet", "raise") and abs(a.to - adv.amount) > 0.35 * adv.amount:
            self.print(c(f"    Coach: right idea; the suggested size was {fmt(adv.amount)} (you made it {fmt(a.to)}).",
                         "33"))

    @staticmethod
    def _said(a, third_person=False):
        s = "s" if third_person else ""
        tail = " (all-in)" if a.all_in else ""
        if a.kind in ("bet", "raise"):
            return f"{a.kind}{s} to {fmt(a.to)}{tail}"
        if a.kind == "call":
            return f"call{s} {fmt(a.amount)}{tail}"
        return a.kind + s

    def showdown(self) -> list[int]:
        """Compare the hands that are shown; returns the seats with the best one."""
        h = self.hand
        self.print(c(f"\nShowdown — pot {fmt(h.pot)} — board {cards_str(h.board)}", "1;36"))
        best = None
        best_seats = []
        if not h.seats[h.hero].folded:
            hero_val = evaluate(h.hole + h.board)
            self.print(f"  You: {cards_str(h.hole)} → {category_name(hero_val)}")
            best = ("You", hero_val)
            best_seats = [h.hero]
        shown = False
        dead = h.hole + h.board
        for v in h.villains_in():
            s = h.seats[v]
            try:
                raw = self.ask_choice(f"  {s.label}'s cards (Enter = mucked/unknown)",
                                      lambda r: parse_cards(r, 2, dead) if r else [], "")
            except Undo:
                raw = []
            if not raw:
                continue
            dead = dead + raw
            shown = True
            val = evaluate(raw + h.board)
            self.print(f"  {s.label}: {cards_str(raw)} → {category_name(val)}")
            if best is None or val > best[1]:
                best = (s.label, val)
                best_seats = [v]
            elif val == best[1]:
                best = (best[0] + " & " + s.label, val)
                best_seats.append(v)
        if shown:
            self.print(c(f"  Best hand shown: {best[0]} ({category_name(best[1])})", "1;32"))
        return best_seats


def main():
    Session().run()
