# Progress — NLHE Coach

*Last updated: 2026-12-13*

## Status

Works end to end, now built mainly on Clarke's *The Grinder's Manual*. Run it with `python -m poker_coach`.
All **92 tests pass** (`python -m unittest discover tests`). Nothing has been committed to git yet.

## Goal

A terminal tool for learning no-limit Hold'em. It asks for:
- your position, the number of players and your cards
- each opponent's action, in order
- the flop, turn and river

At each of your turns it gives the best play with a **reason taken from the books** in `documentation/`:
- Peter Clarke, *The Grinder's Manual* (main source since 2026-12-13)
- Bill Vosti, *How to Beat NLHE 6-max Cash Games*
- Sklansky & Miller, *No Limit Hold 'em: Theory and Practice*

## Done

| Module | What it does |
|---|---|
| `cards.py` | Card parsing (`AhKd`, `10h 9h`), checks for duplicate cards and cards already in play |
| `evaluator.py` | 7-card hand evaluator (wheel, kickers, split pots) |
| `charts.py` | Clarke's preflop charts transcribed from the book's figures: opens (default, fish hunting, vs nit BU, defensive), cold calls, BB/SB/blind-vs-blind defence, polar/linear 3-bets, squeezes, facing 3-bets/squeezes/cold 3-bets, short 3-bettors, ISO strength ladder |
| `profiles.py` | Player types (tag, lag, nit, fish, station, maniac, whale) → typical HUD stats from Clarke's stat tables |
| `ranges.py` | Hand classes, range notation (`77+ ATs+ A2s-A5s`). Vosti's preflop charts, read from PDF pp.173–176 by sampling the colored cells: UTG 20, UTG+1 28, CO 54, BTN 84, SB 62, blinds vs limpers 12, BB vs SB 72 hand classes. Seat lists for 2–9 players |
| `board.py` | Hand strength tiers (air → monster), draw detection, outs with risky outs counting half, Clarke's five board textures, showdown-value class, backdoor draws, outs → equity table |
| `equity.py` | Monte Carlo equity against weighted ranges, pot odds, rule of 2 and 4, implied-odds helper |
| `reading.py` | Opponent ranges from position, type and every action they took; calling ranges; weak share of a bettor's range |
| `game.py` | Hand state machine: blinds, action order (including heads-up), min-raise, all-ins, return of uncalled bets |
| `preflop.py` | Clarke: opens with sizes, ISO triangle, polar/linear 3-bets and squeezes, flats by matchup, facing 3-bets/4-bets, set mining at 10x, deep and short stacks |
| `postflop.py` | Clarke: light c-bet factor score and sizing, value-bet flowchart, ghost equity, draws with realisable equity, raise-vs-call, donk bets, river bluff-catching questions, double/triple barrels, delayed c-bets, probes; Vosti's limped-pot and one-pair-vs-raise rules |
| `coach.py` | Puts the numbers next to the decision: pot, odds, equity, outs, stacks, estimated ranges |
| `cli.py` | Interactive prompts, `undo`, `type <seat> <type>`, coach notes when you deviate, showdown |
| `gui_table.py` | State behind the graphical table: 6 physical seats, BTN, seat → position mapping, automatic hero moves, step-by-step undo, winner award |
| `gui.py` | Tkinter 6-seat table (`python -m poker_coach.gui`): you at the bottom, Space deals, the coach plays your turns, click the winner, ← undoes |

Also written: the test suite in `tests/`, `README.md` (usage and rule-to-chapter map), `MANUAL.md`
(full user guide with a worked example and glossary), `pyproject.toml`
(`poker-coach` command) and `.gitignore`.

## Decisions taken

**Your choices:** 2–9 players; amounts in chips plus blinds; full explanations; opponent type optional,
treated as TAG when unknown.

**Defaults I chose, not taken from the books:**
- Tables of 7–9 players add early seats that use a tighter UTG chart (without 55, 66, AJo, KJs).
- From the blinds, raise over limpers to 3bb + 1bb per limper.
- The range percentages for each player type and preflop line.
- Risky outs (outs that may also give someone a better hand) count as half an out.
- Move all-in when what you'd have left after betting would be less than the pot, with strong hands or big draws.

## Clarke integration (2026-12-13)

**Decisions:** Clarke is the primary book (Vosti/S&M fill gaps). Opponents are still described by a type, which
maps to typical stats; no HUD stat input.

**Approximations, not in the book:**
- Matchup charts are applied to similar spots (e.g. the BU-vs-HJ polar chart for other non-blind matchups vs HJ;
  CO 3-bet value range is between Fig 53 and Fig 54).
- ISO decisions use a level system built on the book's frequent-strength ladder.
- Ghost-equity discounts: out of position x0.85, vulnerable hands with ≤2 outs x0.7.
- c-bet and barrel decisions add ±1 points per Clarke factor and bet at a threshold.
- The CO-vs-BU cold-call chart (Fig 30) has 12 combos more than the book's count; one offsuit cell may be misread.

**Tests:** `tests/test_clarke.py` checks chart sizes (UTG ~11%, HJ 15.5%, Fig 64/65 combo counts), texture grades,
the ISO ladder, and book scenarios: polar 3-bet bluff with A5s, the fish's 3-bet folding AK, K4s defending a
min-open, the min-donk rule, 77 folding to a c-bet out of position, reg three-barrel folds and more.

## Verification done

- **The books' examples give the book answers:**
  - Vosti ch.14, T♥9♥ on 7♥4♥A♣ facing an all-in: call on the flop, fold on the turn.
  - Vosti ch.12: heads-up c-bet at about 85% of the pot.
  - UTG with KJo folds; the button with K6s raises.
- **Manual CLI runs:** 6-max, 9-handed and heads-up hands, including `undo`, `type` and bad input.
- **Speed:** about 0.1s to advise in a 9-way pot.

## Bugs found and fixed

- After you folded, the rest of the hand was not entered, so stacks went wrong. The coach now keeps
  asking for the others' actions and the board (without advice) until the hand ends.
- An uncalled bet above a short all-in was not returned to the bettor.
- SPR was measured after the opponent's raise instead of at the start of the street. This triggered "committed" shoves by mistake.
- Set-mining compared your stack against the whole table instead of the raiser.
- "One pair" also matched hands with no pair, so a fold was explained with the wrong reason.
- Every non-nut flush out was flagged as risky.
- Outs were shown for made hands, such as sets.
- The advice recommended semibluffing fish, who don't fold. It now takes the free card instead.

## Known limitations

- Side pots are not modeled: the winner (or split winners) take the whole pot when stacks carry over.
- It's a rule-based teaching aid, not a solver.
- Equity is computed against *estimated* ranges, accurate to about ±1–2%.

## Next steps (ideas)

- [ ] Commit the work to git.
- [ ] Save a hand-history log and add a session review that lists the mistakes made on each street.
- [ ] A preflop quiz mode to drill the charts.
- [ ] Model side pots.
- [x] Remember the table across hands (stacks, types, button rotation) and ask about new/leaving players (`poker_coach/table.py`).
- [x] More turn and river rules, 3-bet and 4-bet strategy (Clarke ch.10-13).
- [ ] Optional HUD stats per opponent (e.g. `stats CO 35/8 ftcb 70`) to override the type defaults.
- [ ] River bluffing ratios in 3-bet pots (Clarke §13: bluffs = value × RE/(1−RE)) with combo counting.
- [ ] More scenario tests built from the books' worked examples.
