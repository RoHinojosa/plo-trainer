# Step 1: stabilizing the solver (2026-12-09)

Ground truth comes from small games where exploitability is exact: two-player Kuhn, three-player Kuhn (48 information sets, new) and two-player Leduc. The score is **NashConv**: the sum, over players, of the exact best-response gain against the average strategy, in chips per hand. Zero is an exact equilibrium. Raw numbers are in `reports/bench_cfr.json`; rerun with `.venv/bin/python tools/bench_cfr.py`.

Setup: same kernel as the real tree. Four variants, one work unit vs 24 in parallel, 3 seeds each. Budgets: 2M deals (Kuhn) and 4M (Leduc), in 200 equal batches.

## Results (NashConv, mean ± sd over 3 seeds, one work unit, full budget)

| Variant | Kuhn 2p plain | Kuhn 3p plain | Leduc plain | Kuhn 2p linear | Kuhn 3p linear | Leduc linear |
|---|---|---|---|---|---|---|
| **RM+, visit-weighted average (current)** | 0.0021 ± 0.0004 | 0.0081 ± 0.0008 | 0.0274 ± 0.0022 | 0.0017 ± 0.0006 | 0.0058 ± 0.0010 | 0.0214 ± 0.0033 |
| **Signed regret, visit-weighted average** | **0.0008 ± 0.0000** | **0.0027 ± 0.0005** | **0.0107 ± 0.0020** | 0.0009 ± 0.0002 | 0.0061 ± 0.0053 | 0.0653 ± 0.0362 |
| RM+, own-reach-weighted average | 0.0020 ± 0.0003 | 0.0082 ± 0.0009 | 0.0280 ± 0.0024 | 0.0015 ± 0.0003 | 0.0059 ± 0.0010 | 0.0227 ± 0.0038 |
| Signed regret, own-reach-weighted average | 0.0014 ± 0.0005 | 0.0094 ± 0.0045 | 0.2318 ± 0.2328 | 0.0018 ± 0.0005 | 0.0182 ± 0.0197 | 0.2956 ± 0.2533 |

The same ordering already holds at 5% and 20% of the budget.

## Findings

1. **Signed regrets beat regret matching+ under sampling.** Signed cumulative regret, with the positive part taken only when forming the strategy, has 2.5 to 3 times lower NashConv in all three games, including the three-player one. So flooring every sampled update, our current rule, is a real handicap with sampling.
2. **Linear averaging only pairs with RM+.** With RM+ it improves the plain average by 20 to 30%. With signed regrets it is unstable (Leduc 0.065 ± 0.036 against 0.011 plain), because it gives the most weight to late, still-oscillating strategies without discounting regrets to match. The 10-minute linear-averaging trial was run with RM+, so its conclusion stands only for RM+.
3. **Own-reach-weighted averaging does not help.**
   - What was tried: an unbiased estimator. At the traveller's own nodes it adds the strategy weighted by own reach divided by the probability that the sampled opponents' actions led there.
   - With RM+ it is indistinguishable from visit-weighted averaging.
   - With signed regrets it is very noisy, because the dividing probability gets tiny when opponents play near-pure strategies (Leduc NashConv 0.06 to 0.5).
   - Visit-weighted averaging is theoretically biased, since it also carries the other players' reach, but it measured as good as or better than the alternative in every game. **Decision: keep visit-weighted averaging.** Exact own-reach weighting needs full-width enumeration, which is impossible at our size.
4. **Lost updates from multithreading.**
   - **Tiny tables:** two-player Kuhn (12 information sets) with 24 threads loses up to 19% of updates. Worse, it stalls convergence: NashConv stays at 0.047, against 0.0026 single-threaded. A separate test (24 threads with one work unit, and one thread with 24 work units) shows the damage comes from real concurrency, not from how the work is split. Three-player Kuhn and Leduc lose at most 1% and converge the same as single-threaded.
   - **Real 30bb tree:** no lost visit-count updates in about 29 million deals with 24 threads (the shared count matched the private count exactly). Same budget (9.6 million deals), same seed, 24 threads vs 1 thread: opening frequencies agree within 0.1 point, and the hand-by-hand difference (22.3 points) is the same size as the difference between two seeds at 24 threads (22.2 points). **No detectable effect at this budget**; per-hand noise dominates.
   - **Tests:** the existing Kuhn and Leduc tests run 8 parallel work units and are therefore mildly affected by this, but they still pass. They are kept unchanged.
5. **Regression tests kept and extended:** 42 tests pass. New tests:
   - three-player Kuhn has 48 information sets and reaches NashConv < 0.01 with signed regrets;
   - NashConv equals the sum of the per-player best-response gains;
   - one work unit loses no updates.

## Recommendation

Switch the default to **signed regrets with the plain visit-weighted average**. It is one switch (`opts=0`), and it is the best variant in every test game, including the three-player one.

Not done yet: confirming it on the 30bb tree. That needs the step 2 best-response check, so the default stays as it is until then. No long solves were started.

Not tried here, and the natural next candidate: discounted CFR (regrets and averages both discounted), which is designed to work with sampling.

## Code changes

- `plo/kernel.py`: option bits `RM_PLUS`, `REACH_AVG`, `COUNT`. Kuhn now deals for any number of players.
- `plo/solver.py`:
  - `Solver(opts=...)`, defaulting to the old behaviour;
  - `lost_updates()`.
- `plo/smallgames.py`:
  - n-player Kuhn;
  - exact value and best response for any number of players;
  - `nash_conv`, `per_node`.
- `tools/bench_cfr.py`.
