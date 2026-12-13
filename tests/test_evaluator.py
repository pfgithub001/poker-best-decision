import unittest

from poker_coach.cards import parse_cards as P
from poker_coach.evaluator import (
    evaluate, HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH,
)


class EvaluatorTest(unittest.TestCase):
    def cat(self, s):
        return evaluate(P(s))[0]

    def test_categories(self):
        self.assertEqual(self.cat("AhKd9c7s2h3c4d"), HIGH_CARD)
        self.assertEqual(self.cat("AhAd9c7s2h"), PAIR)
        self.assertEqual(self.cat("AhAd9c9s2h"), TWO_PAIR)
        self.assertEqual(self.cat("AhAdAc9s2h"), TRIPS)
        self.assertEqual(self.cat("9h8d7c6s5h"), STRAIGHT)
        self.assertEqual(self.cat("Ah9h7h4h2hKs"), FLUSH)
        self.assertEqual(self.cat("AhAdAc9s9h"), FULL_HOUSE)
        self.assertEqual(self.cat("AhAdAcAs9h"), QUADS)
        self.assertEqual(self.cat("9h8h7h6h5h"), STRAIGHT_FLUSH)

    def test_wheel_is_lowest_straight(self):
        wheel = evaluate(P("Ah2c3d4s5h"))
        six_high = evaluate(P("2c3d4s5h6c"))
        self.assertEqual(wheel, (STRAIGHT, 5))
        self.assertLess(wheel, six_high)

    def test_kickers(self):
        self.assertGreater(evaluate(P("AhKd") + P("Ac7s2h9d4c")), evaluate(P("AdQd") + P("Ac7s2h9d4c")))

    def test_board_plays_split(self):
        board = P("AhKhQdJcTs")
        self.assertEqual(evaluate(P("2c3d") + board), evaluate(P("4c5d") + board))

    def test_three_pair_uses_best_two(self):
        self.assertEqual(evaluate(P("AhAdKcKs2h2d7c")), (TWO_PAIR, 14, 13, 7))

    def test_two_trips_is_full_house(self):
        self.assertEqual(evaluate(P("AhAdAcKsKhKd2c")), (FULL_HOUSE, 14, 13))


if __name__ == "__main__":
    unittest.main()
