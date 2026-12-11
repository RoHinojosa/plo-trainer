# Six-max PLO4 Preflop Baseline v2

**This is not a PLO4 GTO solution.** Like Baseline v1, it is an approximate equilibrium of a restricted *preflop* game. The flop and everything after it are replaced by a heuristic value, and the betting options are cut down. Its figures measure how hard this strategy is to exploit **inside that model**, not how close it is to real PLO play.

Folder: `data/baseline-v2`, outside git: 3 GB for the solution plus 18 GB of kept checkpoints. Baseline v1 (`data/baseline-v1`) is unchanged and still loads with its own flop value.

## In short

- **One change to the game: flop value v0.1.** The three-step realization table is replaced by a smooth factor that rises with how often a hand makes the nuts. Each third of hands still averages the old table, so the guess is the same on average. The steps are gone, and the hand ranking now comes from 100,000 boards instead of 400.
- **The ranking is now steady.** Re-run with a different set of boards, a hand's factor moves by 0.004 on average and 0.027 at most. Under the old tiers, 41% of hands jumped a whole step (0.10 to 0.25).
- **Solve:** 1.80 billion deals in 45.8 minutes, signed regret with the plain average, seed 1002. Same settings as Baseline v1.
- **Held-out best-response gain over all six seats: 1.82 ± 0.03 bb/100** with the sharper check at 120M training deals. Baseline v1 scores 1.85 ± 0.03 under the same check. The two baselines are equally hard to exploit, each inside its own model. These are lower bounds; the true gain from deviating is higher.
- **The strategy barely moved.** First-in frequencies from UTG to CO are within 0.3 points. Limps fell a little more: BTN 4.4% to 3.5%, SB 42.4% to 38.5%. The weakest hands are played less, most of all from the SB.
- **Same open problems as Baseline v1:** BB coverage is 82%, the BB's last decision in a hand is 3% priced, and limps are still drifting down slowly.

## What changed in the game: flop value v0.1

The flop value still scores a pot that sees the flop with betting left as equity × (1 + (factor − 1) × fade). Only the factor changed.

**v0 (Baseline v1):** hands were split into three tiers by how often they made a top-1% hand on 400 boards. Each tier got one value per position.

**v0.1 (Baseline v2):** each hand gets a nut percentile: the share of all hands (weighted by how many hands each class stands for) that make the nuts less often. The factor is a straight line between four points:

| Nut percentile | 0 | 1/3 | 2/3 | 1 |
|---|---|---|---|---|
| Out of position | 0.76 | 0.84 | 0.96 | 1.14 |
| In position | 0.90 | 1.00 | 1.10 | 1.20 |

The points are chosen so that the average over each third of hands is exactly the old table: out of position 0.80 / 0.90 / 1.05, in position 0.95 / 1.05 / 1.15. Among the lines that keep those averages and never fall as the percentile rises, these bend least. In position it is a single straight line. So v0.1 keeps the same guess and only removes the steps. It is still a guess (label: **estimated EV** for everything built on it), and the least trusted part of the model.

What a few hands get, out of position / in position:

| Hand | Makes the nuts | Percentile | v0 factor | v0.1 factor |
|---|---|---|---|---|
| A♠A♥K♠K♥ | 21.2% of boards | 1.00 | 1.05 / 1.15 | 1.14 / 1.20 |
| K♥Q♥J♥T♥ | 10.7% | 0.99 | 1.05 / 1.15 | 1.13 / 1.20 |
| J♠T♠9♥8♥ | 8.3% | 0.96 | 1.05 / 1.15 | 1.12 / 1.19 |
| A♥A♦7♣2♠ | 7.1% | 0.92 | 1.05 / 1.15 | 1.10 / 1.18 |
| 6♠6♥5♠5♥ | 3.9% | 0.66 | 0.90 / 1.05 | 0.96 / 1.10 |
| A♣K♦8♠3♥ | 2.1% | 0.26 | 0.80 / 0.95 | 0.82 / 0.98 |
| K♠9♥7♣2♦ | 1.3% | 0.10 | 0.80 / 0.95 | 0.78 / 0.93 |

(Frequencies from 20,000 boards; the 100,000-board figures differ in the third decimal.)

The best hands gain the most: up to 0.09 more out of position. The weakest lose up to 0.04. Hands in the middle of a tier hardly change. Across all hands the factor moved 0.054 on average out of position and 0.043 in position.

### Why 100,000 boards

How much a hand's factor changes when the ranking is re-run with a different seed (weighted over all hands):

| Ranking | Out of position: mean / 99th percentile / largest | Hands moved more than 0.01 |
|---|---|---|
| v0 tiers, 400 boards | 0.057 / 0.25 / 0.25 | 41% |
| Tiers, 20,000 boards | 0.009 / 0.15 / 0.15 | 7% |
| Smooth, 20,000 boards | 0.009 / 0.035 / 0.052 | 35% |
| **Smooth, 100,000 boards (v0.1)** | **0.004 / 0.015 / 0.027** | 6% |

Tiers on more boards cut the average noise but keep the 0.10–0.15 cliffs for hands near a cut-off. The smooth factor removes the cliffs. 100,000 boards halves the remaining noise and takes about 5 minutes once; the result is cached in `data/nut_freq-100000boards-top0.01-seed2026.npy`.

**What this protects and what it does not.** A better estimate of how often hands make the nuts now nudges the game instead of reshuffling it, so the ranking should not force another new baseline. Changing the four values themselves, for example from our own flop solves in Phase 5, would still change the game.

### Each solution keeps its own flop value

Every solve now saves the factors it was solved with (`flop_factor.npy`) and records the version, the four values, the board count, the seed, the file and a checksum in `meta.json`. The check, the report and the hand histories score hands with the folder's own factors, whatever `config.toml` says now. Older folders without the file load as v0 from the table saved in their `meta.json`. Baseline v1's Hand A replays exactly as published (2.85 / 4.27 / 3.38bb). Three values per row in `config.toml` still means the v0 steps; four means v0.1.

## Provenance

| | |
|---|---|
| Name | Six-max PLO4 Preflop Baseline v2 |
| Source | commit 8fb79b2 on `build/smooth-flop-value`, no uncommitted changes |
| Command | `bash tools/baseline_v2.sh` |
| Solve | 1,801,971,168 deals, 901 batches of 2M, 2026-12-11 01:52:58 to 02:38:47 |
| Rule | signed cumulative regret, plain visit-weighted average (float64), 4 boards per training deal |
| Deal seeds | seed 1002: batch b, work unit u → 1,002,000,000 + b × 1,000 + u |
| Flop value | v0.1, factors sha256 `32aeefac…`, spr reference 3.5 |
| Checkpoints | every 300M deals, 6 copies |

## Validation (sharper check)

Method: `reports/check_v2.md`. Held-out gain on fresh deals: what one counter-strategy wins, so a **lower bound** on how exploitable each seat is (**statistical confidence**). Units: bb per 100 hands.

### Held-out gain per seat, bb/100 (± 95% interval)

| Seat | Baseline v2, 40M training | **Baseline v2, 120M training** | Baseline v1, 120M training |
|---|---|---|---|
| UTG | 0.33 ± 0.02 | **0.44 ± 0.02** | 0.45 ± 0.02 |
| HJ | 0.25 ± 0.02 | **0.38 ± 0.01** | 0.39 ± 0.01 |
| CO | 0.19 ± 0.01 | **0.35 ± 0.01** | 0.34 ± 0.01 |
| BTN | 0.13 ± 0.01 | **0.30 ± 0.01** | 0.29 ± 0.01 |
| SB | 0.09 ± 0.01 | **0.21 ± 0.01** | 0.23 ± 0.01 |
| BB | 0.05 ± 0.01 | **0.15 ± 0.01** | 0.15 ± 0.01 |
| **Sum** | 1.04 ± 0.03 | **1.82 ± 0.03** | 1.85 ± 0.03 |

In-sample sums (biased upward): 1.06 at 40M and 1.88 at 120M, close to the held-out figures. The rare-branch part is within ±0.004 at every seat at both budgets. The bound still rises with the budget (1.04 to 1.82), as it did for Baseline v1. Baseline v1 has no 40M figure with the sharper check; its old-check 0.70 ± 0.23 is not comparable.

### Coverage (120M)

Priced share: UTG to CO 98%, BTN 96%, SB 92%, **BB 82%**. The last decision in a hand is 54–62% priced for UTG to BTN, 32% for the SB and **3% for the BB**. These are the same as Baseline v1. At 40M the BB is 68% priced, and the last decision in a hand is 0–25% priced.

## What the strategy looks like

Percentages of all hands (`plo.report`).

| | Baseline v1 | Baseline v2 |
|---|---|---|
| UTG first in: raise / limp | 15.7 / 3.5 | 16.0 / 3.2 |
| HJ first in | 19.7 / 2.5 | 19.9 / 2.3 |
| CO first in | 25.0 / 2.5 | 25.0 / 2.2 |
| BTN first in | 32.4 / 4.4 | 32.7 / 3.5 |
| SB first in | 30.2 / 42.4 | 31.4 / 38.5 |
| HJ vs UTG open: 3-bet / call | 4.9 / 6.8 | 4.9 / 6.7 |
| BTN vs CO open | 5.9 / 10.5 | 5.9 / 10.2 |
| SB vs BTN open | 7.8 / 21.9 | 7.8 / 21.4 |
| BB vs BTN open | 6.9 / 69.2 | 6.9 / 66.2 |

Share of hands played first in (raise or limp), by fifth of nut percentile, Baseline v1 → v2:

| Seat | Lowest fifth | 2nd | 3rd | 4th | Highest fifth | Share of hands whose mix moved |
|---|---|---|---|---|---|---|
| UTG | 0.2 → 0.2 | 3.3 → 3.2 | 8.1 → 7.7 | 16.9 → 17.0 | 67.2 → 67.9 | 3.9% |
| HJ | 0.3 → 0.2 | 4.4 → 3.9 | 10.4 → 9.7 | 21.6 → 21.9 | 74.6 → 75.2 | 3.8% |
| CO | 0.5 → 0.4 | 6.8 → 5.9 | 14.3 → 14.2 | 31.6 → 31.0 | 83.8 → 84.3 | 4.3% |
| BTN | 1.1 → 0.8 | 13.6 → 13.1 | 25.1 → 23.8 | 50.3 → 49.3 | 94.0 → 94.0 | 5.3% |
| SB | 24.8 → 19.5 | 61.5 → 56.8 | 81.7 → 79.7 | 94.9 → 93.8 | 99.8 → 99.7 | 10.4% |

This is the expected direction: hands that rarely make the nuts realize less and are played less, and hands that often make the nuts are played a little more. The effect is largest for the SB, which plays most of its hands out of position, where the bottom of the line fell from 0.80 to 0.76. **Caveat:** Baseline v2 also used a different seed, and a second signed-regret seed of the same game has never been run. Part of these differences may be seed noise. (The earlier RM+ seeds agreed within 0.2 points.)

### Still moving between checkpoints

| Deals | UTG raise / limp | HJ | CO | BTN | SB | HJ 3-bet vs UTG |
|---|---|---|---|---|---|---|
| 302M | 12.0 / 11.1 | 15.3 / 8.6 | 20.1 / 7.0 | 29.3 / 7.2 | 30.8 / 41.0 | 8.0 |
| 902M | 14.4 / 5.5 | 18.4 / 3.9 | 23.7 / 3.3 | 32.1 / 4.4 | 31.5 / 39.0 | 5.8 |
| 1,502M | 15.6 / 3.7 | 19.6 / 2.6 | 24.7 / 2.4 | 32.6 / 3.7 | 31.4 / 38.6 | 5.1 |
| 1,802M | 16.0 / 3.2 | 19.9 / 2.3 | 25.0 / 2.2 | 32.7 / 3.5 | 31.4 / 38.5 | 4.9 |

The same slow drift as Baseline v1: UTG limps fell 0.5 points over the last 300M deals.

## Known limitations

The same as Baseline v1 (`reports/baseline_v1.md`), items 1–3 and 5–8, with these updates:

- **False switches** (v1 item 4): resolved by the sharper check.
- **Heuristic flop value** (v1 item 6): still the largest limitation. The factor is smooth and steady now, but its four values are the old guess. No postflop decision is played.
- **One seed** (v1 item 8): still true. Running a second seed of v0.1 would show how much of the v1 → v2 differences is noise. That is about 45 minutes plus 45 for the check.

## How the trainer must label figures from this baseline

The same as Baseline v1: preflop frequencies are **approximated game theory**; per-hand values are **estimated EV** and depend on the flop value; intervals are **statistical confidence**; nothing here is **solved game theory**. Flag the big blind's spots and every seat's last decision in a hand as least trusted.

## Reproduce

```bash
git checkout 8fb79b2
bash tools/baseline_v2.sh       # nut ranking (5 minutes, once) + solve (46 minutes) + both checks, about 2 hours
.venv/bin/python tools/summarize_validation.py solution reports/validation/baseline-v2-40m.json reports/validation/baseline-v2-120m.json reports/validation/baseline-v1-120m-v2.json
```

Because threads update shared tables, a rerun gives a statistically equivalent solution, not a bit-identical one.
