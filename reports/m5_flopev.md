# M5: what real postflop play pays at the flop, against Baseline v2's formula (2026-12-13)

The owner approved this measurement after the 1B-deal comparison (`reports/m5_trial.md`, section 6). It answers three questions:
- For each main kept line, what does each seat get from real postflop play against what Baseline v2's frozen flop formula (v0.1) paid?
- What does the BTN get for limping against raising first in?
- How much training did the BB's postflop play get in BTN-vs-BB raised and limped pots?

Everything uses the trial's 1B-deal strategy (`data/m5-trial`, 999,993,600 deals, plain average). The tool is `tools/m5_flopev.py`, the numbers are in `reports/m5_flopev.json`, and the log is in `data/m5-flopev.log`.

## In short

- **Real play pays the out-of-position preflop caller much less than the formula did.** This holds in every main line.
  - **Single-raised pots:** the BB keeps 85–86% of its equity against any opener; the formula gave 93%. That is 0.24–0.27 bb less for the BB every time it calls and sees the flop.
  - **Limped pots where the BB checks** (heads-up, out of position): the BB keeps 70–74% against the formula's 90–92%. In 3-way limped pots it keeps 71–78% against 92–93%.
  - **Where the out-of-position player has the initiative**, real play and the formula agree at about 100%. Examples: SB raises and BB calls; BB raises a limper and gets called.
- **So the trial's lower BB defence and higher limping follow from real postflop play.** They are not a fault of the frozen value. Baseline v2 paid the out-of-position caller too much and the in-position aggressor or limper too little, so its BB defence (66% calls against a BTN open) is not a target the trial should be expected to reach.
- **The BTN's mix is in balance with its own values.**
  - Hands that limp get **+0.30 bb** for limping and +0.14 bb if they raised instead.
  - Hands that raise get **+0.84 bb** for raising and +0.65 bb if they limped instead.
  - Each group is taking the better option, so limping 21% is what this game rewards, not a hang-up of training.
- **BB training.**
  - In **raised** BTN-vs-BB pots, a typical BB spot gets about 70% of the updates a typical BTN spot gets. The realization gap is clear there anyway, so it is most likely real.
  - In **limped** pots, the BB gets only about a quarter of the BTN's updates. Part of the larger limped-pot gap may be under-training, and this measurement cannot separate how much.

## 1. Flop value by line: real play against the formula

How to read the table:
- Each row is a kept line, with how often it is reached under the trial's play.
- For each seat, three shares of the pot at the flop:
  - **equity:** all-in equity over 4 boards, no adjustment;
  - **formula:** Baseline v2's frozen flop value, realization factor v0.1;
  - **real:** what the trial's postflop play actually paid.
- In brackets, real and formula as a share of equity: the **realization rate**.
- The last figure is real minus formula, in bb per time the line is reached, with a 95% interval (statistical confidence).
- 40M deals were played out with every seat drawing from the average strategy. Real play and the formula are measured on the same cards.

| Line (preflop) | Pot | Reach | Out of position | In position |
|---|---|---|---|---|
| SB/BB: SB limps, BB checks | 2.0 | 6.6% | SB 53.6 / 51.8 / 51.5 (96% vs 97%) | BB 46.4 / 48.2 / 48.5 (104% vs 104%) · ±0.01 bb |
| SB/BB: SB raises 3, BB calls | 6.0 | 4.9% | SB 55.3 / 54.1 / 54.8 (99% vs 98%) | BB 44.7 / 45.9 / 45.2 (101% vs 103%) · −0.05 bb |
| **BB/BTN: BTN limps, SB folds, BB checks** | 2.5 | 3.6% | **BB 43.5 / 39.9 / 32.4 (74% vs 92%)** | BTN 56.5 / 60.1 / 67.6 (120% vs 106%) · BB −0.19 ± 0.01 bb |
| BB/CO: CO limps, BB checks | 2.5 | 2.9% | BB 42.1 / 38.4 / 30.4 (72% vs 91%) | CO (120% vs 106%) · BB −0.20 bb |
| BB/HJ: HJ limps, BB checks | 2.5 | 2.4% | BB 41.1 / 37.3 / 28.7 (70% vs 91%) | HJ (121% vs 107%) · BB −0.21 bb |
| BB/UTG: UTG limps, BB checks | 2.5 | 2.4% | BB 40.7 / 36.8 / 28.8 (71% vs 90%) | UTG (120% vs 107%) · BB −0.20 bb |
| **BB/BTN: BTN raises 3.5, BB calls** | 7.5 | 2.3% | **BB 44.1 / 41.2 / 38.1 (86% vs 93%)** | BTN 55.9 / 58.8 / 61.9 (111% vs 105%) · BB −0.24 ± 0.03 bb |
| BB/CO: CO raises, BB calls | 7.5 | 2.1% | BB 43.5 / 40.5 / 37.1 (85% vs 93%) | CO (111% vs 105%) · BB −0.25 ± 0.03 bb |
| BB/HJ: HJ raises, BB calls | 7.5 | 1.8% | BB 43.0 / 40.0 / 36.6 (85% vs 93%) | HJ (111% vs 105%) · BB −0.26 ± 0.04 bb |
| BB/UTG: UTG raises, BB calls | 7.5 | 1.6% | BB 42.6 / 39.6 / 36.0 (85% vs 93%) | UTG (112% vs 105%) · BB −0.27 ± 0.04 bb |
| SB/BB: SB limps, BB raises 3, SB calls | 6.0 | 1.8% | SB 45.6 / 42.8 / 38.1 (83% vs 94%) | BB (114% vs 105%) · SB −0.28 ± 0.03 bb |
| BB/BTN: BTN limps, BB raises 3.5, BTN calls | 7.5 | 0.8% | BB 55.4 / 54.3 / 55.7 (101% vs 98%) | BTN (99% vs 103%) · BB +0.11 ± 0.06 bb |
| SB/BTN: BTN limps, SB raises 4, BTN calls | 9.0 | 1.3% | SB 55.4 / 54.5 / 56.0 (101% vs 98%) | BTN (99% vs 102%) · SB +0.13 ± 0.04 bb |
| SB/BTN: BTN raises 3.5, SB calls | 8.0 | 0.6% | SB 46.5 / 44.4 / 41.2 (89% vs 95%) | BTN (110% vs 104%) · SB −0.25 ± 0.07 bb |
| CO/BTN: CO limps, BTN raises 4.5, CO calls | 10.5 | 0.8% | CO 45.3 / 43.7 / 39.1 (86% vs 96%) | BTN (111% vs 103%) · CO −0.49 ± 0.06 bb |
| SB/BTN: BTN raises, SB 3-bets 11.5, BTN calls | 24.0 | 0.5% | SB 56.3 / 56.1 / 60.9 (108% vs 100%) | BTN (89% vs 100%) · SB +1.15 ± 0.10 bb |

**3-way limped pots** (SB and BB out of position to the limper):

| Line | Pot | Reach | SB | BB | Limper |
|---|---|---|---|---|---|
| BTN limps, SB limps, BB checks | 3.0 | 2.2% | 90% vs 96% | **78% vs 93%** (−0.13 bb) | 126% vs 109% (+0.19 bb) |
| CO limps, SB limps, BB checks | 3.0 | 1.6% | 89% vs 96% | 75% vs 93% (−0.15 bb) | 128% vs 109% (+0.22 bb) |
| UTG limps, SB limps, BB checks | 3.0 | 1.3% | 88% vs 95% | 71% vs 92% (−0.18 bb) | 130% vs 109% (+0.25 bb) |
| HJ limps, SB limps, BB checks | 3.0 | 1.3% | 88% vs 96% | 72% vs 92% (−0.17 bb) | 129% vs 109% (+0.24 bb) |

**The pattern.** The formula's factor depends on the hand and on position only. Real play also depends on **who had the initiative** and on **range shape**:
- **Out of position after calling or checking:** 70–89% of equity in real play, against the formula's 90–97%.
- **Out of position with the initiative:** about 100–108%, the same as or above the formula.
- **In position against a passive player:** 110–130%, against the formula's 103–109%.

The gap is largest in limped pots, where the stacks are deep against the pot (about 11–12 times the pot behind) and the BB's checked range is the widest.

## 2. BTN first in: limping against raising

When UTG, HJ and CO fold, that spot comes up on 43% of deals. For the same cards, each BTN action was played out separately, with the rest of the hand drawn from the average strategy. Values are in bb per hand, net of what the BTN puts in, with 95% intervals (statistical confidence):

| Hands that… (share) | Fold | Limp | Raise 3.5 |
|---|---|---|---|
| fold (57.3%) | 0 | −0.682 ± 0.005 | −0.812 ± 0.007 |
| **limp (21.2%)** | 0 | **+0.297 ± 0.010** | +0.142 ± 0.011 |
| **raise (21.5%)** | 0 | +0.645 ± 0.010 | **+0.838 ± 0.012** |

Each group is better off with what it does:
- the limpers by 0.16 bb a hand;
- the raisers by 0.19 bb a hand;
- the folders by 0.68 bb against limping.

Given everyone else's play, the BTN's split between limping and raising is in balance, not stuck. The limp is worth it because of the limped-pot values in section 1: the BTN keeps about 120% of its equity when the BB checks.

## 3. How much the BB's postflop play has been trained

Two counts for each seat in each line:
- **Entries:** how often that seat's own training walk entered the line, per deal, over the whole 1B-deal run (the solve's own counts).
- **Updates for a typical spot:** updates per information set, weighted by how often each one is updated, so it describes the spots this seat actually trains in. This comes from a 20M-deal counting run at the saved regrets (thrown away afterwards), scaled to 1B deals at today's play rates.

**How a seat gets trained.** A seat's postflop play in a line is trained whenever the *other* players' sampled actions lead there; its own preflop choice doesn't matter, because a walk tries all of its own actions. So the BB's tables in the BTN-raised pot grow with how often the BTN raises. They don't depend on how often the BB calls.

| Line | Seat | Entries per deal | Flop | Turn | River |
|---|---|---|---|---|---|
| BTN raises 3.5, BB calls (pot 7.5) | **BB** | 7.4% | 6,700 | 22,300 | 35,100 |
| | BTN | 10.7% | 9,400 | 34,200 | 48,400 |
| BTN limps, BB checks (pot 2.5) | **BB** | 4.4% | 3,500 | 10,200 | 12,900 |
| | BTN | 16.4% | 13,500 | 47,500 | 48,900 |
| BTN limps, SB limps, BB checks (pot 3.0) | **BB** | 2.8% | 2,500 | 5,900 | 7,700 |
| | SB | 7.2% | 6,600 | 15,500 | 19,200 |
| | BTN | 10.4% | 10,100 | 34,400 | 44,900 |

The columns are updates per 1B deals for a typical spot.

- **Raised pot:** the BB trains at about 70% of the BTN's rate, and its realization is still 86% against the formula's 93%. A gap this size with training this even points to a real result of the game.
- **Limped pots:** the BB trains at 25–35% of the limper's rate. The BB's shortfall there (70–78%) may be partly under-training. The figures here cannot say how much.

## 4. What this means for the full solve

- **The three conditions set after the 300M trial assumed Baseline v2 was the target.** It is not, at least for BB defence and limping: its formula overpaid the out-of-position caller by 7–20 points of equity.
- **The trial's preflop is where real postflop play pushes it.** The BTN's own values agree.
- **The frozen value no longer looks like the main problem.**
  - It applies only to pots outside the kept lines, now 3.8% of deals and falling.
  - Those pots are mostly 4-way limped pots, where this table suggests the formula overpays the out-of-position players too.
  - It is worth fixing eventually, but it is not what holds the BB back.
- **The open question is the limped pots.**
  - The BB's flop play there is trained at a quarter of the limper's rate.
  - The limped-pot gap (70–78% realization) is the biggest single reason the BTN limps.
  - If part of it is under-training, the BTN limps somewhat too much.

**Options for the owner:**
1. **Change the yardstick and go on.** Judge the full solve by the six-seat check and by stability between checkpoints, not by distance from Baseline v2. Continue to 2B deals (about 2.5 h), then run the check (about 2 h).
2. **First test the limped pots for under-training (about 25 minutes).**
   - Run the best-response check for the BB alone at 1B deals.
   - Then play the BB's best-response changes again on fresh deals, keeping only the changes inside the limped lines. That needs a small addition: the same held-out test, with the changes elsewhere switched off.
   - A large gain there would mean the BB's limped-pot play is still weak. The fix would then be to train those spots more (sampling them more often), before the 2B run.
3. **Both:** option 2 first, then option 1 if the BB's gain in limped pots is small.

**My recommendation:** option 3. The 25-minute check either clears the way to the 2B run, or tells us the limped pots need more training first.

## 5. Update: the BB's best response at 1B deals, with the limped pots on their own (owner approved option 3, 2026-12-13)

**Method.**
- The same check as the six-seat check: 40M training deals, 40M held-out deals, eps 0.3.
- It was run for the BB on the trial's 1B-deal strategy. Tool: `tools/m5_bbcheck.py`. Results: `reports/m5_bbcheck.json`. Log: `data/m5-bbcheck.log`.
- The BB's best-response changes were then played again on the same held-out deals, kept in one part of the game only, with the average everywhere else (`plo/bestresponse.py`, `part_gain`).
- A small-game test confirms the split adds up: keeping every change reproduces the check exactly, and keeping none gives 0.
- Values are bb/100, held out, with 95% intervals (statistical confidence). Each is a lower bound on what the BB could win by changing its play there.

| BB's changes kept in… | Held-out gain | Information sets changed |
|---|---|---|
| **the whole game** | **0.02 ± 0.05** | 144,996 |
| preflop only | −0.01 ± 0.04 | 10,903 |
| postflop, limped pots (15 lines) | 0.018 ± 0.017 | 47,834 |
| — of which heads-up, checked behind one limper (4 lines) | 0.008 ± 0.016 | 43,152 |
| postflop, raised pots | 0.018 ± 0.025 | 86,259 |

**How this compares with 300M deals.**
- The BB's whole-game gain was 0.44 ± 0.05 bb/100 at 300M (priced 52%). It is 0.02 ± 0.05 at 1B (priced 58%; in-sample 0.07).
- So the BB's play improved a lot between 300M and 1B. And the check could find a leak of the 300M size, but finds none now.

**The limped pots.**
- Against the old formula, the BB gets about 0.20 bb less in each heads-up limped pot it checks behind in. Over the four such lines that is about 2.2 bb/100 (section 1; estimated EV).
- The check finds at most 0.04 bb/100 the BB could win back there: the top of the interval of 0.008 ± 0.016 is 0.024, and that of 0.018 ± 0.017 for all limped pots is 0.035.
- The check is a lower bound. In M1's exact subgames it found 9–21% of the true gain. Even if it found only a tenth here, what the BB could win back would be about 0.4 bb/100 at most, a small part of the 2.2 bb/100 gap.

**Conclusion.**
- The BB is not leaking heavily in limped pots from under-training, as far as this check can see.
- The low realization out of position after checking or calling is a result of real postflop play at this board memory and these bet sizes, not of training.
- The trial's lower BB defence and the BTN's limping stand as answers of this game.
- With the owner's agreement, the 2B solve is to be judged by the six-seat best-response check and stability between checkpoints, not by distance from Baseline v2.
