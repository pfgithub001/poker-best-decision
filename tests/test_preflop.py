import unittest

from poker_coach import preflop
from tests.helpers import new_hand, play

FOLDS_TO_BTN = [("UTG", "fold"), ("UTG+1", "fold"), ("CO", "fold")]


def advise(hand):
    return preflop.advise(hand, hand.hero)


class OpeningTest(unittest.TestCase):
    def test_utg_kjo_folds(self):
        self.assertEqual(advise(new_hand(6, "UTG", "KhJd")).action, "fold")

    def test_btn_k6s_opens_2bb_vs_regs(self):  # Clarke §2.6: BU 2x vs regs, 3x vs a fish in the blinds
        h = play(new_hand(6, "BTN", "Kh6h"), FOLDS_TO_BTN)
        adv = advise(h)
        self.assertEqual((adv.action, adv.amount), ("raise", 2))
        h = play(new_hand(6, "BTN", "Kh6h", types={"BB": "fish"}), FOLDS_TO_BTN)
        self.assertEqual(advise(h).amount, 3)

    def test_iso_raise_adds_one_bb_per_limper(self):
        h = play(new_hand(6, "BTN", "AhQd"), [("UTG", "call"), ("UTG+1", "fold"), ("CO", "call")])
        self.assertEqual(advise(h).amount, 5)

    def test_bb_checks_weak_hand_in_limped_pot(self):
        h = play(new_hand(6, "BB", "9h4c"), [("UTG", "call"), ("UTG+1", "fold"), ("CO", "fold"),
                                             ("BTN", "fold"), ("SB", "call")])
        self.assertEqual(advise(h).action, "check")

    def test_nine_handed_utg_is_tighter_than_6max_utg(self):
        self.assertEqual(advise(new_hand(9, "UTG", "AhJd")).action, "fold")
        self.assertEqual(advise(new_hand(6, "UTG", "AhJd")).action, "raise")


class FacingRaiseTest(unittest.TestCase):
    def test_3bet_jj_vs_late_open_but_not_tt_vs_early(self):
        h = play(new_hand(6, "BB", "JhJd"), FOLDS_TO_BTN[:2] + [("CO", "raise", 3), ("BTN", "fold"), ("SB", "fold")])
        self.assertEqual(advise(h).action, "raise")
        h = play(new_hand(6, "BTN", "ThTd"), [("UTG", "raise", 3), ("UTG+1", "fold"), ("CO", "fold")])
        self.assertEqual(advise(h).action, "call")

    def test_set_mine_needs_implied_odds(self):
        h = play(new_hand(6, "BTN", "4h4d"), [("UTG", "raise", 3), ("UTG+1", "fold"), ("CO", "fold")])
        self.assertEqual(advise(h).action, "call")
        # Clarke §6.1: a set must win ~10x the call; vs a 28bb stack that's not there
        h = play(new_hand(6, "BTN", "4h4d", stacks={"UTG": 28}), [("UTG", "raise", 3), ("UTG+1", "fold"), ("CO", "fold")])
        self.assertEqual(advise(h).action, "fold")

    def test_aj_vs_early_raise_folds_from_sb(self):
        h = play(new_hand(6, "SB", "AhJd"), [("UTG", "raise", 3), ("UTG+1", "fold"), ("CO", "fold"), ("BTN", "fold")])
        self.assertEqual(advise(h).action, "fold")

    def test_4bet_from_early_raiser_only_aa_kk(self):
        script = [("UTG", "raise", 3), ("UTG+1", "fold"), ("CO", "raise", 10), ("BTN", "fold"), ("SB", "fold"),
                  ("BB", "fold"), ("UTG", "raise", 24)]
        self.assertEqual(advise(play(new_hand(6, "CO", "QhQd"), script)).action, "fold")
        self.assertEqual(advise(play(new_hand(6, "CO", "KhKd"), script)).action, "allin")

    def test_4bet_from_late_raiser_qq_goes_in(self):
        script = [("UTG", "fold"), ("UTG+1", "fold"), ("CO", "raise", 3), ("BTN", "raise", 10), ("SB", "fold"),
                  ("BB", "fold"), ("CO", "raise", 24)]
        self.assertEqual(advise(play(new_hand(6, "BTN", "QhQd"), script)).action, "allin")


if __name__ == "__main__":
    unittest.main()
