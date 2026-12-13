# M5 step C: the 300M-deal trial of the one-game solve (2026-12-13)

Step C of `reports/m5_plan.md`, approved by the owner on 2026-12-13. The game: preflop with the 112 kept lines' postflop trees attached (75.2% of Baseline v2's deals). The other pots keep Baseline v2's frozen flop value. Board memory as locked: 128 flop textures, 16 turn textures, river remembers the hand's own turn strength; 256 groups.

Branch `build/dcfr`. Raw numbers: `reports/m5.json` (solve log, visits, check) and `reports/m5_compare.json`. Saved solve: `data/m5-trial` (7.4 GB, resumable). Rerun: `tools/m5.py solve`, `tools/m5.py check`, `tools/m5_compare.py`.

## In short

- **The solve runs well.** 300M deals in about 41 minutes: 114,000–130,000 deals a second, 3 times the plan's estimate. Memory peaked at 11.0 GB, inside the 17 GB cap.
- **Each seat's best response** (held out, a lower bound; label: **statistical confidence**), in bb/100:

  | UTG | HJ | CO | BTN | SB | BB | Sum |
  |---|---|---|---|---|---|---|
  | 1.55 ± 0.07 | 1.20 ± 0.06 | 0.95 ± 0.06 | 0.78 ± 0.06 | 0.68 ± 0.06 | 0.44 ± 0.05 | **5.60** |

  - This covers preflop and postflop decisions within the grouped game.
  - It is not comparable with Baseline v2's 1.82 bb/100. That figure is for a different game (preflop only, with a formula at the flop), measured after 6 times as many deals.
  - The check priced 52–88% of each seat's decisions (BB lowest), so it finds less than it would on a longer solve.
- **Preflop play moves away from Baseline v2, not toward it.** At the same deal count (Baseline v2's 302M checkpoint), the trial:
  - **Defends the BB much less** against opens: it calls 25–28%, against 59–64%.
  - **Limps more:** BTN 20% against 7%, CO 15% against 7%.
  - **Puts more hands into pots outside the kept lines:** 6.0% against 4.0%.
- **So the limps do not go away at 300M deals.** The plan set a warning line at 3% of deals in pots outside the kept lines, and the trial is at 6.0%.
  - Baseline v2 was at 4.0% at this count too, and fell to 1.2% by 1.8B. So 300M deals is too early to judge.
  - But the gap points at a pull: the frozen flop value in those pots may now be worth more than real play in the kept lines.
- **Recommendation:** continue this same run to 1B deals (about 1.7 hours, estimate), then compare again.
  - **Go on to the full solve** if limps and pots outside the kept lines fall back toward Baseline v2's path, and BB defence recovers.
  - **If not,** the frozen value is drawing play, and the limped pots need real postflop play before a full solve. That would be a design change for the owner.

## 1. The solve

| | Measured |
|---|---|
| Deals | 300M, saved every 55M (6 saves, 2 s each) |
| Speed | 129,600 deals/s at the start, 113,800 at the end; 41 minutes in all |
| Memory, peak | 11.0 GB |
| River group worked out | 68% of deals at first, 97% at the end |

**Why it is faster than planned.** The plan's 35,000–50,000 assumed Baseline v2's preflop play throughout, with 9.4 seat walks per deal into the kept lines. Two things make this solve faster:
- **The cold start.** Untrained play reaches the kept lines less often. Even averaged over the whole run, walks into the big lines are below Baseline v2's rates (table below).
- **Folded seats skip the flop.** A seat that folded preflop no longer walks the flop trees, where its result is fixed. The plan's timing did not count that saving.

Speed fell steadily as play concentrated (130,000 → 114,000). A longer solve should keep slowing a little.

Walks into each line per deal, averaged over the run (trial / Baseline v2's play):

| Line | Pot | First seat | Second seat | Third seat |
|---|---|---|---|---|
| SB / BB (SB raises) | 6.0 | 12.2% / 22.5% | 8.0% / 9.6% | |
| BB / BTN | 7.5 | 6.2% / 11.3% | 8.3% / 20.4% | |
| BB / CO | 7.5 | 5.6% / 10.4% | 9.5% / 24.1% | |
| BB / HJ | 7.5 | 5.2% / 9.7% | 10.1% / 27.6% | |
| BB / UTG | 7.5 | 4.8% / 8.8% | 11.1% / 31.0% | |
| SB / BB (SB limps, BB checks) | 2.0 | 15.8% / 13.3% | 8.1% / 10.3% | |
| SB / BB (another pot of 6) | 6.0 | 6.9% / 13.5% | 4.2% / 9.5% | |
| SB / BB / BTN | 10.5 | 2.2% / 10.6% | 1.0% / 3.4% | 1.4% / 6.7% |

## 2. Best response per seat

Same check as Baseline v2's preflop check. For each seat: 40M training deals per decision level, then 40M fresh held-out deals. Run one seat at a time.

| Seat | Held-out gain (bb/100) | In-sample | Decisions priced | Decision levels | Time |
|---|---|---|---|---|---|
| UTG | 1.55 ± 0.07 | 1.67 | 88% | 8 | 21 min |
| HJ | 1.20 ± 0.06 | 1.19 | 87% | 8 | 20 min |
| CO | 0.95 ± 0.06 | 0.96 | 85% | 8 | 19 min |
| BTN | 0.78 ± 0.06 | 0.79 | 78% | 6 | 14 min |
| SB | 0.68 ± 0.06 | 0.83 | 72% | 8 | 20 min |
| BB | 0.44 ± 0.05 | 0.54 | 52% | 7 | 18 min |
| **Sum** | **5.60** | | | | **1.9 h** |

- Peak memory was 10.9–11.4 GB.
- **The held-out gain is a lower bound** on what each seat could gain by deviating, inside the grouped game. It says nothing about the cost of the groups and board memory themselves (measured in M2–M3b).
- **"Decisions priced"** is the share of the seat's naturally occurring decisions whose information set was sampled enough to judge (at least 30 effective samples). BB's 52% means half of its decisions were too thinly sampled to test. Its gain is therefore understated more than the others'.

## 3. Against Baseline v2

All three are plain averages, walked over 2M sampled deals with card removal.

**Where hands end** (share of deals):

| | Trial, 300M | Baseline v2, 302M | Baseline v2, 1.8B |
|---|---|---|---|
| Everyone folds preflop | 27.7% | 17.2% | 20.5% |
| All-in preflop | 11.3% | 8.8% | 3.1% |
| Flop with betting left | 61.0% | 74.1% | 76.4% |
| Heads-up | 45.5% | 56.0% | 58.8% |
| 3-way | 12.4% | 16.0% | 17.1% |
| 4-way or more | 3.1% | 2.1% | 0.4% |
| **Kept lines** (played out) | **55.0%** | 70.0% | 75.2% |
| **Other pots** (frozen flop value) | **6.0%** | 4.0% | 1.2% |

**First in** (everyone folded to the seat), raise / limp:

| Seat | Trial, 300M | Baseline v2, 302M | Baseline v2, 1.8B |
|---|---|---|---|
| UTG | 10.3 / 13.7 | 12.0 / 11.1 | 16.0 / 3.2 |
| HJ | 12.1 / 13.1 | 15.3 / 8.6 | 19.9 / 2.3 |
| CO | 14.6 / 14.7 | 20.1 / 7.0 | 25.0 / 2.2 |
| BTN | 18.9 / 20.4 | 29.3 / 7.2 | 32.7 / 3.5 |
| SB | 32.3 / 35.1 | 30.8 / 41.0 | 31.4 / 38.5 |

**Facing a first raise** (folds in between), 3-bet / call / fold:

| | Trial, 300M | Baseline v2, 302M | Baseline v2, 1.8B |
|---|---|---|---|
| BB vs BTN | 10.4 / 27.9 / 61.7 | 6.8 / 64.3 / 29.0 | 6.9 / 66.2 / 26.9 |
| BB vs CO | 8.2 / 26.8 / 65.0 | 5.0 / 61.7 / 33.3 | 4.8 / 64.3 / 30.9 |
| BB vs UTG | 6.4 / 24.6 / 69.0 | 4.3 / 58.7 / 37.0 | 3.5 / 61.1 / 35.4 |
| SB vs BTN | 10.9 / 12.8 / 76.3 | 8.7 / 17.5 / 73.8 | 7.8 / 21.4 / 70.9 |
| BTN vs CO | 8.3 / 11.4 / 80.2 | 7.8 / 10.8 / 81.4 | 5.9 / 10.2 / 83.9 |

**The biggest pots outside the kept lines** are 4-way limped pots of 4bb (two limpers, the SB completes, the BB checks). Each takes 0.26–0.39% of deals in the trial, against 0.17–0.25% at 302M and 0.04–0.06% at 1.8B in Baseline v2.

## 4. What this means

- **The engine side is sound.** The game fits in memory with room to spare, and it runs 3 times faster than planned. The small exact joint check converges (`reports/m5_plan.md`, Update), and the per-seat check runs in 2 hours.
- **The play side is unsettled at 300M deals, and moving the wrong way against Baseline v2 at the same count.** There are two readings, and the trial cannot tell them apart:
  1. **Training is young and uneven.**
     - Postflop strategies start from nothing, and each seat's flop tables are trained only when its walk gets there.
     - In the single-raised pots, the BB's walk gets there on 4.8–6.2% of deals in the trial, against 8.3–11.1% for the opener. Under Baseline v2's play it is 8.8–11.3% against 20.4–31.0%. The BB's flop play is therefore weaker for longer, and calling preflop looks worse than it is.
     - Baseline v2 itself moved a long way between 302M and 1.8B: limps fell from 7–11% to 2–3%.
  2. **The frozen value is drawing play.**
     - Kept lines are now valued by real play; the other pots still use the formula.
     - If the formula pays more than real play does, hands drift toward pots that use it: limps, and multiway limped pots. Pots outside the kept lines at 6.0% against 4.0% at the same count fit that reading.
- **The next 700M deals separate the two.** Under reading 1, limps and pots outside the kept lines fall and BB defence recovers, as in Baseline v2. Under reading 2, they stay up or grow.

## 5. Proposal for the next step (asked first: over one hour)

**Continue `data/m5-trial` to 1B deals:**
- about 1.7 hours at 100,000–115,000 deals/s (estimate);
- saved every 100M;
- `tools/m5_compare.py` run on the saves at 600M and 1B (5 minutes each);
- the six-seat check at 1B (about 2 hours).

**Go on to the full solve if, at 1B deals:**
- pots outside the kept lines are back under about 3% of deals and falling;
- limps fall toward Baseline v2's path;
- BB defence against opens recovers toward Baseline v2's.

The full solve would continue the same run to 2B deals: about 2.5 more hours, plus the final check and report.

**If not, the full solve waits for a design decision on the limped pots.** For example:
- give the biggest limped and multiway pots real postflop play;
- or value all pots outside the kept lines by a showdown on the hand's own board instead of the formula.

That would come to the owner with measurements, not run on its own.

## 6. Update: the same run continued to 1B deals (owner approved 2026-12-13)

The owner approved continuing `data/m5-trial` to 1B deals, comparing at 600M and 1B, and holding the six-seat check until the comparison is read.

**The solve.**
- 300M to 1B deals took 1 h 47 min, including the 600M comparison.
- It ran at 117,000 deals/s, falling to 109,000.
- Peak memory was 11.0 GB, in the 17 GB cap.
- Saves came every 100M deals or so; the last is at 999,993,600 deals.

**The comparison.** Each column is estimated from 2M deals walked with that strategy's plain average (statistical estimate).

| | Trial 300M | Trial 600M | Trial 1B | Baseline v2 302M | Baseline v2 1.8B |
|---|---|---|---|---|---|
| Pots outside the kept lines (frozen value) | 6.0% | 4.5% | **3.8%** | 4.0% | 1.2% |
| 4-way or more | 3.1% | 2.1% | 1.6% | 2.1% | 0.4% |
| All-in preflop | 11.3% | 7.8% | 6.2% | 8.8% | 3.1% |
| Everyone folds | 27.7% | 30.0% | 30.6% | 17.2% | 20.5% |
| Kept lines | 55.0% | 57.7% | 59.4% | 70.0% | 75.2% |
| First-in limp: UTG / HJ / CO / BTN | 13.7 / 13.1 / 14.7 / 20.4 | 10.9 / 10.8 / 13.3 / 20.2 | **9.4 / 9.9 / 13.0 / 20.4** | 11.1 / 8.6 / 7.0 / 7.2 | 3.2 / 2.3 / 2.2 / 3.5 |
| First-in raise: UTG / HJ / CO / BTN | 10.3 / 12.1 / 14.6 / 18.9 | 10.4 / 12.6 / 15.3 / 19.5 | 10.6 / 12.8 / 15.3 / 19.6 | 12.0 / 15.3 / 20.1 / 29.3 | 16.0 / 19.9 / 25.0 / 32.7 |
| BB vs BTN open: call / fold | 27.9 / 61.7 | 29.8 / 59.7 | **31.3 / 58.2** | 64.3 / 29.0 | 66.2 / 26.9 |
| BB vs CO open: call / fold | 26.8 / 65.0 | 28.1 / 63.8 | 29.4 / 62.5 | 61.7 / 33.3 | 64.3 / 30.9 |
| SB vs BTN open: call / fold | 12.8 / 76.3 | 10.8 / 78.5 | 9.7 / 79.6 | 17.5 / 73.8 | 21.4 / 70.9 |

The biggest pots outside the kept lines are still 4-way limped pots of 4bb, at 0.15–0.24% each.

**Against the owner's bar for the full solve, none of the three is met:**
- **Pots outside the kept lines:** 3.8%, falling but above 3%.
- **Limps:** falling slowly from the early seats; the BTN limp has not moved in 700M deals.
- **BB defence:** recovering by about 1.5 points per 300M deals. It is still less than half of Baseline v2's.

So the six-seat check was not run.

**What the numbers say about the cause.**
- **The frozen value is not what keeps the limps up.** Limped pots that see a flop with 2 or 3 players are kept lines, played out with real postflop trees: SB/BB, SB/BB plus one limper, and the BB plus one or two limpers. They hold most limped deals. Only 4-way and bigger limped pots use the frozen value, and those are falling (3.1% → 1.6%).
- **BB defence is not a frozen-value effect either.** Every single-raised pot of the BB against one opener is a kept line.
- **The play is changing slowly but steadily, mostly in the direction of Baseline v2.** But at this pace it would take many billions of deals to get there, if it gets there at all.
- **The live question is therefore different.** Does real postflop play, at the locked board memory and bet sizes, pay the caller less in raised pots and the limper more in limped pots than the old flop formula did? If so, much of the gap is a true result of this game rather than a fault. If not, something in the postflop trees is off.

**Proposal: measure that before changing anything.**
- Take the trial's 1B strategy and Baseline v2's frozen flop value.
- For each kept line, compare what each seat expects at the flop under both. The trial's figure is estimated from sampled deals played out with the average strategy; Baseline v2's comes from its formula.
- Do this for the lines that matter most: BB against each opener, SB/BB limped and raised, and the 3-player limped pots.
- Cost: minutes, with no new solve.

Then:
- **Real play pays the BB much less than the formula did:** the gap is a result of this game. The decision becomes whether to accept it or to change the bet sizes or board memory.
- **Real play pays about the same:** the slow drift is a training problem. Options then include giving the BB's flop play more training, and the 2B-deal continuation.
- **The pots outside the kept lines:** at 3.8% and falling, valuing them by a showdown on the hand's own board is a small change that could go into either path.
