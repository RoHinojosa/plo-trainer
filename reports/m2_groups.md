# M2: what hand groups cost (2026-12-12)

Second milestone of `POSTFLOP_PLAN.md`. Branch `build/dcfr`. Raw numbers: `reports/m2_groups.json`. Rerun: `.venv/bin/python tools/m2_groups.py` with the options in its header (each run is 3–4 minutes; the whole set took about 75 minutes with the machine to itself).

## In short

- **256 groups per street costs 3.5–7.7% of the pot** in the M1 games, against under 0.5% for the same solver playing every hand separately for the same number of iterations. 1,024 groups brings that to 2.6–6.1%: each 4× step removes only a quarter to a third of the loss. The monotone flop is the worst at every size.
- **The river cannot use more groups.** A river board has only 74–104 distinct showdown strengths, so river groups by strength alone stop at about 100 however many are allowed. The river is also the largest single source of loss: 2.0% of the pot alone on the dry flop, 4.7% on the monotone one.
- **Blockers fix most of the river.** Keeping 256 river groups, but as 64 strength levels × 4 levels of how many of the opponent's strongest holdings our cards remove, cuts the monotone river's loss from 4.7% to 2.4%. With every street grouped, it brings the totals to **3.3 / 5.3 / 5.6% of the pot**, as good as or better than 1,024 groups by strength alone (2.6 / 4.2 / 6.1%) at a quarter of the table size.
- **The cheap river strength costs nothing measurable.** The measure the full solve can afford during play (the share of the board's two-card holdings a hand's best pair beats) gives the same loss as the exact four-card ranking at 256 groups: 3.6 / 6.1 / 7.7% against 3.5 / 5.9 / 7.7%.
- **Recommendation:** 256 groups per street, one byte per entry. The flop and turn come from tables in memory (0.4 GB and 3.2 GB). The river is computed during play, as strength × blockers.

Every figure here is exact, computed in a small game (label: **solved game theory, for this small game only**): the solver plays one strategy per group, and a counter-strategy that sees every hand separately is computed exactly against it.

## Method

- **Games:** the three M1 games: BTN opens, BB calls, SPR 3.5, ranges from Baseline v2 (about 1,950 hands each), K♠7♦2♣, J♥T♥8♣, 9♠6♠3♠, 42 turn-and-river boards from a 7-card deck, heads-up menu.
- **Groups are built as the full solve will build them:** over every possible hand on that board (211,876 on a flop), not just the hands in the range.
  - Flop and turn: each hand's distribution of river strength over every possible runout (flop) or river card (turn), as a 50-step cumulative histogram, grouped by k-means.
  - River: strength cut into equal shares of all live hands.
- **Grouped solve:** the exact solver (full width, DCFR) pools regrets over each group's hands, weighted by how likely each hand is, so every hand in a group plays the same strategy. 150 iterations.
- **Score:** what a counter-strategy that sees every hand wins against the grouped average, both players added, as a share of the 7.5bb pot. The exact solver with no groups reaches 0.27–0.44% at 150 iterations: that is the floor of this measurement.

## Results (share of pot after 150 iterations)

| Groups per street | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ |
|---|---|---|---|
| None (every hand separate), for reference | 0.41 | 0.27 | 0.44 |
| 64 | 5.08 | 7.90 | 9.73 |
| 256 | 3.52 | 5.88 | 7.65 |
| 1,024 | 2.64 | 4.17 | 6.07 |
| 256, cheap river strength | 3.55 | 6.07 | 7.66 |
| **256, river = 64 strength × 4 blocker levels** | **3.28** | **5.33** | **5.63** |

The same, per player, in bb per 100 hands of this spot (BB / BTN), for 256 groups: K♠7♦2♣ 12.3 / 14.1; J♥T♥8♣ 22.0 / 22.2; 9♠6♠3♠ 35.3 / 22.1. With the blocker river: 11.8 / 12.8; 20.4 / 19.5; 26.4 / 15.8. The monotone flop's loss falls mostly on the BB, which acts first.

**Where the loss comes from** (256 groups, only one street grouped, every other street played hand by hand):

| Street grouped | K♠7♦2♣ | 9♠6♠3♠ |
|---|---|---|
| Flop only | 1.45 | 2.48 |
| Turn only | 1.68 | 2.80 |
| River only, by strength | 1.98 | 4.67 |
| River only, strength × blockers | 1.69 | **2.44** |
| All three, by strength | 3.52 | 7.65 |

**Distinct river strengths per board** (7 boards per flop): K♠7♦2♣ 74–76, 9♠6♠3♠ 92–104. 256 groups use 66 and 93 of them, 1,024 groups 72 and 98. More river groups by strength are empty.

**What 150 iterations means:** the grouped curves still fall slowly (for example 9♠6♠3♠ with blockers: 6.4% at 100 iterations, 5.6% at 150). The figures above slightly overstate the loss at full convergence. The differences between rows are much larger than that drift.

## How far to trust it

- **One line, three flops, a 7-card runout deck.** These are the line and flops of M1. 3-way pots and deeper SPRs are not measured.
- **At 1,024 groups the subgame ties fewer hands than the full game would.** With about 1,950 hands per range, 90–95% of the range's weight shares a group with another hand at 1,024 groups (99–100% at 64 and 256). In the full game every group is full. So 1,024 looks slightly better here than it would be; 64 and 256 are measured fairly.
- **Compare with sampling error:** the sampled engine on these games was 3.6–3.9% of the pot from exact after 300M deals (M1). At 256 groups with blockers, the grouping loss is about the same size as that.

## Costs for the full solve

| | Size | Build |
|---|---|---|
| Flop table: 1,755 distinct flops × 211,876 hands, 1 byte (B ≤ 256) | 0.37 GB | about 15 s per flop (10 s features, k-means); about 7 hours of one core, about 1 hour on the machine (estimate) |
| Turn table: 16,432 distinct four-card boards × 194,580 hands, 1 byte | 3.2 GB (6.4 GB at 2 bytes for B = 1,024) | about 6 s per board (1.8 s features, k-means); about 26 hours of one core, 3–4 hours on the machine (estimate) |
| River, during play: two-card holding scores for the board, then strength and blockers for both hands | nothing stored | 68 µs per board (measured). The sampled engine spends about 18 µs per deal per thread today, so this could make deals several times slower. **M3 must measure it**; ways to cut it are listed below. |

The plan's earlier turn table figure (4.4 GB) was too high: the turn table needs one entry per four-card board, and there are 16,432 of them after swapping suits.

Ways to cut the river cost, for M3: reuse the turn's pair scores (only the 6 board triples that include the river card are new, 60% of the work); score only the pairs the two hands need and use a table of where each score ranks among the board's holdings; or skip the river measure on deals where no one reaches a river decision.

## For the owner's review

1. **B = 256 per street, river as 64 strength levels × 4 blocker levels** (recommended). It fits one byte per entry, the turn table fits in memory (3.2 GB), and it measures as good as 1,024 groups by strength alone. The rest of the loss is spread across streets (1.5–2.8% of the pot each alone); the next step would be blocker or draw features on the flop and turn, not more groups.
2. **Table builds:** flop (about 1 hour) and turn (3–4 hours, estimated), once B is fixed. Asked first.
3. **The river measure's speed** is the main open risk for M3.

## Addendum (2026-12-12): the river grouping used during play

After the owner's approval, the river groups the full solve computes during play (`groups.river_play`) differ from the version measured above in two ways:
- strength comes from the cheap measure, in 64 levels;
- the blocker level counts each card's share of the top holdings without the small correction for top holdings made of two of the hand's own cards. It is cut at exact equal shares of all live hands, which are counted cheaply.

Measured the same way (256 groups, every street grouped, 150 iterations): **3.44 / 5.16 / 5.78%** of the pot, against 3.28 / 5.33 / 5.63% for the version above. The same, within the drift between iterations. It takes about 80 µs per board.

## Tests

`tests/test_groups.py` (6 tests):
- river strength equals the brute-force share of live hands beaten;
- turn features are cumulative histograms, and a full house never ends below the middle;
- k-means finds separated clusters;
- one group per hand gives exactly the solver with no groups;
- grouped strategies are shared within each group and lose to a counter-strategy that sees every hand;
- the blocker measure counts the strongest holdings a hand removes.
