import unittest

from poker_coach import coach
from poker_coach.cards import parse_cards as P
from poker_coach.board import analyze, texture, MONSTER, STRONG, MEDIUM, WEAK, AIR
from poker_coach.equity import equity, pot_odds, rule_of_2_and_4
from poker_coach.ranges import class_combos
from tests.helpers import new_hand, play

BTN_VS_BB = [("UTG", "fold"), ("UTG+1", "fold"), ("CO", "fold"), ("BTN", "raise", 3), ("SB", "fold"),
             ("BB", "call")]


class MathTest(unittest.TestCase):
    def test_book_pot_odds(self):
        self.assertAlmostEqual(pot_odds(30, 70), 0.30)  # Vosti ch.14: call 30 to win 70
        self.assertAlmostEqual(rule_of_2_and_4(9, 2), 0.36)
        self.assertAlmostEqual(rule_of_2_and_4(9, 1), 0.18)

    def test_equity_sanity(self):
        kk = {c: 1.0 for c in class_combos("KK")}
        self.assertAlmostEqual(equity(P("AsAh"), [], [kk], 6000, seed=1), 0.82, delta=0.02)
        anything = {c: 1.0 for cls in ("AKo", "A5o", "AQs") for c in class_combos(cls)}
        fd = equity(P("Th9h"), P("7h4hAc"), [anything], 6000, seed=2)
        self.assertAlmostEqual(fd, 0.36, delta=0.04)


class ReadTest(unittest.TestCase):
    def tier(self, hole, board):
        return analyze(P(hole), P(board)).tier

    def test_tiers(self):
        self.assertEqual(self.tier("7c7d", "7h2s9d"), MONSTER)
        self.assertEqual(self.tier("AsKd", "Ah7c2d"), STRONG)
        self.assertEqual(self.tier("As5d", "Ah7c2d"), MEDIUM)
        self.assertEqual(self.tier("8s9d", "Ah9c2d"), MEDIUM)
        self.assertEqual(self.tier("3s4d", "Ah9c2d"), AIR)
        self.assertEqual(self.tier("QsQd", "Jh7c2d"), STRONG)
        self.assertEqual(self.tier("2s3s", "AhKcQdJsTs"), WEAK)

    def test_draws_and_texture(self):
        r = analyze(P("JcTc"), P("9c8d3c"))
        self.assertIn("flush draw", r.draw_label)
        self.assertIn("open-ended", r.draw_label)
        self.assertEqual(len(r.outs), 15)
        self.assertTrue(texture(P("9c8d3c")).wet)
        self.assertFalse(texture(P("Kd7s2c")).wet)


class DecisionTest(unittest.TestCase):
    def test_book_flush_draw_all_in_flop_call_turn_fold(self):
        h = play(new_hand(2, "BTN", "Th9h", sb=1, bb=2, stacks={"BB": 50}),
                 [("BTN", "raise", 10), ("BB", "call"), ("board", "7h4hAc"), ("BB", "check"), ("BTN", "bet", 10),
                  ("BB", "allin")])
        self.assertEqual(coach.advise(h).action, "call")
        h = play(new_hand(2, "BTN", "Th9h", sb=1, bb=2, stacks={"BB": 50}),
                 [("BTN", "raise", 10), ("BB", "call"), ("board", "7h4hAc"), ("BB", "check"), ("BTN", "check"),
                  ("board", "2c"), ("BB", "check"), ("BTN", "bet", 10), ("BB", "allin")])
        self.assertEqual(coach.advise(h).action, "fold")

    def test_cbet_heads_up_with_nothing(self):
        h = play(new_hand(6, "BTN", "Kh6h"), BTN_VS_BB + [("board", "Qc8d2s"), ("BB", "check")])
        adv = coach.advise(h)
        self.assertEqual(adv.action, "bet")
        self.assertAlmostEqual(adv.amount / h.pot, 0.5, delta=0.1)  # Clarke Fig 22: 1/2 pot on a dry board

    def test_no_cbet_into_three_with_air(self):
        h = play(new_hand(6, "CO", "Kh6h"), [("UTG", "fold"), ("UTG+1", "fold"), ("CO", "raise", 3),
                                            ("BTN", "call"), ("SB", "call"), ("BB", "call"),
                                            ("board", "Qc8d2s"), ("SB", "check"), ("BB", "check")])
        self.assertEqual(coach.advise(h).action, "check")

    def test_fold_tptk_to_turn_raise_by_tag(self):
        h = play(new_hand(6, "BTN", "AhKd"), BTN_VS_BB + [
            ("board", "Ac7s2d"), ("BB", "check"), ("BTN", "bet", 5), ("BB", "call"),
            ("board", "9h"), ("BB", "check"), ("BTN", "bet", 11), ("BB", "raise", 35)])
        self.assertEqual(coach.advise(h).action, "fold")

    def test_raise_set(self):
        h = play(new_hand(6, "BB", "7c7d"), BTN_VS_BB[:4] + [("SB", "fold"), ("BB", "call"),
                                                             ("board", "7h2s9d"), ("BB", "check"), ("BTN", "bet", 5)])
        self.assertIn(coach.advise(h).action, ("raise", "allin"))

    def test_value_bet_river(self):
        h = play(new_hand(6, "BTN", "AhKd"), BTN_VS_BB + [
            ("board", "Ac7s2d"), ("BB", "check"), ("BTN", "bet", 5), ("BB", "call"),
            ("board", "9h"), ("BB", "check"), ("BTN", "check"), ("board", "4c"), ("BB", "check")])
        self.assertEqual(coach.advise(h).action, "bet")


if __name__ == "__main__":
    unittest.main()
