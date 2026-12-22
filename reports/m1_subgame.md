# M1: an exact heads-up flop subgame (2026-12-11)

First milestone of `POSTFLOP_PLAN.md`: a small postflop game we can solve **exactly**, used to test the sampled engine and our best-response check before anything is scaled up. Branch `build/dcfr`. Raw numbers: `reports/m1_subgame.json`; rerun with `.venv/bin/python tools/m1_subgame.py` (about 1.5 hours with the machine to itself).

## In short

- **Exact solver: done.** On all three flops it gets below 0.1% of the pot (DCFR, 250–650 iterations, 6–15 minutes each). Label: **solved game theory, for this small game only.**
- **Sampled engine: converging to the same answer, slowly.** After 300M deals it is 3.6–3.9% of the pot from exact, roughly halving with every 3× more deals. The BB's value is within 0.003–0.028 bb of exact. Every hand on each of the 42 boards is its own decision spot here, so each one is visited rarely. This is the measured case for hand groups (M2).
- **DCFR in the sampled engine is worse here too:** 7.6–8.1% of the pot at 300M deals against 3.6–3.9%. It is ahead early (27–30% against 35–40% at 12M deals) and falls behind by 100M. This confirms the engine choice on a real poker subgame.
- **Our sampled best-response check is honest but finds only a fraction of the gain.** On all 6 seat-flop pairs, its held-out figure matches the exact value of the counter-strategy it found, within its interval. But that counter-strategy wins 1.3–3.1 bb/100, while the exact best response wins 13–15 bb/100: the check finds **9–21% of what is there.** Earlier "lower bounds" (Baseline v1 and v2, 1.8 bb/100) are real but may sit far below the true gain. How far, at preflop, is not known.

## The game

| | |
|---|---|
| Line | BTN opens to 3.5, SB folds, BB calls. Pot 7.5bb, 26.5bb behind (SPR 3.5). BB acts first after the flop. |
| Ranges | From Baseline v2: BTN's opening range and BB's calling range. Sampled down to about 1,950 distinct hands each, weighted by how often they were drawn. |
| Flops | Dry rainbow K♠7♦2♣; connected two-tone J♥T♥8♣; monotone 9♠6♠3♠ |
| Turn and river | From a fixed deck of 7 other cards per flop: 7 turns × 6 rivers = 42 boards. No hand may hold one of those 7 cards, so every pair of hands sees the same 42 boards. That keeps the exact solver exact. |
| Betting | Heads-up menu: check, bet ½ pot, bet pot; raise pot; at most a bet and one raise per street; 60% of the remaining stack or more becomes all-in |
| Tree | 158 decision points (10 flop, 42 turn, 106 river), 382 actions, 225 endings. With chance: 7 turn and 42 river copies, 82,824 hand-and-board columns per node. |

## Results

Exact solver (DCFR 1.5 / 0 / 2, full width, both players' whole ranges, every board):

| Flop | Iterations to < 0.1% of pot | Time | BB value | BTN value |
|---|---|---|---|---|
| K♠7♦2♣ | 350 | 15 min (machine shared) | −0.932 | +1.432 |
| J♥T♥8♣ | 250 | 6 min | +0.137 | +0.363 |
| 9♠6♠3♠ | 650 | 12 min | −0.833 | +1.333 |

Values are in bb from the start of the hand (the 3.5 each put in preflop counted), so they add up to 0.5, the SB's dead money. The two-tone connected flop is the BB's best: it comes out ahead. On the monotone flop DCFR's error went up once, between 200 and 250 iterations (0.22% to 1.18%), before falling again. That is a known DCFR behaviour, harmless here.

Sampled engine on the same game, scored by the exact best response (NashConv, % of pot):

| Deals | K♠7♦2♣ signed / DCFR | J♥T♥8♣ signed / DCFR | 9♠6♠3♠ signed / DCFR |
|---|---|---|---|
| 12M | 35.2 / 27.1 | 36.9 / 29.4 | 39.9 / 29.8 |
| 32M | 19.0 / 18.6 | 20.2 / 20.8 | 21.1 / 20.7 |
| 102M | 7.9 / 12.2 | 8.3 / 13.1 | 8.8 / 13.2 |
| 302M | **3.6** / 7.6 | **3.8** / 8.1 | **3.9** / 8.0 |
| BB value at 302M (exact) | −0.944 (−0.932) | +0.137 (+0.137) | −0.861 (−0.833) |

Speed: 1.3–1.5 million deals per second on this subgame (0.7M on the first flop, while another job shared the machine).

Our sampled best-response check on the signed-regret result at 302M deals (40M training and 40M held-out deals per seat), in bb per 100 hands of this spot:

| Flop, seat | Held-out ± 95% | Exact gain of the policy it found | Exact best response | In-sample (biased up) | Priced |
|---|---|---|---|---|---|
| K♠7♦2♣ BB | 1.81 ± 0.07 | 1.80 | 13.09 | 2.24 | 95% |
| K♠7♦2♣ BTN | 1.41 ± 0.08 | 1.40 | 13.57 | 1.94 | 93% |
| J♥T♥8♣ BB | 2.02 ± 0.08 | 1.96 | 14.05 | 2.49 | 96% |
| J♥T♥8♣ BTN | 1.26 ± 0.07 | 1.25 | 14.46 | 1.64 | 91% |
| 9♠6♠3♠ BB | 3.06 ± 0.08 | 3.03 | 14.83 | 3.52 | 96% |
| 9♠6♠3♠ BTN | 1.41 ± 0.07 | 1.42 | 14.30 | 2.24 | 93% |

**What this means for the check.**
- **Unbiased, as designed:** the held-out figure is exactly what the policy it found is worth, every time.
- **The policy it finds is weak:** about 1/10 to 1/5 of the best one.
- **Why it misses so much:** the check switches away from the strategy only where 40M training deals give clear evidence (2–3 standard errors). Here there are about 1,950 hands × 42 boards at every river decision, so most cells see a few hundred deals or fewer.
- **What it doesn't tell us:** whether the preflop baselines have the same gap. Their decision spots are 16,432 hand groups, not 82,000 hand-board pairs, so the gap there is probably smaller. It is now measured to exist, though, and should be in mind when reading any of our lower bounds.

## What M1 settles and what it does not

| Done-when (`POSTFLOP_PLAN.md`) | Result |
|---|---|
| Exact solver reaches NashConv under 0.1% of the pot | Yes, all three flops |
| The sampled engine converges to the same values | Yes, the error is falling steadily (35–40% → 3.6–3.9% of the pot from 12M to 300M deals) and values agree within 0.03 bb. Not yet at the exact solver's precision. |
| Our sampled best-response estimate brackets the exact one | It never overstates: 6 of 6 held-out figures are below the exact best response and equal to their policy's exact gain. It is a loose bound: 9–21% of the exact gain. |
| Tree counts exact | Yes (tests: 5 pot types, heads-up and 3-way) |

**Implications for the next milestones (for review, not started):**
1. **Hand groups are necessary, not optional.** One line on one flop with 42 boards needs well over 300M deals at full card detail. The full game has every flop and every runout. M2 should measure, on these exact games, how much each grouping level costs.
2. **The best-response check needs a stronger mode for postflop.** Options: check in the grouped game (fewer, better-sampled spots); calibrate the sampled check against exact best responses on M1-style games; or exact best responses per subgame where they are affordable. Worth deciding before M3 reports any lower bound.
3. **DCFR stays out of the sampled engine** (third confirmation). It stays in the exact reference solver.

## Tests

`tests/test_postflop.py` (9 tests):
- tree sizes for five pot types;
- every ending pays out the pot;
- the exact solver converges and is constant-sum;
- the sampled engine approaches the exact solution;
- the sampled best response stays below the exact one and estimates its own policy's exact gain.

All 75 tests pass.
