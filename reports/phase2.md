# Phase 2 report: 6-handed, 30bb, limps allowed, v0 flop values

All of this is a **v0 estimate**: flop values come from equity times a guessed realization table (`config.toml`), not from postflop solves. The trainer must say so until Phase 5.

## What was run

| | Seed 1 | Seed 2 |
|---|---|---|
| Deals solved | 2.51 billion | 2.68 billion |
| Time | about 70 min (30 + 40) | about 70 min (30 + 40) |
| Settings | 6 seats, 30bb, 0.5/1 blinds, no ante, no rake, pot raises, 60% all-in rule, 2 callers per raise, limps on, 4 random boards per deal | same |

Solution files: `data/trial-s1/`, `data/trial-s2/` (each has `meta.json` with version, deals, seed and settings, plus the two tables). Not in git (about 2 GB each).

## The three Phase 2 checks

After the first 30-minute runs (816M and 970M deals) the same checks passed, but the figures moved a lot when we solved longer (see "What changed"), so only the longer runs are reported below.

- **Kuhn and Leduc** through the same solver code as the real tree: Kuhn value within 0.003 of -1/18, Leduc within 0.005 of -0.0856, and both nearly unexploitable by exact best-response (`make test`).
- **Two seeds agree within 1 point on every seat**: PASS. Largest gap 0.2 points. Run `.venv/bin/python -m plo.check data/trial-s1 data/trial-s2`.
- **Opening ranges widen from UTG to BTN**: PASS in both runs (raise: 15.2, 18.3, 23.0, 30.8).

## Our numbers (seed 1; seed 2 is within 0.2 points everywhere)

| Seat | Raise first in | Limp first in |
|---|---|---|
| UTG | 15.2 | 7.3 |
| HJ | 18.3 | 6.0 |
| CO | 23.0 | 5.3 |
| BTN | 30.8 | 6.0 |
| SB | 31.6 | 40.4 |

Facing the first raise (only folds in between), 3-bet / call / fold:

| Seat vs opener | vs UTG | vs HJ | vs CO | vs BTN |
|---|---|---|---|---|
| BB | 5.3 / 65.4 / 29.3 | 5.6 / 65.9 / 28.5 | 6.4 / 66.8 / 26.8 | 8.2 / 68.5 / 23.3 |
| SB | 6.7 / 17.7 / 75.6 | 7.1 / 18.0 / 74.9 | 8.1 / 18.3 / 73.7 | 9.9 / 18.6 / 71.5 |
| BTN | 7.2 / 10.8 / 82.0 | 7.6 / 11.0 / 81.4 | 8.5 / 11.1 / 80.4 | n/a |

## How far from perfect (measured, seed 1, after 2.5 billion deals)

**Correction (2026-12-09):** the figures below used 20 million training deals and understate the gap. With 40 million the same solution shows 1.3 to 2.1 bb/100 per seat, and CO reaches 3.7 at 80 million. See `reports/solver_audit.md`, section 5. Read the table below only as a like-for-like comparison with the 30-minute runs.

Most any one seat could gain per 100 hands by switching to the action that looked best against the others' average play, chosen on 20 million deals and scored on 20 million fresh ones (a lower bound on the true figure):

| UTG | HJ | CO | BTN | SB | BB |
|---|---|---|---|---|---|
| 0.83 | 0.52 | -0.09 | -0.08 | 0.15 | 0.25 |

Each figure is in bb/100, plus or minus about 0.1 (a negative figure is just noise around zero). After the first 30 minutes the same measure read 2.9, 3.4, 3.3, 2.9, 2.5 and 1.9, so the solve is much closer to settled, with UTG still the loosest at about 0.8 bb/100. With three or more players this method has no guarantee of reaching an equilibrium, so we only report this measured number.

## Comparison with public figures

Sources and caveats are in `reports/public_sources.md`. None is a clean, rake-free, 30bb exact solve, so read this as a bracket, not a benchmark. A "gap" below is our number minus theirs, in points.

**What changed with the longer solve.** Raise-first-in went up 0.5 to 1.8 points (UTG 14.7 to 15.2, BTN 29.0 to 30.8), limps fell a lot (UTG 11.5 to 7.3, HJ 9.5 to 6.0, CO 8.1 to 5.3), and BB defence got slightly tighter. So the earlier statement that opening ranges were stable was too strong: the limp frequencies in particular were an unconverged artifact in part. They may keep falling.

**First-in raise, against SolvePoker (says decoded from MonkerSolver; stack depths 20bb and 50bb; no rake stated).** I interpolated to 30bb in a straight line between their 20bb and 50bb columns.

| Seat | Ours | SolvePoker at 30bb (interpolated) | Gap |
|---|---|---|---|
| UTG | 15.2 | 14.0 | +1.2 |
| HJ | 18.3 | 16.8 | +1.5 |
| CO | 23.0 | 21.1 | +1.9 |
| BTN | 30.8 | 29.2 | +1.6 |

Within 2 points on every seat (we are 1.2 to 1.9 looser; the first, shorter solve was within 0.7). Their widening with depth (BTN 26.2 at 20bb, 35.3 at 50bb) is the same shape as ours.

**Against VIP-Grinders (coach advice, 100bb, rake-based):** open ranges UTG 10-13, HJ 14-17, CO 22-26, BTN 32-38. Ours at 30bb: UTG +2.2 to +5.2, HJ +1.3 to +4.3, CO -3.0 to +1.0, BTN -7.2 to -1.2. The BTN gap exceeds 5 at the loose end. Explanation: their figures are for 100bb with rake; solver ranges widen with depth (SolvePoker BTN goes 35.3 to 47.4 from 50 to 100bb), so a 30bb BTN opening 31% against their 32-38% at 100bb is the expected direction.

**Against QuintAce (a trained model, not an exact solve; 100bb with 3% rake):**

| Gap over 5 points | Ours | Theirs | Explanation |
|---|---|---|---|
| UTG limp | 7.3 | under 0.5 | They charge 3% rake, which punishes limping and multiway pots; we have none. I suspect the v0 flop values also flatter limping (equity is realized almost in full in multiway pots), but I have not tested that. It cannot be settled until postflop solves exist (Phase 5). |
| HJ, CO limp | 6.0, 5.3 | under 0.5, 7.6 at 50bb (CO) | Same reasons; CO is within 3 points of their 50bb figure. |
| BTN limp | 6.0 | 36.9 at 50bb | They limp far more. We raise 31 against their 12.8 at 50bb. We do not know why their model prefers limping so much; one suspect is their rake being different from ours, but we cannot tell. |
| SB limp | 40.4 | 45.1 at 100bb; SolvePoker "about a quarter" at 20-30bb | Within 5 of QuintAce; 15 above SolvePoker. No rake favors completing. |
| BB 3-bet vs BTN open | 8.2 | 17.8 at 50bb, 10.1 at 100bb | Within 2 of their 100bb figure; at 50bb they 3-bet far more than us. |
| BB defend vs BTN (3-bet + call) | 76.7 | 59.4-69.2 at 100bb | 7 to 17 above. No rake and a pot-sized open of 3.5 into a 1.5 pot give the BB a good price. |
| BB defend vs UTG | 70.7 | 20-25 (VIP-Grinders, 100bb) | A big gap. Their advice is for 100bb with rake; we also found that BB defends a lot here. Expect it to narrow at 100bb in Phase 4. |

SB 3-bet vs BTN: ours 9.9; VIP-Grinders 15-20 at 100bb (gap 5.1 to 10.1).

## What this tells us

- The raise ranges first in track the one source that looks like solver output, and widen the way every source says they should.
- The limping we find is real in the solver's terms (no rake, 30bb) but is the biggest unexplained difference from the sources, and the most exposed to the v0 flop values. Treat our limp frequencies as the least trustworthy part. They fell by a third when we solved longer and may fall further.
- Blind defence is wide. Rake-free, shallow-stack, pot-sized-open reasons explain most of it, but it also may be inflated by v0 realization of 1.0 in short-stack pots.
- Nothing here has been checked against a human expert. Before the owner relies on any of it, they should look at the actual hands.
