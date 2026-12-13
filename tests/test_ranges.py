import unittest

from poker_coach.cards import parse_cards as P
from poker_coach.ranges import (
    ALL_CLASSES, CHARTS, TABLES, class_combos, hand_class, top_percent, range_percent,
)


class RangesTest(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(len(ALL_CLASSES), 169)
        self.assertEqual(sum(len(class_combos(c)) for c in ALL_CLASSES), 1326)
        self.assertEqual(hand_class(*P("Kh6h")), "K6s")
        self.assertEqual(hand_class(*P("6dKh")), "K6o")
        self.assertEqual(hand_class(*P("7c7d")), "77")

    def test_chart_sizes_match_book(self):
        sizes = {"UTG": 20, "UTG+1": 28, "CO": 54, "BTN": 84, "SB": 62, "BLIND_VS_LIMPERS": 12, "BB_VS_SB": 72}
        for key, size in sizes.items():
            self.assertEqual(len(CHARTS[key]), size, key)
            self.assertLessEqual(CHARTS[key], set(ALL_CLASSES), key)

    def test_charts_widen_with_position(self):
        self.assertLess(CHARTS["EP"], CHARTS["UTG"])
        self.assertLess(CHARTS["UTG"], CHARTS["CO"])
        self.assertLess(CHARTS["CO"], CHARTS["BTN"])

    def test_top_percent(self):
        top = top_percent(0.03)
        self.assertIn("AA", top)
        self.assertNotIn("72o", top_percent(0.5))
        self.assertAlmostEqual(range_percent(top_percent(0.2)), 0.2, delta=0.02)

    def test_tables(self):
        for n, seats in TABLES.items():
            self.assertEqual(len(seats), n)
            self.assertEqual(seats[-1][0], "BB")


if __name__ == "__main__":
    unittest.main()
