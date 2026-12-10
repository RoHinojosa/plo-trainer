# Six-max PLO4 Preflop Baseline v1

**This is not a PLO4 GTO solution.** It is an approximate equilibrium of a restricted *preflop* game: the flop and everything after it are replaced by a heuristic value, and the betting options are cut down. Its figures measure how hard this strategy is to exploit **inside that model**. They do not measure how close it is to real PLO play.

Folder: `data/baseline-v1`, outside git: 3 GB for the solution plus 18 GB of kept checkpoints. The comparison baseline, the earlier RM+ solution `data/trial-s1`, is kept unchanged (checksums below).

## In short

- **1.80 billion deals in 44.5 minutes**, signed regret with the plain average. It stopped at the deal target, not the time cap.
- **Held-out best-response gain, all six seats together: 1.76 ± 0.16 bb/100** at the larger validation budget. The RM+ solution `trial-s1` (2.5 billion deals) scores 22.33 ± 0.33 under the same settings, so the new baseline is about 13 times harder to exploit by this measure. At the Step 2 budget it is 0.70 ± 0.23, against 5.64 for signed regret at 300M deals and 12.42 for `trial-s1`.
- **Re-checked on 2026-12-10 with a sharper check** (`reports/check_v2.md`), same solution and budget: **1.85 ± 0.03 bb/100**, with the in-sample figure down to 1.90 and no false switches in rare branches. The figures below are from the original check.
- **These are lower bounds, and they rise with the validation budget** (0.70 to 1.76 when training goes from 40M to 120M deals). The true gain from deviating is above 1.76, by an unknown amount.
- **Frequencies are still moving** between the last checkpoints, mostly limps falling: UTG limps 4.0% at 1.5 billion deals, 3.5% at 1.8 billion. More deals would still change the strategy a little, even though it is already hard to exploit.
- **Coverage is better but the same spots are weak:** the big blind is 67% priced (82% at the larger budget), and the big blind's last decision in a hand is 0–4% priced.

## What is solved, what is approximated, what is left out

| Part | Status |
|---|---|
| Seats, blinds, stacks | 6-max, blinds 0.5/1, 30bb effective, no ante, no rake. **Modelled exactly.** |
| Hands | All 270,725 four-card hands, merged into 16,432 classes that differ only by suit labels. **Exact, nothing lost.** |
| Preflop betting | Fold, call/limp/check, and **one raise size: pot**. A raise to 60% of the stack or more becomes all-in. **At most 2 callers per raise.** SB may complete; limps don't count toward the cap. **Restricted**: no other sizes, no min-raises, and no flat-calling once two players have called. |
| Preflop strategy within that tree | **Approximated by sampling (MCCFR)**: signed cumulative regret, plain visit-weighted average. How far from equilibrium is measured below as a lower bound, per seat. |
| All-in before the flop | Pot shared by equity over 4 random boards per training deal. **Correct in expectation, noisy per deal.** |
| Pots that see a flop with betting left | **Heuristic (v0 flop value).** Equity over 4 random boards, times a guessed realization factor that depends on position (in or out of position) and on the hand's chance of making the nuts (3 tiers, 0.80–1.15). It fades to 1 as the stack-to-pot ratio falls below 3.5. **No postflop decisions are played.** This is the least trusted part of the model and the biggest source of error relative to real PLO. |
| Flop, turn and river play | **Not modelled.** |

## Provenance

Recorded in `data/baseline-v1/meta.json` under `provenance`; the solver settings sit beside it under `settings`.

| Item | Value |
|---|---|
| Name | Six-max PLO4 Preflop Baseline v1 |
| Source | commit `a3659983e7465ca54e4370e5ce32d5648d6a36fb` ("Baseline v1 run script"), branch `build/stabilize-solver`, no uncommitted changes. The solve recorded it as `96c0ebaddc1b333d11316ce0bb9363f2fc93bdac`. On 2026-12-10 the history was rewritten to replace the author email before publishing, which changed every commit ID but no file: both commits have the same file tree, `8903f7bc6e1827380e4c42ee1710e364af9a69c9`. The old history is kept in `data/history-before-email-rewrite.bundle`. |
| Command | `plo/solve.py --out data/baseline-v1 --name "Six-max PLO4 Preflop Baseline v1" --seed 1001 --deals 1800000000 --minutes 57 --keep-every 300000000` (from `tools/baseline_v1.sh`) |
| Regret rule / average | signed cumulative regret / plain visit-weighted average (the linear-weighted average is also saved, unused) |
| Deals | 1,801,971,168 in 901 batches of about 2,000,000 (96 work units per batch), 4 boards per deal |
| Deal seeds | batch b (from 0), work unit u: 1001 × 1,000,000 + b × 1,000 + u, so 1,001,000,000 to 1,001,900,095 |
| Game settings | 6 seats, blinds 0.5/1, 30bb, all-in at 60% of stack, max 2 callers, limps on, SB may complete, limps don't count toward the cap, stack-to-pot reference 3.5, realization factors out of position 0.80 / 0.90 / 1.05 and in position 0.95 / 1.05 / 1.15 |
| Run | 2026-12-09 20:11:15 to 20:55:43, about 650–700k deals per second |
| Software | Python 3.14.4, numpy 2.5.5, numba 0.68.1, host rolaund-Alienware-Aurora-ACT1250 |
| Kept checkpoints | `data/baseline-v1/checkpoints/`: full copies at 302M, 602M, 902M, 1,202M, 1,502M and 1,802M deals (the last matches the final solution) |
| Comparison baseline | `data/trial-s1` (RM+, plain average, 2,507,959,872 deals). Checksums taken before the run (`logs/trial-s1.sha256`) and checked after all validation (`logs/trial-s1-check.log`): all three files unchanged |

## Validation

Method: `reports/validation.md` ("What is measured"). Every seat gets a best response trained on 40M or 120M deals per backward pass and checked on **fresh held-out deals**. Their seeds come from ranges the solve never used: solve 1,001,000,000 up; validation training 20,000,000 + 1,000,000 × seed; held-out 900,000,000 + 1,000,000 × seed. The held-out gain is the primary figure: what one concrete counter-strategy wins, so a **lower bound** on how exploitable each seat is. The in-sample figure is biased upward and shown only beside it. Neither is exploitability. Units: bb per 100 hands.

Two budgets, 30% uniform mixed into opponents' actions for both:

- **Step 2 settings:** 40M training and 40M held-out deals per seat, validation seed 21. Comparable with `reports/validation.md`.
- **Larger:** 120M training and 80M held-out deals per seat, validation seed 22. `trial-s1` was rerun with exactly these settings for the comparison.

### Held-out gain per seat, bb/100 (primary result, a lower bound, ± 95% interval)

| Seat | Baseline v1, 40M | Baseline v1, 120M | `trial-s1` (RM+), 120M | Step 2 signed 300M, 40M (mean of 3 seeds) | `trial-s1`, 40M |
|---|---|---|---|---|---|
| UTG | 0.34 ± 0.08 | 0.46 ± 0.06 | 1.91 ± 0.12 | 1.52 | 1.41 |
| HJ | 0.19 ± 0.09 | 0.33 ± 0.06 | 2.88 ± 0.12 | 1.20 | 2.29 |
| CO | 0.14 ± 0.09 | 0.29 ± 0.06 | 4.27 ± 0.13 | 0.99 | 2.79 |
| BTN | 0.03 ± 0.10 | 0.33 ± 0.07 | 5.16 ± 0.13 | 0.84 | 2.66 |
| SB | -0.04 ± 0.10 | 0.23 ± 0.07 | 4.55 ± 0.14 | 0.64 | 2.03 |
| BB | 0.03 ± 0.11 | 0.11 ± 0.08 | 3.56 ± 0.15 | 0.44 | 1.24 |
| **Sum** | **0.70 ± 0.23** | **1.76 ± 0.16** | **22.33 ± 0.33** | 5.64 | 12.42 |

At 40M, BTN, SB and BB are within noise of zero: at that budget the best response finds nothing it can prove. The 120M run does, so use the 120M column for this baseline.

### In-sample gain, bb/100 (biased upward, shown only beside the held-out figure)

| Seat | Baseline v1, 40M | Baseline v1, 120M | `trial-s1`, 120M |
|---|---|---|---|
| UTG | 0.48 | 0.58 | 2.47 |
| HJ | 0.58 | 0.59 | 3.70 |
| CO | 0.62 | 0.68 | 5.47 |
| BTN | 0.58 | 0.74 | 7.10 |
| SB | 0.51 | 0.70 | 6.86 |
| BB | 0.39 | 0.48 | 5.49 |
| Sum | 3.15 | 3.78 | 31.09 |

With the true gains now this small, most of the in-sample figure is selection noise: it is 2–4 times the held-out figure for Baseline v1, against about 1.4 times for `trial-s1`.

### Coverage and effective sample size

| Seat | Priced share, 40M / 120M | Median ESS, 40M / 120M | Switched share, 40M / 120M | Largest weight | ESS per visit, 40M / 120M |
|---|---|---|---|---|---|
| UTG | 97% / 98% | 3,481 / 10,524 | 74% / 81% | 5.6 | 0.61 / 0.57 |
| HJ | 97% / 98% | 1,207 / 3,583 | 69% / 79% | 6.3 | 0.56 / 0.52 |
| CO | 95% / 98% | 699 / 2,097 | 60% / 73% | 6.4 | 0.53 / 0.48 |
| BTN | 89% / 95% | 296 / 885 | 49% / 65% | 6.4 | 0.49 / 0.44 |
| SB | 82% / 91% | 168 / 506 | 37% / 54% | 7.0 | 0.46 / 0.41 |
| **BB** | **67% / 82%** | **60 / 178** | 31% / 48% | 7.0 | 0.43 / 0.37 |

Priced share is the share of the seat's decision probability whose information set reached an ESS of 30. Switched share is the share where the best response left the strategy's mix for a single action, because that action cleared two standard errors in training. Given how small the held-out gains are, most switches must gain very little each.

### The last decisions in a hand (height 0)

Share of the seat's decision probability / share of that priced:

| Seat | Baseline v1, 40M | Baseline v1, 120M | `trial-s1`, 120M |
|---|---|---|---|
| UTG | 2.6% / 17% | 2.6% / 60% | 5.0% / 48% |
| HJ | 2.9% / 17% | 2.9% / 58% | 5.6% / 43% |
| CO | 3.2% / 19% | 3.2% / 56% | 6.0% / 41% |
| BTN | 3.5% / 24% | 3.5% / 53% | 6.5% / 39% |
| SB | 3.1% / 11% | 3.1% / 31% | 6.3% / 26% |
| **BB** | 2.4% / **0%** | 2.4% / **4%** | 6.7% / 8% |

These spots are facing a 4-bet or a shove after having raised. Baseline v1 reaches them about half as often as `trial-s1` (2–4% of decision probability against 5–7%), because it 3-bets less.

### Rare-branch part (held-out gain from actions the strategy plays under 5% of the time)

| Seat | 40M | 120M |
|---|---|---|
| UTG | -0.006 ± 0.004 | -0.002 ± 0.003 |
| HJ | -0.018 ± 0.007 | -0.001 ± 0.004 |
| CO | -0.039 ± 0.007 | -0.013 ± 0.004 |
| BTN | -0.043 ± 0.008 | -0.024 ± 0.005 |
| SB | -0.053 ± 0.007 | -0.035 ± 0.005 |
| BB | -0.055 ± 0.006 | -0.030 ± 0.004 |

Still slightly negative everywhere: some switches in thinly sampled spots pass the two-standard-error bar by luck and lose on fresh deals. The cost is now a visible fraction of the measured gain (BB: −0.03 against +0.11), so the lower bounds for the late seats are held down a little by the test itself.

## What the strategy looks like

First in, and facing a single open (`plo.report`). Percentages of all hands:

| | Baseline v1 | `trial-s1` (RM+) |
|---|---|---|
| UTG first in: raise / limp | 15.7 / 3.5 | 15.2 / 7.3 |
| HJ first in | 19.7 / 2.5 | 18.3 / 6.0 |
| CO first in | 25.0 / 2.5 | 23.0 / 5.3 |
| BTN first in | 32.4 / 4.4 | 30.8 / 6.0 |
| SB first in | 30.2 / 42.4 | 31.6 / 40.4 |
| HJ vs UTG open: 3-bet / call | 4.9 / 6.8 | 8.2 / 9.3 |
| BTN vs CO open | 5.9 / 10.5 | 8.5 / 11.1 |
| SB vs BTN open | 7.8 / 21.9 | 9.9 / 18.6 |
| BB vs BTN open | 6.9 / 69.2 | 8.2 / 68.5 |

Limps from UTG to BTN are roughly halved and 3-bets are 2–3 points lower. The SB calls more and the BB is about the same.

### Still moving between checkpoints

| Deals | UTG raise / limp | HJ | CO | BTN | HJ 3-bet vs UTG |
|---|---|---|---|---|---|
| 302M | 11.9 / 11.4 | 15.0 / 9.1 | 20.0 / 7.2 | 29.1 / 7.9 | 8.1 |
| 902M | 14.1 / 5.7 | 18.2 / 4.2 | 23.6 / 3.6 | 31.7 / 5.3 | 5.8 |
| 1,502M | 15.3 / 4.0 | 19.4 / 2.9 | 24.7 / 2.7 | 32.3 / 4.6 | 5.1 |
| 1,802M | 15.7 / 3.5 | 19.7 / 2.5 | 25.0 / 2.5 | 32.4 / 4.4 | 4.9 |

The plain average still carries the early batches, when the strategy limped far more. The drift is slowing (UTG limps fell 0.5 points over the last 300M deals, against 1.7 over the 600M before). It costs almost nothing in exploitability, so those limps and raises are probably close in value under the v0 flop value. Still, the printed frequencies are not settled to the nearest point.

## Known limitations (carry these into the trainer)

1. **Big blind coverage.** The BB is the least priced seat: 67% at the Step 2 budget and 82% at the larger one, up from 52% for the 300M-deal solves. Its median ESS is 60 (178 at 120M), the lowest of any seat. The BB's figures are the least tested in this report.
2. **The last decisions in a hand.** Facing a 4-bet or a shove after having raised: 17–24% priced for UTG to BTN at 40M (53–60% at 120M), 11% / 31% for the SB, and **0% / 4% for the BB**. Unpriced spots are played the strategy's way by the best response, so any leak there is not counted. Treat every seat's last decision as an unverified estimate.
3. **Lower bounds only, and budget-dependent.** Every gain here is what one counter-strategy proved on fresh deals. It is not exploitability. Tripling the training budget raised the sum from 0.70 to 1.76; a larger budget would likely raise it again.
4. **False switches.** The rare-branch figure is slightly negative at every seat: a stricter bar for thinly sampled spots is needed before the bound can be trusted at this precision. *Resolved 2026-12-10:* with a bar of 3 standard errors for actions played under 5% of the time, the rare-branch part is within ±0.002 at every seat (`reports/check_v2.md`).
5. **Frequencies not fully settled.** Limps and 3-bets were still drifting by about half a point per 300M deals at the end of the run.
6. **Heuristic flop value (the largest limitation).** Every pot that sees a flop with betting left is scored by equity times a guessed realization factor. No postflop decision is played. The low exploitability here holds only against that guess. This is also where the remaining limps most likely come from.
7. **Restricted betting.** One raise size (pot), all-in at 60% of the stack, at most two callers, no min-raises. A real player has options this strategy never faces.
8. **One seed.** Baseline v1 is a single solve. The earlier RM+ solves agreed across two seeds within 0.2 points. A second signed-regret seed has not been run.

## How the trainer must label figures from this baseline

- **Approximated game theory:** preflop frequencies, within the restricted tree and heuristic flop value. Never call them "solved", "GTO" or "equilibrium".
- **Estimated EV:** per-hand action values. They are averages over sampled deals and depend on the v0 flop value.
- **Statistical confidence:** the intervals above, and the per-spot EV errors from the export.
- **Solved game theory:** nothing in this baseline qualifies.
- **Spots with weak coverage:** flag the big blind's spots and every seat's last decision in a hand as least trusted.

## Reproduce

```bash
git checkout a365998                            # recorded in the solve as 96c0eba, same files
bash tools/baseline_v1.sh                       # solve (45 minutes) + validation, about 2.5 hours in all
.venv/bin/python tools/summarize_validation.py solution reports/validation/baseline-v1-40m.json reports/validation/baseline-v1-120m.json reports/validation/trial-s1-120m.json
```

Because threads update shared tables, a rerun gives a statistically equivalent solution, not a bit-identical one.
