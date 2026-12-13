"""Scenarios from Peter Clarke, The Grinder's Manual."""

import unittest

from poker_coach import charts as C, coach, preflop
from poker_coach.board import texture
from poker_coach.cards import parse_cards as P
from poker_coach.ranges import combo_count, expand, range_percent
from tests.helpers import new_hand, play

FOLDS_TO_CO = [("UTG", "fold"), ("UTG+1", "fold")]
FOLDS_TO_BTN = FOLDS_TO_CO + [("CO", "fold")]
BTN_VS_BB = FOLDS_TO_BTN + [("BTN", "raise", 2), ("SB", "fold"), ("BB", "call")]


def pre(hand):
    return preflop.advise(hand, hand.hero)


def combos(classes):
    return sum(combo_count(c) for c in classes)


class ChartTest(unittest.TestCase):
    def test_notation(self):
        self.assertEqual(expand("A2s-A5s 22-44 96s+"), {"A2s", "A3s", "A4s", "A5s", "22", "33", "44", "96s", "97s", "98s"})

    def test_opening_ranges_match_the_book(self):
        self.assertAlmostEqual(range_percent(C.OPEN["UTG"]), 0.11, delta=0.01)  # Fig 5
        self.assertAlmostEqual(range_percent(C.OPEN["HJ"]), 0.155, delta=0.005)  # Fig 7
        self.assertIn("A2s", C.OPEN["HJ"])
        self.assertIn("K2s", C.OPEN["BU"])
        self.assertIn("43s", C.OPEN_CO_VS_NIT_BU)
        self.assertLess(C.OPEN["UTG"], C.OPEN["HJ"])
        self.assertLess(C.OPEN["HJ"], C.OPEN["CO"])
        self.assertLess(C.OPEN["CO"], C.OPEN["BU"])

    def test_defence_combo_counts(self):
        four_call, _, four_fold = C.FACING_3BET["late"]  # Fig 64
        self.assertEqual((combos(four_call), combos(four_fold)), (34, 40))
        four_call, _, four_fold = C.FACING_3BET["steal"]  # Fig 65
        self.assertEqual((combos(four_call), combos(four_fold)), (40, 88))

    def test_iso_ladder(self):  # §3.2
        self.assertEqual([C.iso_level(h) for h in ("AA", "TT", "KTo", "77", "K8o", "Q7o", "62o")],
                         [1, 2, 3, 4, 5, 6, 7])

    def test_texture_grades(self):  # §4.1
        grades = {b: texture(P(b)).grade for b in ("Kc7d2h", "Qc9d4h", "AsQs3d", "9h8h6c", "QsJsTd", "Jh9h7h")}
        self.assertEqual(grades, {"Kc7d2h": "bone_dry", "Qc9d4h": "dry", "AsQs3d": "semi_wet", "9h8h6c": "wet",
                                  "QsJsTd": "soaking", "Jh9h7h": "soaking"})


class OpenAndIsoTest(unittest.TestCase):
    def test_open_sizes(self):  # §2.3-2.7
        self.assertEqual(pre(new_hand(6, "UTG", "AhKd")).amount, 3)
        self.assertEqual(pre(play(new_hand(6, "CO", "AhKd"), FOLDS_TO_CO)).amount, 2.5)
        self.assertEqual(pre(play(new_hand(6, "CO", "AhKd", types={"SB": "fish"}), FOLDS_TO_CO)).amount, 3)

    def test_fish_hunting_widens_utg(self):  # Fig 6
        self.assertEqual(pre(new_hand(6, "UTG", "8h7h")).action, "fold")
        self.assertEqual(pre(new_hand(6, "UTG", "8h7h", types={"BB": "fish"})).action, "raise")

    def test_iso_sizes(self):  # §3.6: 3bb + 1 per limper + 1 out of position
        h = play(new_hand(6, "BTN", "AhJd"), [("UTG", "call"), ("UTG+1", "fold"), ("CO", "fold")])
        self.assertEqual((pre(h).action, pre(h).amount), ("raise", 4))
        h = play(new_hand(6, "SB", "AhJd"), [("UTG", "call"), ("UTG+1", "fold"), ("CO", "fold"), ("BTN", "fold")])
        self.assertEqual((pre(h).action, pre(h).amount), ("raise", 5))

    def test_iso_trash_needs_everything(self):  # §3.2: 62o only in the ideal spot
        h = play(new_hand(6, "UTG+1", "6h2d", types={"UTG": "station"}), [("UTG", "call")])
        self.assertEqual(pre(h).action, "fold")
        h = play(new_hand(6, "BTN", "6h2d", types={"UTG": "fish", "SB": "nit", "BB": "nit"}),
                 [("UTG", "call"), ("UTG+1", "fold"), ("CO", "fold")])
        self.assertEqual(pre(h).action, "raise")


class FacingOpenTest(unittest.TestCase):
    HJ_OPENS = [("UTG", "fold"), ("UTG+1", "raise", 3), ("CO", "fold")]

    def test_polar_3bet_vs_reg(self):  # Fig 53
        self.assertEqual(pre(play(new_hand(6, "BTN", "QhQd"), self.HJ_OPENS)).action, "raise")
        self.assertEqual(pre(play(new_hand(6, "BTN", "AhQd"), self.HJ_OPENS)).action, "call")
        adv = pre(play(new_hand(6, "BTN", "Ah5h"), self.HJ_OPENS))
        self.assertEqual((adv.action, adv.amount), ("raise", 8))  # Fig 62: 8bb in position vs a 3bb open
        self.assertIn("bluff", adv.headline)

    def test_linear_vs_fish(self):  # Fig 56
        opens = [("UTG", "raise", 3), ("UTG+1", "fold")]
        self.assertEqual(pre(play(new_hand(6, "CO", "AhTd", types={"UTG": "maniac"}), opens)).action, "raise")
        self.assertEqual(pre(play(new_hand(6, "CO", "7h7d", types={"UTG": "maniac"}), opens)).action, "call")

    def test_sb_3bet_or_fold_vs_late_open(self):  # §6.3, Fig 57
        opens = FOLDS_TO_CO + [("CO", "raise", 2.5), ("BTN", "fold")]
        self.assertEqual(pre(play(new_hand(6, "SB", "KhJh"), opens)).action, "raise")
        self.assertEqual(pre(play(new_hand(6, "SB", "7h7d"), opens)).action, "fold")
        self.assertEqual(pre(play(new_hand(6, "SB", "7h7d", types={"BB": "fish"}), opens)).action, "call")  # Fig 34

    def test_bb_defends_wide_vs_min_open(self):  # Ch.6: K4s calls a 2x BU open, Q4o folds
        opens = FOLDS_TO_BTN + [("BTN", "raise", 2), ("SB", "fold")]
        self.assertEqual(pre(play(new_hand(6, "BB", "Kh4h"), opens)).action, "call")
        self.assertEqual(pre(play(new_hand(6, "BB", "Qh4d"), opens)).action, "fold")

    def test_deep_oop_flats_qq(self):  # §14.1
        opens = FOLDS_TO_BTN + [("BTN", "raise", 2.5), ("SB", "fold")]
        self.assertEqual(pre(play(new_hand(6, "BB", "QhQd", stack=200), opens)).action, "call")
        self.assertEqual(pre(play(new_hand(6, "BB", "QhQd"), opens)).action, "raise")


class Facing3BetTest(unittest.TestCase):
    CO_3BET = FOLDS_TO_CO + [("CO", "raise", 2.5), ("BTN", "fold"), ("SB", "raise", 9), ("BB", "fold")]

    def test_fig64(self):
        self.assertEqual(pre(play(new_hand(6, "CO", "QhQd"), self.CO_3BET)).action, "raise")
        self.assertEqual(pre(play(new_hand(6, "CO", "KhQh"), self.CO_3BET)).action, "call")
        adv = pre(play(new_hand(6, "CO", "Ah5h"), self.CO_3BET))
        self.assertEqual(adv.action, "raise")
        self.assertIn("bluff", adv.headline)
        self.assertEqual(pre(play(new_hand(6, "CO", "8h7h"), self.CO_3BET)).action, "fold")

    def test_passive_fish_3bet_is_the_nuts(self):  # Fig 66
        script = [("UTG", "fold"), ("UTG+1", "raise", 3), ("CO", "fold"), ("BTN", "fold"), ("SB", "raise", 8),
                  ("BB", "fold")]
        self.assertEqual(pre(play(new_hand(6, "UTG+1", "AhKd", types={"SB": "fish"}), script)).action, "fold")
        self.assertEqual(pre(play(new_hand(6, "UTG+1", "KhKd", types={"SB": "fish"}), script)).action, "call")


class PostflopTest(unittest.TestCase):
    def test_bone_dry_cbet_vs_fish(self):  # §4.1-4.2
        h = play(new_hand(6, "BTN", "8h3d", types={"BB": "fish"}), BTN_VS_BB + [("board", "Kc7d2s"), ("BB", "check")])
        adv = coach.advise(h)
        self.assertEqual(adv.action, "bet")
        self.assertLessEqual(adv.amount / h.pot, 0.55)

    def test_no_cbet_on_soaking_board_with_air(self):  # §4.1
        h = play(new_hand(6, "BTN", "8c3d"), BTN_VS_BB + [("board", "QsJsTd"), ("BB", "check")])
        self.assertEqual(coach.advise(h).action, "check")

    def test_stable_sdv_checks(self):  # Fig 21
        h = play(new_hand(6, "BTN", "9h8d"), BTN_VS_BB + [("board", "Kc9d2s"), ("BB", "check")])
        self.assertEqual(coach.advise(h).action, "check")

    def test_underpair_oop_folds_to_cbet(self):  # §8.1 ghost equity
        h = play(new_hand(6, "BB", "7c7d"), BTN_VS_BB + [("board", "KdQh4s"), ("BB", "check"), ("BTN", "bet", 3)])
        self.assertEqual(coach.advise(h).action, "fold")

    def test_min_donk_rule(self):  # §8.4
        h = play(new_hand(6, "BTN", "KhTd", types={"BB": "fish"}), BTN_VS_BB + [("board", "Kc7d2s"), ("BB", "bet", 1)])
        self.assertIn(coach.advise(h).action, ("raise", "allin"))

    def test_line_makes_no_sense_for_value(self):  # §7.1 Q3
        h = play(new_hand(6, "BB", "9h8d", types={"BTN": "lag"}), BTN_VS_BB + [
            ("board", "Kc9d2s"), ("BB", "check"), ("BTN", "bet", 2), ("BB", "call"), ("board", "5h"),
            ("BB", "check"), ("BTN", "check"), ("board", "3c"), ("BB", "check"), ("BTN", "bet", 15)])
        self.assertEqual(coach.advise(h).action, "call")

    def test_reg_three_barrels_are_value(self):  # §7.1 Q4
        h = play(new_hand(6, "BB", "ThTd"), BTN_VS_BB + [
            ("board", "Kc9d2s"), ("BB", "check"), ("BTN", "bet", 2), ("BB", "call"), ("board", "5h"),
            ("BB", "check"), ("BTN", "bet", 5), ("BB", "call"), ("board", "3c"), ("BB", "check"), ("BTN", "bet", 12)])
        self.assertEqual(coach.advise(h).action, "fold")

    def test_slowplay_set_in_position_vs_reg(self):  # §8.1
        h = play(new_hand(6, "BTN", "5c5d"), [("UTG", "raise", 3), ("UTG+1", "fold"), ("CO", "fold"), ("BTN", "call"),
                                              ("SB", "fold"), ("BB", "fold"), ("board", "Kc5h2s"), ("UTG", "bet", 3)])
        self.assertEqual(coach.advise(h).action, "call")

    def test_double_barrel_on_ace(self):  # §12.1
        h = play(new_hand(6, "BTN", "Jh8h"), BTN_VS_BB + [("board", "7c5d2s"), ("BB", "check"), ("BTN", "bet", 2),
                                                          ("BB", "call"), ("board", "Ad"), ("BB", "check")])
        self.assertEqual(coach.advise(h).action, "bet")

    def test_turn_probe(self):  # §12.4
        h = play(new_hand(6, "BB", "6h5h"), BTN_VS_BB + [("board", "Jc9d8c"), ("BB", "check"), ("BTN", "check"),
                                                         ("board", "2s")])
        self.assertEqual(coach.advise(h).action, "bet")

    def test_bigger_river_value_vs_station(self):  # §5.6 elasticity
        script = BTN_VS_BB + [("board", "Qc7d2s"), ("BB", "check"), ("BTN", "bet", 2), ("BB", "call"),
                              ("board", "4h"), ("BB", "check"), ("BTN", "bet", 5), ("BB", "call"), ("board", "9c"),
                              ("BB", "check")]
        h = play(new_hand(6, "BTN", "AhQd", types={"BB": "station"}), script)
        adv = coach.advise(h)
        self.assertEqual(adv.action, "bet")
        self.assertGreaterEqual(adv.amount / h.pot, 0.8)


if __name__ == "__main__":
    unittest.main()
