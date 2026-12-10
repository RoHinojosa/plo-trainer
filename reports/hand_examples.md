# How a hand is calculated: worked examples

These are sample hands from **Six-max PLO4 Preflop Baseline v1** (`data/baseline-v1`, see `reports/baseline_v1.md`). They show what the model does with a hand, start to finish. They are **not** GTO play: the model is preflop-only, the flop and later streets are replaced by a guessed value, and the betting options are cut down.

## The steps

1. **Deal.** Six players, 30bb each, blinds 0.5 / 1. Each player gets four cards.
2. **Find the hand's group.** The 270,725 possible four-card hands fall into 16,432 groups that differ only by suit labels. For example, A♠K♠Q♥J♥ plays the same as A♦K♦Q♣J♣. The strategy is stored per group.
3. **Each decision is drawn from the strategy's mix.** At every decision, the player's group has a mix, for example "limp 15%, raise 85%". The examples below pick one action at random by those weights and print the full mix next to it. Options are fold, call (or limp or check), and **one raise size: pot**. A raise to 60% of the stack or more becomes all-in. At most two players may call a raise.
4. **Score the end of the hand.** There are three ways a hand can end:
   - **Everyone else folds:** the last player takes the pot.
   - **All-in before the flop:** the pot is split by **equity**, each player's share of the pot over all possible boards. For example, 34.6% equity collects 34.6% of the pot.
   - **A flop is reached with betting still to come:** the hand stops at the flop, because the model plays no later streets. The pot is split by the **v0 flop value**: equity adjusted by a guessed **realization factor** (below).
5. **Net result** = what the player collects − what the player put in.

## The v0 flop value, step by step

Each live player gets a weight:

> weight = equity × (1 + (factor − 1) × fade)

The pot is then split in proportion to the weights.

- **Factor** comes from a fixed table (`config.toml`), by position after the flop and by how often the hand makes the nuts:

  | | Rarely makes the nuts | Middle | Often makes the nuts |
  |---|---|---|---|
  | Out of position | 0.80 | 0.90 | 1.05 |
  | In position (last to act after the flop) | 0.95 | 1.05 | 1.15 |

  A hand's tier depends on how often it makes a top-1% hand on 400 sample flops; each tier holds a third of all hands. The numbers in the table are **guesses**, not measured. This is the least trusted part of the whole model.
- **Fade** shrinks the adjustment when little money is left behind: fade = stack-to-pot ratio ÷ 3.5, capped at 1. With shallow stacks, the money goes in sooner and position matters less.

### Worked example (Hand A below)

CO raises to 3.5; SB and BB call. The pot is 10.5bb and each player has put in 3.5bb, so 26.5bb is left behind.

- Stack-to-pot ratio: 26.5 ÷ 10.5 = 2.52. Fade: 2.52 ÷ 3.5 = **0.72**.
- After the flop the SB acts first, then the BB, then the CO. So **CO is in position**, and SB and BB are out of position.
- All three hands are in the "often makes the nuts" tier.
- Equity over 4,000 random boards (with the folded players' cards removed): CO 25.8%, SB 41.4%, BB 32.8%.

| | Factor | Adjusted factor 1 + (factor − 1) × 0.72 | Weight = equity × adjusted factor | Share of weights | Collects (× 10.5bb) | Net (− 3.5bb) |
|---|---|---|---|---|---|---|
| CO | 1.15 | 1.108 | 0.2859 | 27.1% | 2.85bb | −0.65bb |
| SB | 1.05 | 1.036 | 0.4289 | 40.7% | 4.27bb | +0.77bb |
| BB | 1.05 | 1.036 | 0.3398 | 32.2% | 3.38bb | −0.12bb |

Position moves about 1.3 points of the pot to the CO, so its share is 27.1% against 25.8% equity. The SB has the best equity and still comes out ahead.

**Check:** I recomputed this three-way equity separately on 60,000 boards and got CO 26.1%, SB 40.7%, BB 33.2%, within half a point of the 4,000-board figures.

**During solving** the same formula is used, but with 4 random boards per training deal instead of 4,000. That is noisy on any one deal, but correct on average over the 1.8 billion deals.

## Example hands

Each "Example runout" line shows one random board, for illustration only. The model never uses it; it scores by equity over all boards.

### Hand A: CO opens, both blinds call (the worked example)

```
Hand 4 (strategy: data/baseline-v1, plain average)
Seats and hands:
  UTG  5h 6h 9d Jd
  HJ   2c 4h Jc Ks
  CO   8c Th Jh Qh
  BTN  3c 4c 9s Ac
  SB   4d 5c Qc Kd
  BB   7s 8s Ts Qd
Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.
  UTG fold         (this hand's mix: fold 98%, raise 3.5 2%)
  HJ  fold         (this hand's mix: fold 100%)
  CO  raise 3.5    (this hand's mix: limp 15%, raise 3.5 85%)
  BTN fold         (this hand's mix: fold 100%)
  SB  call         (this hand's mix: call 99%, raise 11.5 1%)
  BB  call         (this hand's mix: call 100%)
Flop reached with 10.5bb in the pot (betting still to come). The model stops here: no postflop play.
Pot shared by the v0 flop value:
  CO  equity  25.8%   collects  2.85bb   net  -0.65bb
  SB  equity  41.4%   collects  4.27bb   net  +0.77bb
  BB  equity  32.8%   collects  3.38bb   net  -0.12bb
Example runout (illustration only, not used by the model): Kh 5s 2s | Js | 7d  -> best hand at showdown: BB
```

### Hand B: SB raises, BB calls (heads-up, deep enough for the full factor)

The stack-to-pot ratio is 27 ÷ 6 = 4.5, above 3.5, so fade is 1 and the full factor applies. The SB is out of position with a middle-tier hand (factor 0.90). The BB is in position with a hand that rarely makes the nuts (0.95). Weights: SB 0.596 × 0.90 = 0.536, BB 0.404 × 0.95 = 0.384. So the SB collects 58.3% of the 6bb pot (3.50bb) on 59.6% equity.

```
Hand 1 (strategy: data/baseline-v1, plain average)
Seats and hands:
  UTG  2h 7h Ts Jd
  HJ   8d 9h Qs Kc
  CO   3c 7s Jh Qd
  BTN  2s 4s 6d Tc
  SB   6h 9s Kd Ah
  BB   2d 5c 9c As
Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.
  UTG fold         (this hand's mix: fold 100%)
  HJ  fold         (this hand's mix: fold 100%)
  CO  fold         (this hand's mix: fold 100%)
  BTN fold         (this hand's mix: fold 100%)
  SB  raise 3      (this hand's mix: limp 1%, raise 3 99%)
  BB  call         (this hand's mix: call 100%)
Flop reached with 6bb in the pot (betting still to come). The model stops here: no postflop play.
Pot shared by the v0 flop value:
  SB  equity  59.6%   collects  3.50bb   net  +0.50bb
  BB  equity  40.4%   collects  2.50bb   net  -0.50bb
Example runout (illustration only, not used by the model): 6s 7c 7d | 5d | 8h  -> best hand at showdown: SB, BB
```

### Hand C: BTN opens, SB 3-bets, BTN calls

```
Hand 2 (strategy: data/baseline-v1, plain average)
Seats and hands:
  UTG  2d 7s 9h Kc
  HJ   4c 5h 8c As
  CO   7h 8d Jc Qc
  BTN  2s 9d 9s Kd
  SB   Th Qd Kh Ks
  BB   2h 3s 8s Jd
Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.
  UTG fold         (this hand's mix: fold 100%)
  HJ  fold         (this hand's mix: fold 100%)
  CO  fold         (this hand's mix: fold 99%, limp 1%)
  BTN raise 3.5    (this hand's mix: fold 24%, limp 17%, raise 3.5 59%)
  SB  raise 11.5   (this hand's mix: raise 11.5 100%)
  BB  fold         (this hand's mix: fold 100%)
  BTN call         (this hand's mix: call 99%, all-in 30 1%)
Flop reached with 24bb in the pot (betting still to come). The model stops here: no postflop play.
Pot shared by the v0 flop value:
  BTN equity  27.5%   collects  6.50bb   net  -5.00bb
  SB  equity  72.5%   collects 17.50bb   net  +6.00bb
Example runout (illustration only, not used by the model): 6h 9c Js | 7c | 6s  -> best hand at showdown: BTN
```

### Hand D: a limped pot

```
Hand 2 (strategy: data/baseline-v1, plain average)
Seats and hands:
  UTG  3d 4h Qd Kh
  HJ   5s 7s 9d Ks
  CO   3s 6h Th Qs
  BTN  2s 3h 4c 7c
  SB   2d Jd Qc Ad
  BB   5d Jh Qh Ac
Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.
  UTG fold         (this hand's mix: fold 79%, limp 3%, raise 3.5 18%)
  HJ  fold         (this hand's mix: fold 100%)
  CO  limp         (this hand's mix: fold 61%, limp 22%, raise 3.5 17%)
  BTN fold         (this hand's mix: fold 100%)
  SB  limp         (this hand's mix: fold 4%, limp 94%, raise 4 1%)
  BB  check        (this hand's mix: check 100%)
Flop reached with 3bb in the pot (betting still to come). The model stops here: no postflop play.
Pot shared by the v0 flop value:
  CO  equity  47.5%   collects  1.43bb   net  +0.43bb
  SB  equity  25.2%   collects  0.75bb   net  -0.25bb
  BB  equity  27.3%   collects  0.82bb   net  -0.18bb
Example runout (illustration only, not used by the model): 8h 6c Kc | 9s | 6d  -> best hand at showdown: CO
```

### Hand E: four-way all-in before the flop

When the BB moves all-in, 28.5bb is already in the pot. If everyone calls, the BB needs about 25% equity to break even: it puts in 30 of a 120bb pot. With no betting left, the pot is split by equity alone. No realization factor applies.

```
Hand 7 (strategy: data/baseline-v1, plain average)
Seats and hands:
  UTG  6h 6s 9s Jd
  HJ   7d 9d Th Ac
  CO   3c Jc Qc Kd
  BTN  4s Tc Kc Ks
  SB   7h 8c 9h Jh
  BB   2h 3d 3s Ad
Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.
  UTG fold         (this hand's mix: fold 100%)
  HJ  raise 3.5    (this hand's mix: fold 12%, limp 6%, raise 3.5 82%)
  CO  fold         (this hand's mix: fold 100%)
  BTN raise 12     (this hand's mix: raise 12 100%)
  SB  call         (this hand's mix: fold 69%, call 31%)
  BB  all-in 30    (this hand's mix: fold 33%, call 2%, all-in 30 65%)
  HJ  call         (this hand's mix: fold 3%, call 97%)
  BTN call         (this hand's mix: call 100%)
  SB  call         (this hand's mix: call 100%)
Flop reached with 120bb in the pot (all-in, no betting left). The model stops here: no postflop play.
Pot shared by the v0 flop value:
  HJ  equity  15.3%   collects 18.41bb   net -11.59bb
  BTN equity  34.6%   collects 41.58bb   net +11.58bb
  SB  equity  24.7%   collects 29.60bb   net  -0.40bb
  BB  equity  25.4%   collects 30.42bb   net  +0.42bb
Example runout (illustration only, not used by the model): As Qd Qs | 7s | 5h  -> best hand at showdown: BTN
```

### Hand F: three-way all-in after a 4-bet

```
Hand 8 (strategy: data/baseline-v1, plain average)
Seats and hands:
  UTG  7h 9h Qd Kc
  HJ   2c 4s 5d Jc
  CO   6c 6d 9d Ac
  BTN  3s 6h 8h Jd
  SB   2d 3h Kd Ks
  BB   8c Th Jh Qh
Blinds: SB 0.5, BB 1. Stacks 30bb. Amounts are what the player has put in, in total.
  UTG fold         (this hand's mix: fold 99%, raise 3.5 1%)
  HJ  fold         (this hand's mix: fold 100%)
  CO  raise 3.5    (this hand's mix: fold 17%, limp 2%, raise 3.5 82%)
  BTN fold         (this hand's mix: fold 100%)
  SB  call         (this hand's mix: call 93%, raise 11.5 6%)
  BB  raise 14     (this hand's mix: fold 2%, call 96%, raise 14 2%)
  CO  call         (this hand's mix: fold 1%, call 97%, all-in 30 2%)
  SB  all-in 30    (this hand's mix: call 89%, all-in 30 11%)
  BB  call         (this hand's mix: fold 5%, call 95%)
  CO  call         (this hand's mix: call 100%)
Flop reached with 90bb in the pot (all-in, no betting left). The model stops here: no postflop play.
Pot shared by the v0 flop value:
  CO  equity  33.2%   collects 29.86bb   net  -0.14bb
  SB  equity  32.1%   collects 28.87bb   net  -1.13bb
  BB  equity  34.8%   collects 31.27bb   net  +1.27bb
Example runout (illustration only, not used by the model): Ad 3c 3d | 4h | 5s  -> best hand at showdown: SB
```

## Reproduce

```bash
.venv/bin/python tools/hand_history.py data/baseline-v1 --hands 4 --seed 7 --contested   # Hands A and D (hands 4 and 2)
.venv/bin/python tools/hand_history.py data/baseline-v1 --hands 3 --seed 3               # Hands B and C (hands 1 and 2)
.venv/bin/python tools/hand_history.py data/baseline-v1 --hands 400 --seed 11 --contested # Hands E and F (hands 7 and 8)
```

The equities use random boards, so a rerun on another machine may differ in the last digit.
