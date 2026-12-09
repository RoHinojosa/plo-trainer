# Phase 2 report: 6-handed, 30bb, limps allowed, v0 flop values

All of this is a **v0 estimate**: flop values come from equity times a guessed realization table (`config.toml`), not from postflop solves. The trainer must say so until Phase 5.

## What was run

| | Seed 1 | Seed 2 |
|---|---|---|
| Deals solved | 816 million | 970 million |
| Time | about 30 min | about 30 min |
| Settings | 6 seats, 30bb, 0.5/1 blinds, no ante, no rake, pot raises, 60% all-in rule, 2 callers per raise, limps on, 4 random boards per deal | same |

Solution files: `data/trial-s1/`, `data/trial-s2/` (each has `meta.json` with version, deals, seed and settings, plus the two tables). Not in git (about 2 GB each).

## The three Phase 2 checks

- **Kuhn and Leduc** through the same solver code as the real tree: Kuhn value within 0.003 of -1/18, Leduc within 0.005 of -0.0856, and both nearly unexploitable by exact best-response (`make test`).
- **Two seeds agree within 1 point on every seat**: PASS. Largest gap 0.8 points (UTG raise + limp). Raise-only gaps are 0.3 or less. Run `.venv/bin/python -m plo.check data/trial-s1 data/trial-s2`.
- **Opening ranges widen from UTG to BTN**: PASS in both runs (raise: 14.7, 17.3, 21.5, 29.0).

## Our numbers (average of the two seeds, rounded)

| Seat | Raise first in | Limp first in |
|---|---|---|
| UTG | 14.7 | 11.5 |
| HJ | 17.3 | 9.5 |
| CO | 21.5 | 8.1 |
| BTN | 29.0 | 8.1 |
| SB | 31.6 | 40.0 |

Facing the first raise (only folds in between), 3-bet / call / fold:

| Seat vs opener | vs UTG | vs HJ | vs CO | vs BTN |
|---|---|---|---|---|
| BB | 7.2 / 63.6 / 29.2 | 7.4 / 63.9 / 28.7 | 8.0 / 64.7 / 27.3 | 9.5 / 66.3 / 24.3 |
| SB | 9.1 / 17.6 / 73.3 | 9.5 / 17.6 / 73.0 | 10.2 / 17.8 / 72.1 | 11.7 / 17.8 / 70.6 |
| BTN | 10.0 / 11.7 / 78.3 | 10.0 / 12.0 / 78.0 | 10.3 / 12.5 / 77.2 | n/a |

## How far from perfect (measured, seed 1)

Most any one seat could gain per 100 hands by switching to the action that looked best against the others' average play, chosen on 20 million deals and scored on 20 million fresh ones (a lower bound on the true figure):

| UTG | HJ | CO | BTN | SB | BB |
|---|---|---|---|---|---|
| 2.9 | 3.4 | 3.3 | 2.9 | 2.5 | 1.9 |

Each figure is in bb/100, plus or minus 0.12. So these strategies are **not yet close to settled**: any seat can still pick up about 2 to 3 bb/100. The opening ranges are stable, but the finer mixing is not. With three or more players this method has no guarantee of reaching an equilibrium, so we only report this measured number.

## Comparison with public figures

Sources and caveats are in `reports/public_sources.md`. None is a clean, rake-free, 30bb exact solve, so read this as a bracket, not a benchmark. A "gap" below is our number minus theirs, in points.

**First-in raise, against SolvePoker (says decoded from MonkerSolver; stack depths 20bb and 50bb; no rake stated).** I interpolated to 30bb in a straight line between their 20bb and 50bb columns.

| Seat | Ours | SolvePoker at 30bb (interpolated) | Gap |
|---|---|---|---|
| UTG | 14.7 | 14.0 | +0.7 |
| HJ | 17.3 | 16.8 | +0.5 |
| CO | 21.5 | 21.1 | +0.4 |
| BTN | 29.0 | 29.2 | -0.2 |

All within 1 point. Their widening with depth (BTN 26.2 at 20bb, 35.3 at 50bb) is the same shape as ours.

**Against VIP-Grinders (coach advice, 100bb, rake-based):** open ranges UTG 10-13, HJ 14-17, CO 22-26, BTN 32-38. Ours at 30bb: UTG +1.7 to +4.7, HJ +0.3 to +3.3, CO -4.5 to -0.5, BTN -9.0 to -3.0. The BTN gap exceeds 5 at the loose end. Explanation: their figures are for 100bb with rake; solver ranges widen with depth (SolvePoker BTN goes 35.3 to 47.4 from 50 to 100bb), so a 30bb BTN opening 29% against their 32-38% at 100bb is the expected direction.

**Against QuintAce (a trained model, not an exact solve; 100bb with 3% rake):**

| Gap over 5 points | Ours | Theirs | Explanation |
|---|---|---|---|
| UTG limp | 11.5 | under 0.5 | They charge 3% rake, which punishes limping and multiway pots; we have none. I suspect the v0 flop values also flatter limping (equity is realized almost in full in multiway pots), but I have not tested that. It cannot be settled until postflop solves exist (Phase 5). |
| HJ, CO limp | 9.5, 8.1 | under 0.5, 7.6 at 50bb (CO) | Same reasons; CO is within 1 point of their 50bb figure. |
| BTN limp | 8.1 | 36.9 at 50bb | They limp far more. We raise 29 against their 12.8 at 50bb. We do not know why their model prefers limping so much; one suspect is their rake being different from ours, but we cannot tell. |
| SB limp | 40.0 | 45.1 at 100bb; SolvePoker "about a quarter" at 20-30bb | Within 5 of QuintAce; 15 above SolvePoker. No rake favors completing. |
| BB 3-bet vs BTN open | 9.5 | 17.8 at 50bb, 10.1 at 100bb | Matches their 100bb figure; at 50bb they 3-bet far more than us. |
| BB defend vs BTN (3-bet + call) | 75.8 | 59.4-69.2 at 100bb | 7 to 16 above. No rake and a pot-sized open of 3.5 into a 1.5 pot give the BB a good price. |
| BB defend vs UTG | 70.8 | 20-25 (VIP-Grinders, 100bb) | A big gap. Their advice is for 100bb with rake; we also found that BB defends a lot here. Expect it to narrow at 100bb in Phase 4. |

SB 3-bet vs BTN: ours 11.7; VIP-Grinders 15-20 at 100bb (gap 3.3 to 8.3).

## What this tells us

- The raise ranges first in track the one source that looks like solver output, and widen the way every source says they should.
- The limping we find is real in the solver's terms (no rake, 30bb) but is the biggest unexplained difference from the sources, and the most exposed to the v0 flop values. Treat our limp frequencies as the least trustworthy part.
- Blind defence is wide. Rake-free, shallow-stack, pot-sized-open reasons explain most of it, but it also may be inflated by v0 realization of 1.0 in short-stack pots.
- Nothing here has been checked against a human expert. Before the owner relies on any of it, they should look at the actual hands.
