import unittest

from poker_coach.cli import Session


def run(lines):
    feed = iter(lines)
    out = []

    def inp(prompt):
        out.append(prompt)
        return next(feed)

    s = Session(inp=inp, out=out.append)
    s.run()
    return s, out


class CliTest(unittest.TestCase):
    def test_table_carries_over_and_new_player_joins(self):
        s, _ = run([
            "", "", "",                    # 6 players, 0.5/1, stack 100
            "BTN", "",
            "", "", "", "", "60",          # stacks: SB BB UTG UTG+1 CO
            "BB fish", "ahkd",
            "f", "f", "f", "3", "f", "f",  # UTG UTG+1 CO fold, you raise, blinds fold
            "",                            # next hand
            "HJ 200", "", "",              # new player, nobody left, no changes
            "", "", "qcjc",                # position (CO by default), stack, cards
            "q",
        ])
        t = s.table
        self.assertEqual(t.n, 7)
        self.assertEqual(s.hand.n, 7)
        self.assertEqual(t.hero_label, "CO")
        stacks = t.stacks()
        self.assertEqual(stacks["CO"], 101.5)   # you, carried over
        self.assertEqual(stacks["HJ"], 200)     # the new player
        self.assertEqual(stacks["MP"], 60)      # old CO moved one seat
        self.assertEqual(stacks["SB"], 99)      # old BB
        self.assertEqual(t.types()["SB"], "fish")

    def test_undo_steps_back_one_stack(self):
        s, out = run([
            "", "", "",
            "UTG", "",
            "50", "undo", "70", "80", "", "", "",  # UTG+1 re-entered after undo
            "", "ahkd",
            "q",
        ])
        stacks = {seat.label: seat.stack for seat in s.hand.seats}
        self.assertEqual(stacks["UTG+1"], 70)
        self.assertEqual(stacks["CO"], 80)
        self.assertEqual(sum("UTG+1 stack" in line for line in out), 2)

    def test_stacks_asked_clockwise_from_hero(self):
        _, out = run([
            "", "", "",
            "CO", "", "", "", "", "", "",
            "", "ahkd",
            "q",
        ])
        seats = [line.strip().split()[0] for line in out if line.startswith("  ") and " stack [" in line]
        self.assertEqual(seats, ["BTN", "SB", "BB", "UTG", "UTG+1"])

    def test_showdown_asks_winner(self):
        s, out = run([
            "2", "", "",
            "BTN", "", "", "", "AhAd",    # BB stack, types, cards
            "c", "x",
            "2c7d9h", "x", "x",
            "3s", "x", "x",
            "Ks", "x", "x",
            "", "",                        # BB mucks; pot winner default = you
            "n",
        ])
        self.assertEqual(s.table.stacks(), {"BTN": 101, "BB": 99})
        self.assertTrue(any("won by" in line for line in out))

    def test_fold_keeps_tracking_stacks(self):
        s, out = run([
            "", "", "",
            "UTG", "", "", "", "", "", "",  # your stack, opponent stacks
            "", "ahkd",
            "f",                           # you fold
            "f", "3", "f", "f", "c",     # UTG+1 folds, CO raises, BTN SB fold, BB calls
            "x", "b 4", "c",               # flop: no board cards asked after the fold
            "x", "x",
            "x", "x",
            "2",                           # winner: CO, two seats to your left
            "n",
        ])
        self.assertEqual(s.table.stacks(),
                         {"UTG": 100, "UTG+1": 100, "CO": 107.5, "BTN": 100, "SB": 99.5, "BB": 93})
        fold = next(i for i, line in enumerate(out) if "You folded" in line)
        self.assertFalse(any("YOUR TURN" in line for line in out[fold:]))
        self.assertFalse(any("You:" in line for line in out[fold:]))
        self.assertFalse(any("'s cards" in line for line in out[fold:]))
        self.assertTrue(any("2) CO  5) BB" in line for line in out))
        self.assertFalse(any(" card" in line for line in out[fold:]))
        self.assertTrue(any("--- FLOP · pot" in line for line in out))

    def test_fold_then_undo_on_flop(self):
        s, _ = run([
            "", "", "",
            "UTG", "", "", "", "", "", "",
            "", "ahkd",
            "f",
            "f", "3", "f", "f", "c",
            "u",                           # undo on the flop: back to BB's call
            "f",                           # BB folds instead
            "n",
        ])
        self.assertEqual(s.table.stacks()["CO"], 101.5)
        self.assertEqual(s.table.stacks()["BB"], 99)

    def test_fold_then_split_pot(self):
        s, _ = run([
            "", "", "",
            "UTG", "", "", "", "", "", "",
            "", "ahkd",
            "f",
            "f", "3", "f", "f", "c",
            "x", "b 4", "c",
            "x", "x",
            "x", "x",
            "s",                           # CO and BB split
            "n",
        ])
        stacks = s.table.stacks()
        self.assertEqual(stacks["CO"], 100.25)
        self.assertEqual(stacks["BB"], 100.25)

    def test_fold_then_others_fold_to_raiser(self):
        s, out = run([
            "", "", "",
            "UTG", "", "", "", "", "", "",
            "", "ahkd",
            "f",
            "f", "3", "f", "f", "f",     # CO raises, everyone folds
            "n",
        ])
        self.assertEqual(s.table.stacks()["CO"], 101.5)
        self.assertFalse(any("won by" in line for line in out))
        self.assertTrue(any("f / c / <raise to> / a" in line for line in out))


if __name__ == "__main__":
    unittest.main()
