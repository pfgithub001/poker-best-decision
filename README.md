# NLHE Coach

A terminal coach for no-limit Hold'em cash games. You enter a hand as it happens. At each of your turns it
recommends an action and a size, explains **why** with the book concept behind it, and shows the numbers:
equity, pot odds, outs and SPR.

**Full user guide: [MANUAL.md](MANUAL.md)**

The advice follows the three books in `documentation/`:
- **Peter Clarke, *The Grinder's Manual*** (main source): preflop charts for every position and matchup, isolating limpers, light c-bet factors and sizing, value betting, defending against bets, donk bets, polar/linear 3-betting, facing 3-bets, barrelling, 3-bet pots and stack depth.
- **Bill Vosti, *How to Beat NLHE 6-max Cash Games***: fills gaps (limped pots, getting raised with one pair, outs to the nuts).
- **Sklansky & Miller, *No Limit Hold 'em: Theory and Practice***: implied odds, bet sizing, stack-to-pot thinking.

## Run

```sh
python -m poker_coach          # Python 3.11+, no dependencies
python -m unittest discover tests
```

### Graphical table

```sh
python -m poker_coach.gui      # or: poker-coach-gui
```

A 6-seat table with you at the bottom. Click seats to sit them in or out. Right-click a seat to set its stack or
type, or to move the BTN. **Space** deals. Type your cards (`as3c`) and each opponent's action (`f`, `c`, `r 12`)
followed by **Enter**. The coach **plays your turns automatically** and shows why. At the end, **click the winner**
(Shift-click to split). **←** undoes one step at a time. See [MANUAL.md](MANUAL.md#11-graphical-table).

## A session

1. Once per session: number of players (2–9), blinds (`0.5/1`), default stack.
2. Each hand:
   - your position (the default rotates one seat each hand) and your stack
   - first hand only: each opponent's stack, asked seat by seat clockwise from your left (Enter = default), and optional types (`CO fish BB lag`)
   - your cards (`AhKd`, `ahkd`, `10h 9h` — any case)
3. Enter each opponent's action in order. When it's your turn you get the advice, then type what you did.
   If it differs from the book line, a short coach note tells you.
4. Enter the flop, the turn and the river when asked. At showdown you can enter opponents' cards to compare hands.
5. The table is remembered: the winner gets the pot and stacks/types carry over. Opponent stacks and types are
   only asked on the first hand. Between hands the coach asks about new players (`CO 200`), players who left
   (`UTG`) and stack/type changes (`BTN 250 SB fish`).

### Input

| Input | Meaning |
|---|---|
| `f` `x` `c` | fold, check, call |
| `6`, `18` | bet 6, raise **to** 18 (street total); `3bb` also works |
| `a` | all-in |
| `undo` | take back the last action or board card |
| `type CO fish` | set an opponent's type mid-hand (`fish`, `tag`, `lag`, `unknown`) |
| `help`, `quit` | |

## How it decides

Opponent types (`tag`, `lag`, `nit`, `fish`, `station`, `maniac`, `whale`, `unknown` = tag) stand for typical
HUD stats from Clarke's stat tables (fold to 3-bet, fold to c-bet, ...), which the rules below use.

**Preflop** (Clarke ch.2-3, 6, 10-11, 14). The charts are transcribed from the book's figures:
- **Opening:** one chart per position (UTG ~11%, HJ 15.5%, CO, BU, SB). They switch to the wider "fish hunting" charts with a fish in the blinds, the CO-vs-nit-button chart, or the defensive charts with light 3-bettors behind. Sizes are 3x from early position, 2.5x from the CO and SB, and 2x from the BU vs regs (3x vs fish).
- **Isolating limpers:** the ISO triangle (frequent strength, fold equity, position), sized 3bb + 1bb per limper + 1bb out of position. Otherwise limp behind or fold.
- **Facing an open:** cold-call charts by matchup, BB defence by open size, SB flat-or-3-bet rules. 3-bets are polar vs regs who fold ≥50% (value + blocker bluffs at ~1.25:1) and linear vs fish, sized from the book's table.
- **Facing a 3-bet:** 4-bet/call, call and 4-bet/fold ranges, including squeezes and cold 3-bets. A passive fish's 3-bet is respected; a short 3-bettor is answered with shove-or-fold.
- **Set mining** needs ~10x the call behind. At 200bb+ out of position, flat instead of 3-betting.

**Postflop.** The coach classifies your hand into five tiers (air, weak, medium, strong, monster), detects draws,
counts outs (risky outs count half), grades the board into Clarke's five textures and estimates each opponent's
range from position, type and every action. A Monte Carlo run gives your equity vs that range and vs the part that
would call a bet. Then:

| Rule | Source |
|---|---|
| Light c-bet when the factors add up: texture, equity, fold equity, showdown value, opponents, backdoors, position | Clarke §4.1 Fig 19 |
| C-bet size: 1/2 pot dry, 3/5-2/3 semi-wet, 2/3-pot wet; 1/2 in 3-bet pots; vs fish big with value, small with air | Clarke §4.2, §13 |
| Value bet when ahead of the *calling* range; slowplay only in special spots; bigger vs fish (inelastic) | Clarke ch.5 |
| Stable showdown value checks (pot control) | Clarke Fig 21 |
| Facing a bet: required equity vs equity, discounted out of position and for vulnerable hands ("ghost equity") | Clarke §7.1, §8.1 |
| Draws: next-card odds plus realistic implied odds (more vs passive fish) | Clarke §8.2 |
| Raise strong/weak draws vs folding regs, call medium draws; slowplay sets in position on dry boards vs regs | Clarke §8.1-8.2 |
| Donk bets: defend wider; min-donk rule vs fish | Clarke §8.4 |
| River bluff-catching: does he value bet worse, can he have air, does his line make sense? | Clarke §7.1 |
| Double barrel, delayed c-bet, turn probe, triple barrel with blockers | Clarke §12.1-12.4 |
| Low SPR + strong hand → get it in; 200bb+ deep → careful with one pair | Clarke ch.14, S&M |
| Fold one pair to a turn/river raise from a solid player; limped pots | Vosti ch.8, ch.15 |

## Limitations

- The advice is a teaching aid built from simple rules plus estimated ranges. It is not a solver.
- Player types stand in for HUD stats. Some of Clarke's matchup charts are applied to similar spots.
- Side pots are not modeled.
- Equity is a Monte Carlo estimate (±1–2%) against *guessed* ranges. Tag opponents' types to improve it.
