import unittest

from poker_coach.cards import cards_str, parse_cards


class CardsTest(unittest.TestCase):
    def test_lowercase_ranks_and_suits(self):
        self.assertEqual(cards_str(parse_cards("ahkd")), "A♥ K♦")
        self.assertEqual(cards_str(parse_cards("qc jc")), "Q♣ J♣")
        self.assertEqual(cards_str(parse_cards("tc,9s")), "T♣ 9♠")

    def test_mixed_case_and_ten(self):
        self.assertEqual(parse_cards("aH Kd"), parse_cards("AhKd"))
        self.assertEqual(parse_cards("10h 9h"), parse_cards("th9h"))

    def test_errors(self):
        for bad in ("ah k", "xh", "ahah", "1h"):
            with self.assertRaises(ValueError):
                parse_cards(bad)
        with self.assertRaises(ValueError):
            parse_cards("ah", 2)
        with self.assertRaises(ValueError):
            parse_cards("ah", dead=parse_cards("Ah"))


if __name__ == "__main__":
    unittest.main()
