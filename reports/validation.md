# Step 2: best-response validation (2026-12-09)

Every figure here is measured **inside the modelled game**: 6-max, 30bb, preflop decisions only, with the flop and later streets replaced by the v0 flop value (equity on sampled boards times a guessed realization factor). Nothing here says how close any strategy is to real PLO play. Units are bb per 100 hands.

## What is measured

For one seat at a time, everyone else is frozen at the strategy under test and the seat plays its best response (`plo/bestresponse.py`):

1. **Backward over the seat's own information sets** (decision point + the seat's own hand class). The last decisions are fixed first, then the earlier ones, with later choices already set. One action is chosen per information set from samples pooled across deals, so a choice can never depend on opponents' hidden cards.
2. **Rare spots.** Opponents' actions are drawn from their strategy mixed with uniform (30% uniform here). Each sample carries the weight natural probability / sampling probability. An information set counts as **priced** only when its effective sample size (sum of weights)² / sum of squared weights reaches 30. Unpriced spots keep the strategy under test.
3. **Switch only on supported gains.** Even when priced, the seat leaves the strategy only for an action whose gain, paired on the same deals, clears two standard errors. The first version picked the highest estimate and *lost* on fresh deals (BTN −0.77 while in-sample said +11), because the noise was larger than the differences.
4. **Held-out gain, the primary result.** The chosen policy and the strategy under test each play the same fresh deals, sampled naturally. That gives an unbiased estimate of what the policy gains, so a **lower bound** on the true best-response gain, with a 95% interval.
5. **In-sample gain**, measured on the deals that chose the policy, is shown separately. It is **biased upward** and never the headline.

Neither figure is exploitability. The held-out gain is what one concrete counter-strategy wins. The true best response wins at least that much, and more where spots are unpriced or a supported gain was missed.

Settings for every run below: 40M training deals per backward pass, 40M fresh held-out deals, per seat; training and held-out deals come from separate seed ranges.

## Exact checks first (regression tests, all pass)

`tests/test_bestresponse.py`, against exact best responses computed by full enumeration:

- Two-player Kuhn, three-player Kuhn, Leduc: for **every player**, the held-out gain matches the exact best-response gain within its interval, and the sum over players matches exact NashConv. Every information set is priced.
- The in-sample gain stays near the exact value. A player who could see the opponent's card would earn far more, so choices do not condition on hidden cards.
- A planted leak (always folding to a bet) is found at its exact value.
- A leak inside a branch the strategy enters 1% of the time is found at its exact value, and the rare-branch figure carries the whole gain.
- Oversampling (0% vs 50% uniform) gives the same answer within noise, so the importance weighting is unbiased.
- With too few samples, the policy does not lose on fresh deals.

51 tests pass in total.

## Planted leak on the real tree

The production solution with the blinds made to fold every hand to a BTN open (`--plant blinds-fold-to-btn`):

- BTN held-out 43.76 ± 0.19, in-sample 45.17; rare-branch part 32.06 on 21.62% of deals
- BTN raise first in: strategy 30.8%, best response 97.5%

The best response finds it: BTN goes from opening 31% to opening nearly everything. Most of that gain comes from deals where BTN opens hands the strategy almost never opens, so the rare-branch figure picks it up as designed.

## Regret matching+ vs signed regret on the 30bb tree

Three seeds per rule, 300M deals per solve (about 8 minutes each). Within a seed the two rules use the same deals. Each solve kept both averages (plain and linear-weighted), so RM+ is shown both ways; linear is the current default on `main`. Validation settings are identical for all.

#### Held-out gain per seat, bb/100 (mean ± sd over seeds; primary result, a lower bound)

| Seat | RM+, plain average | RM+, linear average (current default) | Signed regret, plain average | 95% half-width, one run |
|---|---|---|---|---|
| UTG | 5.89 ± 0.05 | 3.20 ± 0.11 | 1.52 ± 0.13 | ≤ 0.29 |
| HJ | 8.96 ± 0.08 | 5.30 ± 0.09 | 1.20 ± 0.10 | ≤ 0.29 |
| CO | 11.91 ± 0.07 | 7.30 ± 0.27 | 0.99 ± 0.13 | ≤ 0.30 |
| BTN | 12.06 ± 0.15 | 7.35 ± 0.14 | 0.84 ± 0.08 | ≤ 0.32 |
| SB | 7.16 ± 0.17 | 4.85 ± 0.10 | 0.64 ± 0.05 | ≤ 0.34 |
| BB | 3.22 ± 0.15 | 2.59 ± 0.07 | 0.44 ± 0.10 | ≤ 0.35 |
| **Sum** | 49.21 ± 0.12 | 30.59 ± 0.30 | 5.64 ± 0.17 | |

#### In-sample gain per seat, bb/100 (biased upward: the same deals chose and scored the policy)

| Seat | RM+, plain average | RM+, linear average (current default) | Signed regret, plain average |
|---|---|---|---|
| UTG | 7.40 ± 0.09 | 4.38 ± 0.04 | 2.11 ± 0.04 |
| HJ | 11.28 ± 0.09 | 7.09 ± 0.03 | 2.18 ± 0.03 |
| CO | 16.40 ± 0.03 | 10.71 ± 0.02 | 2.43 ± 0.02 |
| BTN | 18.38 ± 0.03 | 11.96 ± 0.02 | 2.24 ± 0.04 |
| SB | 13.06 ± 0.04 | 8.60 ± 0.07 | 1.68 ± 0.02 |
| BB | 4.83 ± 0.01 | 3.86 ± 0.01 | 0.73 ± 0.01 |

#### Coverage per seat (mean over seeds): priced share % / median ESS / switched share %

| Seat | RM+, plain average | RM+, linear average (current default) | Signed regret, plain average | Rare-branch part, signed (bb/100) |
|---|---|---|---|---|
| UTG | 86 / 1882 / 59 | 89 / 3436 / 62 | 94 / 3468 / 69 | -0.008 (± 0.009) on 0.068% of deals |
| HJ | 86 / 963 / 56 | 89 / 1029 / 58 | 94 / 1126 / 63 | -0.009 (± 0.010) on 0.088% of deals |
| CO | 86 / 330 / 51 | 89 / 323 / 52 | 92 / 617 / 54 | -0.030 (± 0.010) on 0.110% of deals |
| BTN | 81 / 121 / 41 | 82 / 153 / 42 | 85 / 188 / 42 | -0.031 (± 0.009) on 0.111% of deals |
| SB | 65 / 49 / 29 | 66 / 69 / 31 | 74 / 93 / 32 | -0.036 (± 0.007) on 0.135% of deals |
| BB | 35 / 18 / 19 | 41 / 21 / 22 | 52 / 34 / 25 | -0.023 (± 0.004) on 0.071% of deals |

#### Importance weights, signed regret (mean over seeds)

| Seat | Mean weight per visit | Largest weight | ESS per visit |
|---|---|---|---|
| UTG | 0.81 | 5.6 | 0.65 |
| HJ | 0.82 | 6.1 | 0.61 |
| CO | 0.83 | 6.4 | 0.57 |
| BTN | 0.86 | 6.3 | 0.54 |
| SB | 0.90 | 6.6 | 0.51 |
| BB | 0.91 | 7.0 | 0.49 |

### Reading it

- **Signed regret is far less exploitable at the same budget.** The sum of held-out gains over the six seats is 5.6 bb/100 for signed regret, 30.6 for the current default (RM+ with linear average) and 49.2 for RM+ with the plain average. Every seat, every seed, intervals far apart. The seed-to-seed spread is small (0.1–0.3), so this is not luck of the deal.
- **The in-sample figures tell the same story,** each 1.3–2 times its held-out partner, as expected for a biased-up measure.
- **The comparison is if anything kind to RM+.** The best response prices more of signed regret's spots (52–94% against 35–89%), so it searches signed regret's strategy more thoroughly. The lower bounds for RM+ are the looser ones.
- **It agrees with step 1.** In exact small games, signed regret was 2.5–3 times better. On the 30bb tree at 300M deals the gap is larger: 5–9 times against the current default.
- **Importance weights stay tame** in all runs: the largest single weight is 7, and the effective sample size is 0.5–0.65 per visit.

## The production solution as a reference

`data/trial-s1`: RM+, plain average, 2.5 billion deals.

| Seat | Held-out | In-sample (biased up) | Priced share |
|---|---|---|---|
| UTG | 1.41 ± 0.17 | 1.94 | 94% |
| HJ | 2.29 ± 0.18 | 3.10 | 94% |
| CO | 2.79 ± 0.18 | 4.29 | 92% |
| BTN | 2.66 ± 0.19 | 4.48 | 86% |
| SB | 2.03 ± 0.21 | 3.28 | 76% |
| BB | 1.24 ± 0.21 | 1.92 | 56% |
| **Sum** | 12.42 | | |

**Signed regret at 300M deals (about 8 minutes) is less than half as exploitable as RM+ at 2.5 billion deals (several hours),** by this measure.

## Rare information sets and coverage

- **Where coverage is short.** Decisions the seat reaches 50% of the time or more carry 97–98% of its decision probability, and 75–96% of that is priced. The gaps are:
  - the last decisions in a hand (facing a 4-bet or a shove after having raised): 12–13% priced for the early seats, 0–6% for the blinds;
  - the big blind overall: 52% priced.

  The 16,432 hand classes split the samples. These spots are reached on maybe one deal in fifteen, and then only by the hands that got there.
- **Importance weights are tame.** The largest weight is 7, and the effective sample size is 0.5–0.65 per visit. Oversampling raised the sampled reach of the last decisions to about 1.5 times their natural reach.
- **Rare branches add nothing so far, and cost a little.** The rare-branch figure is the part of the held-out gain from deals where the policy took an action the strategy plays under 5% of the time. On the real tree it is consistently slightly **negative**: −0.01 to −0.04 bb/100 per seat, ±0.01, on about 0.1% of deals. The cells involved sit in spots the seat itself rarely reaches; there are thousands of them, each tested at two standard errors, so some switches pass by luck. The cost is small but real. A stricter bar for thinly sampled spots would remove it.
- **No hidden profit found in rarely visited branches.** The test design can find such profit (the 1% Kuhn test and the planted leak both show up there), but none appears in the real solutions. What is missing is pricing, not profit already found.

## What these numbers are, and what they are not

- **Lower bounds that depend on the validation budget.** On the production solution, BTN's held-out gain was 2.48 at 20M training deals (10% uniform), 2.66 at 40M (30% uniform) and 3.70 at 60M. More training prices more spots and supports more switches. Compare figures only at the same settings, as the table above does.
- **Not exploitability.** The unpriced share, mostly the last decisions in a hand and the big blind, is still played the strategy's way by the best response.
- **Not a statement about real PLO.** The flop value is a heuristic. A strategy can be unexploitable here and still poor at a real table.

## Recommendation

**Switch the production default to signed regrets with the plain visit-weighted average** (`--regret signed`, `opts=0`), and keep RM+ (plain or linear) available as an option. This is the owner's decision. Nothing has been changed yet.

If approved:
1. Change the default in `plo/solve.py` and `Solver`.
2. Make a new production solution with signed regrets. 300M deals already beat the old 2.5 billion, so 1–2 billion deals is roughly 30–60 minutes and stays inside the one-hour rule.
3. Validate it with these settings and a larger training budget, and record it as the step 3 baseline.

Worth trying next, not tried yet: discounted regrets (discounted CFR), and a stricter switching bar for thinly sampled spots, which would remove the small negative rare-branch figure.

## Reproduce

```bash
.venv/bin/python -m pytest tests/test_bestresponse.py -q
bash tools/compare_regret.sh                                  # about 3 hours
.venv/bin/python -m plo.validate data/cmp-plus-s11 --seed 11 --linear --out reports/validation/cmp-pluslin-s11.json
.venv/bin/python tools/summarize_validation.py
```

Raw results: `reports/validation/*.json`, one file per solution, every seat, with coverage by later decisions and by own reach.
