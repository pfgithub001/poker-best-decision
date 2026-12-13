# NLHE Coach — User Manual

NLHE Coach follows a no-limit Hold'em hand with you, one action at a time. Each time it is your turn, it
tells you the play the books recommend, **explains why**, and shows the numbers behind it. You then make
your own decision. The aim is to build good habits until you no longer need the coach.

The main book is Peter Clarke's *The Grinder's Manual* (6-max cash games): its preflop charts, c-bet and
value-bet rules, defence against bets, 3-bet strategy and stack-depth adjustments. Bill Vosti's *How to Beat
NLHE 6-max Cash Games* and Sklansky & Miller's *No Limit Hold 'em: Theory and Practice* fill the gaps.

---

## 1. Starting the program

From the project folder:

```sh
python -m poker_coach
```

Optional: install it once to get a `poker-coach` command that works from any folder.

```sh
uv tool install --editable .
poker-coach
```

To leave, type `quit` (or `q`) at any prompt, or press Ctrl+D.

### 1.1 Graphical table

```sh
python -m poker_coach.gui      # or: poker-coach-gui
```

A 6-seat table in a window, laid out like an online poker client. You always sit at the bottom.
Play goes clockwise: bottom → left → top → right. Here the coach **plays your turns for you**:
you only enter what the others do.

| When | What you do |
|---|---|
| Between hands | **Click** a seat to sit it in or out. **Right-click** a seat to set its stack, its type (fish/station/maniac/whale/tag/lag/nit) or to move the **BTN** there. The blinds are in the top bar. |
| Deal | **Space**. Positions (UTG, CO, BTN…) come from the active seats and the BTN. |
| Your cards | Type them, e.g. `as3c`, and press **Enter**. |
| Opponent's turn | The seat to act is outlined in yellow. Type `f`, `x`, `c`, `r 12` (raise to 12), `12`, `3bb` or `a` and press **Enter**, or use the buttons. |
| Your turn | The coach's move is played automatically. The *Coach* panel shows the reasons and the numbers. |
| Board | Type the flop (`kd7h2c`), then the turn and the river, each followed by **Enter**. If you folded, the board is skipped: keep entering the others' actions. |
| End of the hand | **Click the winner.** For a split pot, **Shift-click** each winner, then press **Enter**. If everyone else folds, the pot is awarded on its own. |
| Undo | **Left arrow** (when the entry box is empty) or **Ctrl+Z**. Each press takes back one step: an action, a board card, the winner, your cards, the deal. Your automatic moves are taken back together with the step before them, so they are not replayed at once. |

After each hand the stacks carry over and the BTN moves to the next active seat. A seat with no chips sits out until
you give it a stack. As in the terminal version, side pots are not modeled.

---

## 2. Session setup (asked once)

| Prompt | What to type | Default (press Enter) |
|---|---|---|
| Number of players at the table (2-9) | how many players were dealt in | `6` |
| Blinds (small/big) | e.g. `0.5/1`, `1/2`, `0.02/0.05` | `0.5/1` |
| Default stack in chips | the usual stack at the table, e.g. `100` or `100bb` | 100 big blinds |

All amounts are entered in **chips**, the same numbers you see at your table. The coach also shows them in
big blinds (bb).

---

## 3. Starting a hand

### 3.1 Your position

The coach lists the seats in the order they act before the flop. Type the number or the name:

| Players | Seats (first to act → last) |
|---|---|
| 2 | BTN, BB |
| 3 | BTN, SB, BB |
| 4 | CO, BTN, SB, BB |
| 5 | HJ, CO, BTN, SB, BB |
| 6 | UTG, UTG+1, CO, BTN, SB, BB |
| 7 | UTG, MP, HJ, CO, BTN, SB, BB |
| 8 | UTG, UTG+1, MP, HJ, CO, BTN, SB, BB |
| 9 | UTG, UTG+1, UTG+2, MP, HJ, CO, BTN, SB, BB |

- **UTG** ("under the gun"): first to act. Play your tightest range here.
- **MP / HJ**: middle seats ("hijack").
- **CO** (cutoff) and **BTN** (button): late position. They act last after the flop, which is where most of the money is won.
- **SB / BB**: small blind and big blind. These seats pay forced bets and play out of position after the flop, so play tight here.
- **Heads-up (2 players):** the button also posts the small blind.

From the second hand on, the default moves you one seat to your right, the way the button would move. Press
Enter if that's correct. If you pick another seat, everyone else moves with you (the seating order is kept).

### 3.2 Stacks and opponent types

| Prompt | Example | Notes |
|---|---|---|
| Your stack | `100`, `250`, `80bb` | Enter = the default stack |
| Opponent stacks | `UTG stack [100]: 250` | Asked seat by seat, starting with the player on your left and going clockwise. Enter = the default stack; `undo` goes back one seat |
| Opponent types | `CO fish BB lag` | Optional. Enter = all unknown (see section 6) |

Opponent stacks and types are asked **only on the first hand**. After that the coach remembers the table (see 3.4).

### 3.3 Your cards

Type your two hole cards, e.g. `AhKd` or `ahkd` (see section 4).

### 3.4 Between hands: the table is remembered

The coach keeps every player's stack and type from hand to hand:
- The winner gets the pot. When everyone else folds this is automatic; otherwise the coach asks
  `Pot of 24 won by` — type a position (`CO`), `you`, or several positions for a split pot. Enter accepts the
  suggestion (the best hand shown at showdown).
- If you fold, the coach keeps asking for the others' actions (with no advice and no board cards), so every stack stays right.
  If the hand then goes to showdown, it doesn't ask for cards: it lists the players left by seat number, counted
  clockwise from you (`Pot of 14.5 won by — 2) CO  5) BB  (s = split)`). Type the number, or `s` to split
  (`s 2 5` splits between those seats only).
- A player who loses all their chips is assumed to rebuy for the default stack.
- Types set mid-hand with `type CO fish` are kept.

After "Next hand?" the button moves and the coach shows the table for the next hand, then asks:

| Prompt | Example | Notes |
|---|---|---|
| New players? | `CO 200`, `HJ 150 UTG 100` | Position the new player will have **at the bigger table**, and stack. Max 9 players |
| Anyone left? | `UTG`, `UTG HJ` | Positions on the table just shown. You can't leave; at least 2 players stay |
| Stack/type changes? | `BTN 250 SB fish` | A number changes a stack, a type word changes the type |

Enter skips each one. When players join or leave, the position names change to match the new table size
(e.g. 6 → 7 players adds MP and HJ); everyone keeps their seating order.

---

## 4. Writing cards

A card is its **rank** followed by its **suit**.

| Rank | `2`–`9` | `T` or `10` | `J` | `Q` | `K` | `A` |
|---|---|---|---|---|---|---|
| Card | 2–9 | Ten | Jack | Queen | King | Ace |

| Suit | `c` | `d` | `h` | `s` |
|---|---|---|---|---|
| | ♣ clubs | ♦ diamonds | ♥ hearts | ♠ spades |

Examples:
- `AhKd` = A♥ K♦
- `10h 9h` or `Th9h` = T♥ 9♥
- Flop `9h5s2c` = 9♥ 5♠ 2♣
- Turn or river: a single card, e.g. `Kd`

Upper or lower case both work — `ahkd`, `qc jc`, `tc9s` are fine — and spaces or commas are optional. If you type a card twice, or a card that is
already in your hand or on the board, the coach tells you and asks again.

---

## 5. Entering actions

The coach asks every player in turn order. The prompt shows the player's stack and the options available:

```
  CO (stack 100) — to call 1: f / c / <raise to> / a:
```

| Type | Action | Example |
|---|---|---|
| `f` | fold | |
| `x` | check (when nothing to call) | |
| `c` | call | |
| `<number>` | bet that amount, or raise **to** it if there is already a bet | `6`, `18` |
| `a` | all-in | |

- **"Raise to" means the total for this street**, not the extra amount. If someone bets 6 and you want to make it 18 in total, type `18`.
- You can write amounts in big blinds: `3bb`.
- A bet bigger than a player's stack becomes all-in.
- If an action isn't allowed, you get a message and can try again, e.g. "Can't check: 8 to call" or "Minimum raise is to 4".

---

## 6. Opponent types

Tagging opponents makes the coach's guess of their hands better, and it changes the advice. The types follow
Clarke's player types (ch.2-3: regs, nits and four kinds of fish). The coach doesn't ask for HUD stats; each type
stands for typical values (VPIP/PFR, fold to 3-bet, fold to c-bet, ...) taken from the book's stat tables.

| Type | Who they are (typical VPIP/PFR) | How the advice changes |
|---|---|---|
| `tag` | Solid regular, ~23/19 | Ranges come from the charts. Polar 3-bets (value + blocker bluffs) because he folds ~55% to 3-bets. His turn/river raises and three-street barrels are respected |
| `lag` | Aggressive regular, ~28/23, 3-bets light | Wider ranges with more bluffs. You open tighter in front of him (defensive charts), 3-bet him linear, and call down more vs lines that make no sense for value |
| `nit` | Very tight regular, ~16/11 | Tight ranges. Steal more from him: wider CO opens when he's on the button, and his check-backs are weak, so you probe more |
| `fish` | Fit-or-fold fish, ~40/8 (Clarke type A) | You open wider and bigger when he's in the blinds, isolate his limps, c-bet a lot (small with air, big with value), and never semibluff him on a blank turn |
| `station` | Calling station, ~65/5 (type B) | No bluffs at all. Value bet thinner and bigger. Isolate him only with stronger hands |
| `maniac` | Aggressive fish, ~45/35 (type C) | 3-bet him linear for value, don't c-bet air into him, call down with showdown value and let him bluff |
| `whale` | Very loose passive player, ~85/10 (type D) | Isolate him with almost anything in position and play straightforward value |
| `unknown` | Default | Treated as `tag` (Clarke §10.3: assume a reg) |

You can set types when a hand starts (`CO fish BB lag`), or at any prompt during the hand:

```
type BTN fish
```

---

## 7. Reading the advice

At your turn the coach prints a box like this one:

```
──── YOUR TURN · RIVER · K♥ 6♥  on  Q♣ 8♦ 2♠ 3♥ 7♥ ────
  Pot:               20.5 (20.5bb)
  To call:           4 → pot odds 16%
  Equity:            5% vs estimated range
  Hand:              no pair [air]
  Board:             dry
  Stacks:            effective 92 (92bb), SPR 5.6 (at start of street)
  Range:             BB: FISH call ~52%, checks flop, calls flop, checks turn, bets river, → ~18% of hands
  >>> FOLD
    • You need 16% to call but have 5% vs estimated range. [Clarke §7.1 / §8.1 Fig 41]
```

| Line | Meaning |
|---|---|
| **Pot** | Chips in the middle, including bets made on this street |
| **To call → pot odds** | What you must put in, and the share of the final pot that represents. Calling makes money when your equity is above it |
| **Equity** | How often you win (ties split) against the hands the opponents probably hold. It is a simulation, accurate to about ±1–2%. When you could bet, it also shows your equity against the hands that would *call* a bet: a value bet needs more than 50% of that (Clarke §5.1). When you face a bet on the flop or turn out of position, or with a vulnerable hand, the coach discounts your equity because you won't always get to showdown ("ghost equity", Clarke §8.1) |
| **Hand [tier]** | What you have and its strength: air, weak, medium, strong or monster. Draws are listed too |
| **Board** | Clarke's five textures: bone-dry (K72 rainbow), dry, semi-wet, wet, soaking (QJT two-tone, monotone and connected). Drier boards get more and smaller c-bets; wetter boards fewer and bigger ones |
| **Outs** | Cards that improve you to a straight or better. "Risky" outs may also complete someone else's hand. The rule of 4 (flop) and rule of 2 (turn) estimate your chance of hitting |
| **Stacks / SPR** | The effective stack (the most you can win or lose) and the stack-to-pot ratio. A low SPR (≤3) with a strong hand means you are committed |
| **Range** | How each opponent's hand range was estimated: type, preflop line, each action since, and the share of all hands that remains |
| **>>> ACTION** | The recommendation. Bets and raises include a size ("to" amount and % of the pot) |
| **• reasons** | Why, with the source in brackets: *Clarke §x / Fig y* = *The Grinder's Manual*, *Vosti* = *How to Beat NLHE 6-max*, *Sklansky & Miller* = *NLHE Theory and Practice* |
| **Plan** | (sometimes) What to do on later streets |

After you act, a **Coach** note appears if you did something different from the advice, or if your bet size
was far from the suggested one. Treat it as a prompt to re-read the reasons and check the result at showdown.
It doesn't mean you were wrong.

---

## 8. Board cards, end of hand, showdown

- When a betting round ends, the coach asks for the next board cards: the flop (3 cards), then the turn (1), then the river (1).
- After an all-in, when no more betting can happen, you can press Enter to skip the remaining cards.
- The hand ends when:
  - everyone but one player folds
  - the river betting finishes
- **If you fold**, keep entering the other players' actions until the hand ends. The coach doesn't ask for the board cards.
  You get no advice, but the chips they put in are tracked so the stacks are right for the next hand.
- **Showdown:** type each opponent's cards to see who won, or press Enter if they mucked or you didn't see them.
  Then confirm who won the pot (see 3.4) so the stacks carry over to the next hand.
  If you folded, just type the winner's seat number or `s` for a split (see 3.4).
- After the hand, press Enter for the next one, or `q` to quit.

---

## 9. Commands (work at any prompt)

| Command | Effect |
|---|---|
| `undo` / `u` | Take back the last action or board card. Repeat to go further back |
| `type <seat> <type>` | Set an opponent's type, e.g. `type CO fish` |
| `help` / `?` | Show the quick reference |
| `quit` / `q` | Exit |

---

## 10. Worked example

6 players, blinds 0.5/1, everyone with 100. You are on the button with K♥6♥, and the BB is a known fish.

**Setup and preflop**

```
Number of players at the table (2-9) [6]:            ⏎
Blinds (small/big) [0.5/1]:                          ⏎
Default stack in chips [100]:                        ⏎
Your position [BTN]:                                 ⏎
Your stack [100]:                                    ⏎
Opponent stacks (Enter = 100):
  UTG stack [100]:                                   ⏎   (same for UTG+1, CO, SB, BB)
Opponent types (...):                                BB fish
Your cards (e.g. AhKd or ahkd):                      kh6h
  UTG ... f      UTG+1 ... f      CO ... f

──── YOUR TURN · PREFLOP · K♥ 6♥ ────
  >>> RAISE to 3 (3bb)
    • K6s is in the BU opening chart (~48% of hands): open-raise, 3x to target the fish in the blinds. [Clarke §2.3-2.7]
You: 3          SB: f          BB: c
```

Against regs in the blinds the button opens to 2bb. With a fish in the BB, Clarke opens bigger to play a bigger pot
against him.

**Flop Q♣ 8♦ 2♠.** The BB checks.

```
  Equity:            33% vs estimated range, 27% vs the hands that would call a bet
  Board:             bone-dry
  >>> C-BET 2.5 (~40% pot)
    • Light c-bet. For: bone-dry board, fold equity ~60%, no showdown value to protect, heads-up, in position. [Clarke §4.1 Fig 19 light c-bet factors]
    • Size: small with air vs a fit-or-fold fish: he folds his misses to any size (§4.2). [Clarke §4.2]
You: 2.5          BB: c
```

**Turn 3♥.** The BB checks.

```
  >>> CHECK (give up)
    • Vs fish, bet the turn for value only — don't bluff a non-scary turn. [Clarke §12.1 / §13]
You: x
```

**River 7♥.** The BB bets 4 into 10.5:

```
  To call:           4 → pot odds 22%
  Equity:            4% vs estimated range
  >>> FOLD
```

**The lesson.** The fit-or-fold fish folds most flops to a small bet, so the c-bet makes money even though you
have nothing. Once he calls, his range is real: stop bluffing, and fold when he bets. Tag him `station` instead
and the flop advice changes, because a station doesn't fold.

---

## 11. Getting the most out of it

1. **Decide before you read.** At each turn, choose your action first, then compare it with the `>>>` line.
2. **Read the cited chapter** every time a coach note appears. The bracket tells you where to look.
3. **Tag opponent types.** Even a rough `fish`/`station`/`lag`/`nit` tag improves the ranges and changes the advice in useful ways.
4. **Learn the charts.** Preflop mistakes carry into every later street. The advice always names the chart it used.
5. **Watch the numbers.** After a few sessions, pot odds and outs will start to feel natural (Clarke §7.1, Vosti ch.14).

---

## 12. Glossary

| Term | Meaning |
|---|---|
| **Open / open-raise** | The first raise preflop |
| **Limp** | Calling the big blind preflop instead of raising |
| **Isolate** | Raising over limpers to play heads-up, in position |
| **3-bet / 4-bet** | The re-raise preflop, and the re-raise of that |
| **C-bet** (continuation bet) | A flop bet by the player who raised preflop |
| **Double barrel** | Betting again on the turn after a called c-bet |
| **Set mining** | Calling with a small pair hoping to make three of a kind (about 1 in 8.5) |
| **Pot odds** | Call ÷ (pot + call): the equity you need to call profitably |
| **Implied odds** | Extra chips you expect to win later when you hit your draw |
| **Outs** | Unseen cards that improve your hand |
| **Equity** | Your share of the pot if all the cards were dealt out |
| **SPR** | Stack-to-pot ratio. Low = committed, high = play big pots only with big hands |
| **Pot control** | Checking a medium hand to keep the pot small |
| **Semibluff** | Betting a draw: you win if they fold, or by hitting |
| **Value bet** | Betting so that worse hands call |
| **In / out of position** | Acting after / before your opponent after the flop |
| **TAG / LAG / nit / fish** | Tight-aggressive, loose-aggressive and very tight regulars; weak loose player (see section 6 for the fish subtypes) |
| **Polar / linear 3-bet** | Polar: value hands plus blocker bluffs, calling the middle (vs players who fold to 3-bets). Linear: the top of your range only, for value (vs players who don't fold) |
| **Squeeze** | A 3-bet after a raise and one or more calls |
| **Donk bet** | A bet into the preflop raiser by the player who called preflop |
| **Delayed c-bet / probe** | Betting the turn after the flop was checked through: as the raiser / as the caller |
| **Blocker** | A card in your hand that makes some of the opponent's hands impossible (e.g. an ace blocks AA and AK) |
| **ISO (isolation raise)** | A raise over limpers to play heads-up with a weak player |
| **Fold equity / RFE** | How often the opponent folds / how often he must fold for a bluff to break even (risk ÷ (risk + pot)) |

---

## 13. Limitations

- The coach is a **teaching aid built from the books' rules**, not a solver. It can be wrong in unusual spots.
- Equity is computed against *estimated* ranges. When those guesses are off, the numbers are off too.
- Side pots are not modeled.
- At 7–9 player tables, the extra early seats use a tighter UTG chart. That is an extension of the 6-max book, not taken from it.
- Clarke's lines depend on HUD stats. Here each player type stands for typical stats, so a real opponent may differ.
- Some of Clarke's charts are for one specific matchup (e.g. the polar 3-bet chart BU vs HJ). The coach applies
  them to similar spots, and the isolation "frequent strength" ladder is an approximation of a qualitative chapter.
