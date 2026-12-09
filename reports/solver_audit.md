# Solver audit: what the code actually does (2026-12-09)

Written to answer the owner's nine questions. It separates **convergence inside the modelled game** from **accuracy against real six-max PLO4**. Code references are to `plo/kernel.py` unless stated.

## 1. Regret update

Regret matching+ (the CFR+ rule): after every update the cumulative regret is floored at zero (`regret = max(0, regret + v(a) - v)`). Negative regret is thrown away at each update. We do **not** keep signed cumulative regret and clip only when forming the strategy.

Risk: RM+ is the standard choice for full-width CFR+. With sampling, each update is noisy, and flooring every noisy update is less well studied than plain regret matching or discounted CFR. The two-player test games (Kuhn, Leduc) converge with this exact kernel, but I have not compared RM+ against signed regrets on the six-max tree. **Open item.**

## 2. Counterfactual values

- **Information set:** the full public betting history (tree node) plus the traveller's own hand class. Suit-isomorphic classes are lossless preflop, so there is no card abstraction.
- **Values:** every update is one deal. All six hands come from one shuffled deck, so card removal is respected. Four random five-card boards are dealt, and opponents' actions are drawn from their current strategies. At the traveller's node every action is evaluated on that same deal.
- **Estimator:** the sampled value of each action is an unbiased estimate of its counterfactual value. Opponents' hidden cards and their reach enter through the sampling, not as explicit weights. So these are single-deal samples, but the right single-deal samples, and they average to the counterfactual value over the many visits to each information set.
- **Trainer EVs (`plo/export.py`):** same idea, with everyone playing the final average. The hero tries every action and then continues with the solution's own strategy. Visits to a spot happen as often as opponents' actions lead there, so the hand distributions behind each figure are the right conditional ones.

## 3. Sampling variant

External-sampling MCCFR (Lanctot et al. 2009). Chance and opponents are sampled; the traveller enumerates. No explicit importance weights are applied because in external sampling the sampling probability equals the opponents'-and-chance reach, so the correction factor is exactly 1. Threads share the tables without locks; a few lost updates are accepted.

## 4. Strategy averaging

The current strategy is added to the average **at every visit** to a non-traveller's information set. This is the "simple" averaging used by standard external-sampling implementations. Visit frequency carries that player's own reach, but it also carries the other players' and chance reach, which change between iterations. So this is not literally the textbook own-reach-weighted average. It is a known and widely used approximation.

- The long seed 1 and seed 2 runs, and the pooled strategy the trainer uses, have **unweighted** averages.
- Linear weighting (weight = batch number, constant within a 2-million-deal batch) was added afterwards. It has only been used in the 10-minute trial. Regrets are not discounted, so it is "RM+ with linear averaging" (the CFR+ recipe), not Linear CFR.

## 5. What the deviation figure measures

It is **not** a full best response. For one seat:
1. On a training set of deals, estimate each action's value at every (spot, hand) cell, with everyone else on the average and the seat itself continuing with its own average afterwards.
2. At every cell with at least 30 visits where some action beats the average mix, switch to that action.
3. Play all those switches together against the average on fresh deals, and report the paired gain with a standard error.

That is one step of policy improvement, not iterated to a best response. It skips rarely visited cells. It is a valid **lower bound** on what the seat could gain, and the true best-response gain may be considerably larger.

**Correction.** The bound grows with the training budget, so figures measured with different budgets are not comparable. The "at most 0.83 bb/100" reported on 2026-12-08 used 20 million training deals and understated the gap. Same solution, more training deals:

| Seed 1 (2.5B deals) | UTG | HJ | CO | BTN | SB | BB |
|---|---|---|---|---|---|---|
| 20M training | 0.83 | 0.52 | -0.09 | -0.08 | 0.15 | 0.25 |
| 40M training | 1.59 | 2.05 | 1.99 | 1.93 | 1.58 | 1.35 |
| 80M training | 1.96 | | 3.73 | | | |

The 40M-to-80M jump for CO says most of the remaining gain sits in rarely reached spots: once the probe sees them often enough, it finds better plays there.

## 6. Validation per seat (40M training, 40M fresh deals, 95% intervals)

| Strategy | UTG | HJ | CO | BTN | SB | BB |
|---|---|---|---|---|---|---|
| Seed 1 alone (2.5B deals) | 1.59 ± 0.13 | 2.05 ± 0.13 | 1.99 ± 0.14 | 1.93 ± 0.13 | 1.58 ± 0.13 | 1.35 ± 0.13 |
| Seed 2 alone (2.7B deals) | 1.35 ± 0.13 | 1.83 ± 0.13 | 1.89 ± 0.13 | 1.80 ± 0.13 | 1.46 ± 0.13 | 1.31 ± 0.12 |
| Pooled 1+2, used by the trainer | 1.68 ± 0.13 | 1.86 ± 0.13 | 1.97 ± 0.13 | 1.89 ± 0.13 | 1.53 ± 0.13 | 1.23 ± 0.12 |

All in bb/100, lower bounds. Pooling the two seeds does not help.

Independent evidence that exists:
- The two seeds agree within 0.2 points on every opening frequency.
- The same kernel reaches near-zero exact exploitability on Kuhn and Leduc (two players only).
- A loose public comparison (`reports/phase2.md`).

What does not exist yet:
- A real best response on the six-max tree.
- A cross-check of the same game in another solver.

## 7. Flop values (v0)

Every preflop line ends one of three ways:
- **Everyone else folds:** exact.
- **All-in, no betting left:** showdown equity over 4 random complete boards per deal, against the opponents' actual hidden hands in that deal. Exact 4-card Omaha evaluation, ties split. This is a sampled runout, unbiased per deal.
- **Flop with betting left (most pots):** the same sampled equity, times a realization factor, then rescaled so the pot pays out exactly. The factor is `1 + (table - 1) x min(1, SPR / 3.5)`. The table has two rows: in position (last live player to act after the flop) and out of position. Its columns are thirds of hands by how often they make a top-1% hand over 400 random boards:

| | low | mid | high |
|---|---|---|---|
| Out of position | 0.80 | 0.90 | 1.05 |
| In position | 0.95 | 1.05 | 1.15 |

The table is a guess. No postflop betting is modelled: no fold equity, no bluffing, no multiway play beyond this factor. This is the largest gap between the model and real PLO4.

## 8. Game definition

- **Players and stacks:** six-handed, every stack 30bb.
- **Blinds:** 0.5/1, no ante, **no rake**.
- **Actions:** fold, check, call, limp (the small blind may complete), and one raise size, pot.
- **All-in rule:** a raise using 60% or more of the stack becomes all-in. At 30bb: open to 3.5 (the small blind opens to 3), 3-bet to about 9–12, then all-in.
- **Callers:** at most 2 callers per raise; a capped player may only fold or raise, or call when the call is all-in. Limps don't count toward the cap.
- **Scope:** preflop only. 7,482 decision points, 15,933 actions, all 16,432 hand classes at each.

## 9. Coverage

The solver solves the **whole preflop tree under these rules**, not just the trainer's 35 spots. The 35 spots are only what is priced and exported for practice. Missing compared with real play:
- other raise sizes;
- more than two callers;
- rake;
- unequal stacks and antes;
- any postflop strategy.

## Summary: what is approximated

**Inside the model:**
- Sampling noise.
- RM+ under sampling (untested choice).
- Simple averaging.
- Under-converged rarely reached spots: a lower bound of about 1.3 to 2 bb/100 per seat at a 40M probe, and up to 3.7 at an 80M probe.

**Model against real PLO4:**
- Postflop replaced by equity times a guessed table (largest).
- One raise size.
- The two-caller cap.
- The 60% all-in rule.
- No rake.
- Symmetric 30bb stacks.
