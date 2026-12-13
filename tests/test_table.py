import unittest

from poker_coach.table import Table
from tests.helpers import new_hand, play


def table(n=6, hero="BTN", stacks=None, types=None):
    return Table.new(n, hero, stacks or {}, types or {}, 100)


class TableTest(unittest.TestCase):
    def test_rotate_moves_button(self):
        t = table(stacks={"UTG": 50, "SB": 70})
        t.rotate()
        self.assertEqual(t.hero_label, "CO")
        self.assertEqual(t.stacks()["BB"], 50)  # UTG becomes BB
        self.assertEqual(t.stacks()["BTN"], 70)  # SB gets the button

    def test_seat_hero_keeps_order(self):
        t = table(stacks={"CO": 40})
        t.seat_hero("SB")
        self.assertEqual(t.hero_label, "SB")
        self.assertEqual(t.stacks()["BTN"], 40)  # still on the hero's right

    def test_add_player(self):
        t = table(stacks={"CO": 40})
        t.add("HJ", 200)
        self.assertEqual(t.n, 7)
        self.assertEqual(t.labels, ["UTG", "MP", "HJ", "CO", "BTN", "SB", "BB"])
        self.assertEqual(t.stacks()["HJ"], 200)
        self.assertEqual(t.stacks()["CO"], 40)
        self.assertEqual(t.hero_label, "BTN")
        with self.assertRaises(ValueError):
            t.add("UTG+2", 100)  # no such seat at 8 players

    def test_table_limits(self):
        t = table(9)
        with self.assertRaises(ValueError):
            t.add("CO", 100)
        t = table(3)
        with self.assertRaises(ValueError):
            t.remove(["BTN"])  # hero
        with self.assertRaises(ValueError):
            t.remove(["SB", "BB"])
        t.remove(["SB"])
        self.assertEqual(t.labels, ["BTN", "BB"])

    def test_settle_fold_win_and_types(self):
        t = table(types={"BB": "fish"})
        h = new_hand(6, "BTN", "AhKd", types={"BB": "fish"})
        h.seats[4].ptype = "lag"
        play(h, [("UTG", "fold"), ("UTG+1", "fold"), ("CO", "fold"), ("BTN", "raise", 3),
                 ("SB", "fold"), ("BB", "fold")])
        t.settle(h, h.in_hand())
        self.assertEqual(t.stacks(), {"UTG": 100, "UTG+1": 100, "CO": 100, "BTN": 101.5, "SB": 99.5, "BB": 99})
        self.assertEqual(t.types()["SB"], "lag")
        self.assertEqual(t.types()["BB"], "fish")

    def test_settle_split_and_bust(self):
        t = table(2, stacks={"BB": 20})
        h = new_hand(2, "BTN", "AhKd", stacks={"BB": 20})
        play(h, [("BTN", "raise", 20), ("BB", "call")])
        self.assertEqual(t.settle(h, [0, 1]), [])
        self.assertEqual(t.stacks(), {"BTN": 100, "BB": 20})
        h = new_hand(2, "BTN", "AhKd", stacks={"BB": 20})
        play(h, [("BTN", "raise", 20), ("BB", "call")])
        self.assertEqual(t.settle(h, [0]), ["BB"])
        self.assertEqual(t.stacks(), {"BTN": 120, "BB": 100})


if __name__ == "__main__":
    unittest.main()
