# Sharper check, float64 averages, guards (2026-12-10)

Steps 1–3 of the plan agreed after the external review. **The solution is unchanged.** Baseline v1 (`data/baseline-v1`) was re-checked with a better measuring tool; nothing was re-solved.

## In short

- **Baseline v1, held-out best-response gain over all six seats: 1.85 ± 0.03 bb/100** with the sharper check, against 1.76 ± 0.16 with the old one, same budget (120M training deals, 80M held-out deals per seat, seed 22). Label: **statistical confidence** on a lower bound of how exploitable the strategy is inside the model. It is not exploitability.
- **The interval is five times narrower** (± 0.16 to ± 0.03 for the sum; ± 0.06–0.08 to ± 0.01–0.02 per seat), because the counter-strategy and the strategy now play the held-out deals with the same random draws.
- **The in-sample figure is no longer far off:** 1.90 against the held-out 1.85 (the old check: 3.78 against 1.76). Most of the old upward bias came from reusing the same training deals at every step of the backward pass.
- **False switches into rare actions are gone.** With the stricter bar the rare-branch part is +0.002 or smaller at every seat (old: −0.002 to −0.035). That removal alone is worth +0.11 to the bound.
- **Averages are kept in float64.** Cost: about 1% speed. Regret stays float32.
- **Guards:** a config with ante or rake is refused; a tree where players reach the flop having put in different amounts is refused; the hand-tier file has a versioned name and its checksum is recorded with every solve.

## What changed in the check

| | Old check (v1) | Sharper check (v2) |
|---|---|---|
| Training deals per step of the backward pass | the same deals at every height | fresh deals per height (seed `+ 1000 × height`) |
| Held-out playouts | counter-strategy and strategy each draw their own actions | both use the same random draws (common random numbers); a counter-strategy that plays exactly like the strategy scores exactly 0 |
| Bar for leaving the strategy's mix | 2 standard errors everywhere | 2 standard errors; **3** for an action the strategy plays under 5% of the time |

Each change is covered by a test (60 tests pass).

## Results per seat (bb/100)

Same solution, same budget, same seeds for the held-out deals. "v2, rare bar 2" is the sharper check with the old bar for rare actions, run to separate the two effects.

| Seat | Old check | v2, rare bar 2 | **v2 (rare bar 3)** | In-sample, old | In-sample, v2 |
|---|---|---|---|---|---|
| UTG | 0.46 ± 0.06 | 0.44 ± 0.02 | **0.45 ± 0.02** | 0.58 | 0.45 |
| HJ | 0.33 ± 0.06 | 0.39 ± 0.01 | **0.39 ± 0.01** | 0.59 | 0.41 |
| CO | 0.29 ± 0.06 | 0.33 ± 0.01 | **0.34 ± 0.01** | 0.68 | 0.36 |
| BTN | 0.33 ± 0.07 | 0.27 ± 0.01 | **0.29 ± 0.01** | 0.74 | 0.29 |
| SB | 0.23 ± 0.07 | 0.20 ± 0.01 | **0.23 ± 0.01** | 0.70 | 0.24 |
| BB | 0.11 ± 0.08 | 0.12 ± 0.01 | **0.15 ± 0.01** | 0.48 | 0.15 |
| **Sum** | 1.76 ± 0.16 | 1.74 ± 0.03 | **1.85 ± 0.03** | 3.78 | 1.90 |

Reading it:

- **Fresh deals plus shared draws (old → "rare bar 2")** leave the sum where it was (1.76 to 1.74) and move single seats by no more than the old intervals allowed (HJ +0.06, BTN −0.06). The old per-seat figures were noisy, not wrong.
- **The stricter rare bar ("rare bar 2" → v2)** raises every seat except HJ by 0.01 to 0.03. Those were switches into actions the strategy rarely plays that cleared 2 standard errors by luck and lost money on fresh deals. A higher figure is a better lower bound here, because the held-out check is unbiased: removing losing switches makes the counter-strategy stronger.

### Rare-branch part (held-out gain from actions the strategy plays under 5% of the time)

| Seat | Old check | v2, rare bar 2 | v2 |
|---|---|---|---|
| UTG | −0.002 ± 0.003 | −0.000 ± 0.004 | +0.002 ± 0.001 |
| HJ | −0.001 ± 0.004 | −0.004 ± 0.003 | +0.001 ± 0.001 |
| CO | −0.013 ± 0.004 | −0.011 ± 0.005 | +0.001 ± 0.001 |
| BTN | −0.024 ± 0.005 | −0.021 ± 0.005 | −0.000 ± 0.001 |
| SB | −0.035 ± 0.005 | −0.032 ± 0.005 | −0.001 ± 0.001 |
| BB | −0.030 ± 0.004 | −0.030 ± 0.004 | −0.001 ± 0.001 |

No hidden profit in rare branches, and no more false switches. This closes limitation 4 in `reports/baseline_v1.md`.

### Coverage did not change

Priced shares, effective sample sizes and the height-0 tables are identical to the old check (BB 82% priced; every seat's last decision in a hand 4–61% priced; the BB's last decision 4%). That is expected: coverage depends on how deals are sampled, not on how the gain is measured. Limitations 1 and 2 still stand.

## float64 averages

The two running averages (the plain average and the linear average) are now float64; regret stays float32. Baseline v1's stored totals were well inside float32's exact range for the plain average (largest 8.05 × 10⁵) but not for the linear average (largest 3.63 × 10⁸, 0.27% of entries above 2²⁴, where float32 starts dropping small additions). float64 removes that limit.

- **Speed:** 524k deals/s with float32, 517k with float64, about 1% slower (30bb tree, same machine).
- **Memory:** on the 30bb tree about 2 GB more when validating (15.4 GB peak for the re-check). Folders saved with float32 averages load into float64.
- **100bb trees:** without limps, 6,208 decision points and 13,333 actions, which is small. With limps, 30,370 decision points and 65,230 actions: 1.07 billion cells at 20 bytes each (float32 regret plus two float64 averages), about **21.4 GB** for the solve. *Corrected 2026-12-11; this line first said 26 GB, wrongly counting regret as float64.* Not allocating the linear average when solving with the plain average would bring it to about **12.9 GB**. Validation needs more on top (a float64 copy of the average strategy is another 8.6 GB), so a 100bb check still needs a memory plan.

## Guards

- **Ante and rake:** the solver does not model either. A config with a non-zero ante or rake is now refused with a message, instead of being silently ignored.
- **Equal money in at the flop:** the v0 flop value assumes every player who sees the flop has put in the same amount. The tree builder now checks every flop ending and refuses the tree if any player has put in less. Tests confirm 30bb with limps and 100bb without limps pass.
- **Hand-tier file:** renamed to `data/nut_tiers-400boards-top0.01-seed2026.npy` (identical contents to the old `nut_tiers.npy`). Every new solve records the boards, the top share, the seed and the file's checksum (`18393323…`) in `meta.json`.

## Context for the next step (not started)

Step 4, a second version of the flop value with steadier hand tiers, is not approved. Measured while reviewing the feedback, for when it is:

- The tiers are noisy at 400 boards: with a different seed, only **62.9%** of hands land in the same tier. 4,000 against 20,000 boards agree on **87.4%**. Many hands sit near the cut-offs between tiers, so a few boards move them.
- 20,000 boards takes about 60 seconds, so steadier tiers are cheap. Changing them changes the game, so it needs a new solve and a new baseline.

## Reproduce

```bash
git checkout build/check-v2
bash tools/recheck_v2.sh      # both re-checks, about 46 minutes each
.venv/bin/python tools/summarize_validation.py solution reports/validation/baseline-v1-120m.json reports/validation/baseline-v1-120m-v2.json reports/validation/baseline-v1-120m-v2-zrare2.json
```
