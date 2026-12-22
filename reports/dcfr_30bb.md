# Step 5: DCFR against signed regret on the 30bb preflop game (2026-12-11)

Equal budgets of 300M deals, three seeds each (11, 12, 13), flop value v0.1, every seat checked with check v2 (40M training and 40M held-out deals per seat). Signed regret is scored on its plain average, DCFR (1.5 / 0 / 2) on its batch-weighted average, as each rule is meant to be used. Rerun: `bash tools/compare_dcfr.sh` (about 2.5 hours, needs about 15.5 GB; run nothing heavy beside it). Raw numbers: `reports/validation/dcfr-cmp-*.json`, first-in frequencies every 30M deals in each folder's `track.jsonl`.

## In short

**Signed regret wins; DCFR is not adopted.** Held-out gain summed over the six seats (estimated EV, a lower bound on the best-response gain): **signed 5.80 ± 0.05 bb/100, DCFR 8.46 ± 0.07** (mean ± spread over the three seeds; each run's 95% interval is about ± 0.1). The limps fall more slowly with DCFR: UTG limps 13.0% after 300M deals against 11.0%. This is the fourth time DCFR has lost under sampling (Kuhn, Leduc, the M1 subgame, and now the real preflop game).

## Held-out gain per seat, bb/100 (mean ± spread over 3 seeds)

| Seat | Signed regret | DCFR 1.5 / 0 / 2 |
|---|---|---|
| UTG | 1.57 ± 0.03 | **0.57 ± 0.01** |
| HJ | **1.24 ± 0.00** | 1.47 ± 0.03 |
| CO | **1.08 ± 0.02** | 2.41 ± 0.03 |
| BTN | **0.89 ± 0.01** | 2.33 ± 0.01 |
| SB | **0.67 ± 0.02** | 1.17 ± 0.01 |
| BB | **0.34 ± 0.01** | 0.51 ± 0.01 |
| **Sum** | **5.80 ± 0.05** | 8.46 ± 0.07 |

DCFR is better only for UTG. Its other seats are 1.2 to 2.6 times worse. The three seeds agree closely for both rules, so the difference is not seed noise.

## First-in limps (%), the drift we hoped DCFR would stop

| Deals | UTG signed / DCFR | SB signed / DCFR |
|---|---|---|
| 31M | 23.5 / 20.5 | 37.7 / 39.5 |
| 121M | 15.8 / 16.3 | 43.7 / 43.4 |
| 211M | 13.0 / 14.3 | 42.2 / 41.6 |
| 301M | **11.0** / 13.0 | 41.2 / 40.6 |

DCFR starts faster and is overtaken by about 100M deals, the same pattern as on the M1 subgame. Spread between seeds is under 0.3 points in every cell.

## What it settles

- Production rule unchanged: signed regret with the plain average.
- DCFR stays only in the exact reference solver (`plo/exact.py`), where every iteration covers the whole game.
- The 300M-deal figures here are not comparable with Baseline v2 (1.8 billion deals, 1.82 bb/100); they measure the two rules at an equal, short budget.
