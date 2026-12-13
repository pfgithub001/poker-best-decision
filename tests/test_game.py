import unittest

from poker_coach.game import FLOP
from tests.helpers import new_hand, play


class GameTest(unittest.TestCase):
    def test_preflop_order_and_blinds_6max(self):
        h = new_hand(6, "BTN", "AhKd")
        self.assertEqual(h.pot, 1.5)
        self.assertEqual([h.seats[i].label for i in h.to_act], ["UTG", "UTG+1", "CO", "BTN", "SB", "BB"])

    def test_heads_up_button_posts_small_blind_and_acts_last_postflop(self):
        h = new_hand(2, "BTN", "AhKd")
        self.assertEqual(h.seats[0].total, 0.5)
        play(h, [("BTN", "call"), ("BB", "check"), ("board", "2c7d9h")])
        self.assertEqual([h.seats[i].label for i in h.to_act], ["BB", "BTN"])

    def test_nine_handed_postflop_order(self):
        h = new_hand(9, "BTN", "AhKd")
        labels = [h.seats[i].label for i in h.postflop_order()]
        self.assertEqual(labels, ["SB", "BB", "UTG", "UTG+1", "UTG+2", "MP", "HJ", "CO", "BTN"])

    def test_raise_reopens_action(self):
        h = new_hand(6, "BTN", "AhKd")
        play(h, [("UTG", "fold"), ("UTG+1", "fold"), ("CO", "raise", 3), ("BTN", "raise", 9)])
        self.assertEqual([h.seats[i].label for i in h.to_act], ["SB", "BB", "CO"])
        play(h, [("SB", "fold"), ("BB", "fold"), ("CO", "call")])
        self.assertTrue(h.street_done())
        self.assertEqual(h.pot, 19.5)

    def test_bb_option(self):
        h = new_hand(3, "BB", "AhKd")
        play(h, [("BTN", "call"), ("SB", "call")])
        self.assertEqual(h.legal(2), ["check", "raise"])
        play(h, [("BB", "check")])
        self.assertTrue(h.street_done())

    def test_min_raise_and_illegal_check(self):
        h = new_hand(6, "BTN", "AhKd")
        with self.assertRaises(ValueError):
            h.apply(0, "check")
        with self.assertRaises(ValueError):
            h.apply(0, "raise", 1.5)

    def test_all_in_caps_at_stack(self):
        h = new_hand(2, "BTN", "AhKd", stacks={"BB": 20})
        play(h, [("BTN", "raise", 50), ("BB", "call")])
        self.assertTrue(h.seats[1].all_in)
        self.assertEqual(h.pot, 40)
        h.next_street()
        self.assertEqual(h.street, FLOP)
        self.assertEqual(h.to_act, [])


if __name__ == "__main__":
    unittest.main()
