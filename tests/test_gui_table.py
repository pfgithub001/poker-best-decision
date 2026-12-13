import unittest

from poker_coach.advice import Advice
from poker_coach.gui_table import ACTION, BOARD, CARDS, HERO, IDLE, WINNER, TableState
from tests.helpers import new_hand


def labels(t):
    return {p: t.label(p) for p in t.phys}


class SeatMappingTest(unittest.TestCase):
    def test_six_players(self):
        t = TableState()
        t.btn = 3
        t.deal()
        self.assertEqual(labels(t), {3: "BTN", 4: "SB", 5: "BB", 0: "UTG", 1: "UTG+1", 2: "CO"})

    def test_disabled_seats_and_button_on_disabled_seat(self):
        t = TableState()
        t.toggle(2)
        t.toggle(4)
        t.btn = 2  # disabled: the button moves on to seat 3
        t.deal()
        self.assertEqual(t.btn, 3)
        self.assertEqual(labels(t), {3: "BTN", 5: "SB", 0: "BB", 1: "CO"})

    def test_heads_up(self):
        t = TableState()
        for i in (1, 2, 3, 4):
            t.toggle(i)
        t.btn = 0
        t.deal()
        self.assertEqual(labels(t), {0: "BTN", 5: "BB"})

    def test_needs_an_opponent(self):
        t = TableState()
        for i in range(1, 6):
            t.toggle(i)
        with self.assertRaises(ValueError):
            t.deal()


class HandFlowTest(unittest.TestCase):
    def test_raise_and_blinds_fold(self):
        t = TableState()
        t.btn = 1  # you are CO
        t.deal()
        self.assertEqual(t.label(HERO), "CO")
        t.set_hole("ahkd")
        t.villain_action("f")  # UTG
        t.villain_action("f")  # UTG+1
        self.assertTrue(t.hero_to_act())
        adv = t.hero_auto()
        self.assertIn(adv.action, ("raise", "bet"))
        t.villain_action("f")  # BTN
        t.villain_action("f")  # SB
        t.villain_action("f")  # BB
        self.assertEqual(t.phase, IDLE)
        self.assertEqual(t.seats[HERO].stack, 101.5)
        self.assertEqual(t.btn, 2)

    def test_fold_and_follow_then_click_winner(self):
        t = TableState()
        t.btn = 3  # you are UTG
        t.deal()
        t.set_hole("7c2d")
        t.hero_auto()
        self.assertTrue(t.seats[HERO].stack == 100 and t.hand.seats[t.hand.hero].folded)
        for a in ("f", "c", "3", "f", "c", "c"):  # UTG+1 CO BTN SB BB CO
            t.villain_action(a)
        for street in range(3):  # board is skipped once you folded
            self.assertEqual(t.phase, ACTION)
            for _ in range(3):  # BB, CO, BTN
                t.villain_action("x")
        self.assertEqual(t.phase, WINNER)
        with self.assertRaises(ValueError):
            t.award([4])  # SB folded
        t.award([2])
        self.assertEqual(t.seats[2].stack, 97 + 9.5)
        self.assertEqual(t.seats[5].stack, 97)
        self.assertEqual(t.phase, IDLE)

    def test_board_and_split(self):
        t = TableState()
        for i in (2, 3, 4):
            t.toggle(i)
        t.btn = 5  # 3 players: BTN 5, SB 0 (you), BB 1
        t.deal()
        t.set_hole("ahad")
        t.villain_action("f")  # BTN
        t.hero_auto()
        t.villain_action("c")
        self.assertEqual(t.phase, BOARD)
        with self.assertRaises(ValueError):
            t.deal_street("ah2c3d")  # card in your hand
        t.deal_street("kd7h2c")
        self.assertEqual(t.hand.street, 1)
        self.assertEqual(len(t.hand.board), 3)


class UndoTest(unittest.TestCase):
    def test_undo_walks_back_and_skips_your_moves(self):
        t = TableState()
        t.btn = 1
        t.deal()
        t.set_hole("ahkd")
        t.villain_action("f")
        t.villain_action("f")
        t.hero_auto()
        t.villain_action("c")  # BTN
        t.undo()  # BTN's call
        self.assertEqual(t.label(t.to_act()), "BTN")
        t.undo()  # your raise is skipped too, back before UTG+1's fold
        self.assertEqual(t.label(t.to_act()), "UTG+1")
        t.undo()
        t.undo()  # cards
        self.assertEqual(t.phase, CARDS)
        t.undo()  # the deal
        self.assertEqual(t.phase, IDLE)
        self.assertIsNone(t.hand)
        self.assertFalse(t.undo())

    def test_undo_award(self):
        t = TableState()
        t.btn = 1
        t.deal()
        t.set_hole("ahkd")
        for a in ("f", "f"):
            t.villain_action(a)
        t.hero_auto()
        for a in ("f", "f", "f"):
            t.villain_action(a)
        self.assertEqual(t.seats[HERO].stack, 101.5)
        t.undo()
        self.assertEqual(t.phase, ACTION)
        self.assertEqual(t.seats[HERO].stack, 100)
        self.assertEqual(t.btn, 1)


class LegalMoveTest(unittest.TestCase):
    def test_advice_is_made_legal(self):
        h = new_hand(6, "BB", "7c2d")
        for i in range(5):
            h.apply(i, "fold" if i < 4 else "call")
        # Facing no bet: call → check, fold → check
        self.assertEqual(TableState.legal_move(h, Advice("call")), ("check", None))
        self.assertEqual(TableState.legal_move(h, Advice("fold")), ("check", None))
        # A raise without a size uses the minimum
        self.assertEqual(TableState.legal_move(h, Advice("raise")), ("raise", 2))
        self.assertEqual(TableState.legal_move(h, Advice("bet", 4)), ("raise", 4))


if __name__ == "__main__":
    unittest.main()
