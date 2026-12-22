# M5 plan: preflop and postflop solved as one game (proposal, 2026-12-13)

Fifth milestone of `POSTFLOP_PLAN.md`. The owner asked for a plan on 2026-12-13. **Nothing is built or run until the owner approves.**

Branch `build/dcfr`. Measured inputs: `tools/m5_budget.py`, raw numbers in `reports/m5_budget.json`.
- The `reach` step walks Baseline v2's preflop strategy over 2M sampled deals.
- The `speed` step times every kept line's tree in the line solver.

Labels as always: figures from walking Baseline v2 are **measured** (sampling error under 0.1 point). Speeds and wall-clock times are **estimates** until step B below measures them in the real game.

## Update 2026-12-13: plan approved; steps A and B done

The owner approved the plan as proposed, with both decisions.

**Step A, build and test: done** (commit `548762d`, plus the check fix below).
- Tables are sized by street. Each node's columns sit together, one hand's actions next to each other.
- Today's games are unchanged: Leduc and the 30bb preflop game give identical tables before and after, on one thread.
- The joint game with no kept lines gives the preflop game's tables, seed for seed (test).
- Kuhn cards on a small joint game (3 seats, a short preflop tree, every flop played on the postflop trees): the three exact best responses win 0.0255, 0.0039 and 0.0007 bb in total at 0.3M, 3M and 30M deals. Chips add up exactly. Label: **solved game theory, small game**.
- The joint deal gives every seat the same groups as the line solver's tables on the hand's own board (test, 200 deals of six hands).
- Whole suite: 94 earlier tests pass, plus 7 new ones.

**Step B, full-size short run (20M deals, `data/m5-smoke`, 6.9 GB on disk):**

| | Measured |
|---|---|
| Tree | 7,482 / 1,910 / 7,112 / 16,314 decision nodes (preflop / flop / turn / river); 616M cells |
| Solve memory, peak | **11.0 GB** (plan: about 10.8 plus working memory) |
| Speed | 133,000–141,000 deals/s |
| River group worked out | 68% of deals at first, 87–89% by 20M |
| Check memory, largest seat (BB), peak | 11.1 GB (check tables 4.7 GB) |
| Check time | 51–56 s per seat for 2M deals; BTN has 6 decision levels, BB 7, the others 8 |

- **The speed is not yet the trial's speed.** The solve starts from untrained preflop play, which spreads hands over every line. Walks into the big lines run at 2–5% of deals here, against 9–31% under Baseline v2's play. As preflop play concentrates, more deals reach the postflop trees and the speed falls toward the plan's 35,000–50,000.
- **At 20M deals the check prices nothing yet** (no hand of any seat is visited 30 times). That is expected so early and says nothing about the trial.
- **One fix came out of step B.** The check's coverage summary made full-size copies of the hero's tables, and the BB check ran out of memory under the 17 GB cap (nothing else was affected). The summary now works node by node for the joint game; today's games keep the old code. Its median sample size is read from a histogram, so it is exact only to within 12%.

**Step C, the trial, asked first:**
- 300M deals, saved every 50M: between 0.6 hours (today's speed) and 2.1 hours (the plan's slowest), estimate.
- Then the check on all six seats at the preflop check's budget (40M training and 40M held-out deals per seat): about 2 hours, estimate.
- Compared with Baseline v2 at the same count, using its saved 302M-deal checkpoint, and with Baseline v2 at 1.8B.

## In short

- **The full game is smaller than the plan assumed.**
  - 112 kept lines (56 heads-up, 56 three-way) hold 75.2% of deals.
  - Their trees have 55,656 postflop actions, not the 141,097 in the plan: that figure predates the owner's cap of 2 raises in 3-way pots.
  - Postflop strategy: **4.25 GB**, not 9.0. Whole solve: about **11 GB**, not 15.7.
- **Speed (estimate): 35,000–50,000 deals a second.**
  - 1 billion deals would take 6–8 hours; the 300M-deal trial 1.7–2.4 hours.
  - The plan's guess was 15,000–40,000.
- **Rare lines get little training.**
  - Each seat's training walk passes through a line only when everyone else's sampled actions lead there.
  - The six biggest lines get a visit for each seat on at least 8.8% of deals. Line 38 and later get under 0.4%; the rarest under 0.06%.
  - Giving every line the training M3 and M4 had (300M deals) would take 500 billion deals, which is out of reach. It is also not needed: a line's errors cost each seat in proportion to how often the seat gets there.
  - So the trial measures what matters: each seat's best response over the whole game, preflop and postflop together.
- **Two decisions for the owner** (section 7):
  - the frozen Baseline v2 flop value for the 1.2% of pots outside the kept lines;
  - dropping the second (batch-weighted) average from the solve.

## 1. What the full game holds (measured)

Baseline v2's strategy, 2M deals with card removal:

| | Share of deals |
|---|---|
| Flop with betting left | 76.4% |
| Heads-up | 58.8% |
| 3-way | 17.1% |
| 4-way or more | 0.44% |
| **Kept lines: 112** (heads-up 58.4%, 3-way 16.8%) | **75.2%** |
| Other 857 lines | 1.2% (heads-up and 3-way 0.75%, 4-way or more 0.44%) |

- The kept lines are the heads-up and 3-way lines, largest first, until they hold 99% of that reach.
- The plan's 121 came from 300,000 played deals. 112 comes from walking the strategy directly over 2M deals; the reach they hold is the same (75.1% then, 75.2% now).
- Stack-to-pot ratios in the kept lines run from 0.5 to 14.5 heads-up, and 0.33 to 9.7 three-way.

Postflop actions in the kept lines (flop / turn / river):

| | Lines | Actions | Seat walks per deal |
|---|---|---|---|
| Heads-up | 56 | 1,222 / 4,450 / 11,494 | 5.85 |
| 3-way | 56 | 3,180 / 11,310 / 24,000 | 3.57 |
| **All kept** | **112** | **4,402 / 15,760 / 35,494** | **9.42** |

"Seat walks per deal": how many times, on average, one deal sends a seat's training walk into a kept line's postflop tree.

The largest lines:

| # | Line (after the flop, first to act first) | Pot | Reach | Visits per seat (per deal) | Actions |
|---|---|---|---|---|---|
| 1 | SB / BB (SB raises, BB calls) | 6.0 | 8.15% | 22.5% / 9.6% | 26 / 134 / 338 |
| 2 | BB / BTN | 7.5 | 7.53% | 11.3% / 20.4% | 26 / 106 / 250 |
| 3 | BB / CO | 7.5 | 6.72% | 10.4% / 24.1% | 26 / 106 / 250 |
| 4 | BB / HJ | 7.5 | 6.02% | 9.7% / 27.6% | 26 / 106 / 250 |
| 5 | BB / UTG | 7.5 | 5.34% | 8.8% / 31.0% | 26 / 106 / 250 |
| 6 | SB / BB (SB limps, BB checks) | 2.0 | 5.11% | 13.3% / 10.3% | 26 / 222 / 1,002 |
| 7 | SB / BB (another pot of 6) | 6.0 | 4.83% | 13.5% / 9.5% | 26 / 134 / 338 |
| 8 | SB / BB / BTN (M4's line) | 10.5 | 2.26% | 10.6% / 3.4% / 6.7% | 75 / 195 / 315 |

## 2. Memory (measured from the tree counts)

| Part | GB |
|---|---|
| Preflop tables (15,933 actions × 16,432 hand classes × 12 bytes) | 3.14 |
| Postflop tables (128 flop textures, 16 turn textures, 16 river levels, 256 groups, 12 bytes) | 4.25 |
| Group tables in memory (flop 0.36, turn 3.0) | 3.4 |
| **Solve** | **about 10.8, plus about 1 working** |

- **12 bytes a cell needs one change:** the solver today also keeps a second, batch-weighted average (8 more bytes a cell). Production never uses it (signed regret with the plain average was chosen in step 1). Dropped from the full solve, it saves 4.9 GB.
- **The check** reads the saved average and works on one seat at a time: about 9–10 GB (estimate; measured in step B).
- **Spare room:** about 8 GB under the 20 GB free. Nothing in this plan spends it.

## 3. Speed (estimate from measured parts)

Each kept line's tree was run alone in the line solver with the locked board memory, and timed per seat walk. Those times were weighted by how often a full-game deal walks each seat into each line.

| Part | Time per full-game deal |
|---|---|
| Preflop (today's solver: 690,000 deals/s, 4 boards scored per deal) | 1.45 µs |
| Postflop walks into the kept lines (9.42 per deal, 0.22–3.14 µs each) | 17.6 µs |
| **Sum** | **19 µs, about 52,000 deals/s** |

Per seat walk:
- Most single-raised and 3-way pots cost 1.4–2.5 µs.
- The deep SB limp / BB check pot costs 3.1 µs.
- 3-bet and all-in-heavy pots cost 0.2–1.0 µs.

**Estimate for the real game: 35,000–50,000 deals/s.**
- Against the measured sum: the line timings include dealing and group lookups that the full game does once per deal, not once per walk. That makes the sum slightly pessimistic.
- For a slower real figure: the tables are 20 times larger than in M3 and M4, so more reads miss the processor's cache. That is why the range is set below the sum.
- Step B measures the real figure in minutes.

| Deals | Time at 35,000–50,000 deals/s |
|---|---|
| 300M (trial) | 1.7–2.4 h |
| 1B | 5.6–7.9 h |
| 2B | 11–16 h |

## 4. How many deals (measured visit rates)

A seat's tables in a line are updated only when that seat's training walk passes through the line. Rarest seat visit within the lines that hold a given share of kept reach:

| Lines (largest first) | Share of kept reach | Rarest seat visit | Deals for 100M visits | Deals for 300M visits |
|---|---|---|---|---|
| 1–6 | 52% | 8.8% | 1.1B | 3.4B |
| 1–17 | 75% | 1.2% | 8.3B | 25B |
| 1–38 | 90% | 0.43% | 24B | 71B |
| 1–83 | 99% | 0.06% | 166B | 498B |

- **Equal training for every line is out of reach**, and it is not the right target.
  - A line's leftover error costs a seat in proportion to how often the seat reaches the line.
  - Training error falls roughly with the square root of the visits.
  - So a rare line adds less to a seat's overall gain from deviating than its low training suggests.
  - Example: line 1 against a line with 0.1% reach and 0.06% visits. The rare line costs about a sixth as much per seat.
- **What 1 billion deals gives** (measured rates):
  - the six biggest lines get at least 88M visits per seat;
  - M4's 3-way line gets 34M for its BB (106M for its SB).
  - M3 and M4 reached about 0.2–1 bb/100 per seat within their grouped games at 300M deals.
- **The trial settles the budget.** It reports each seat's best response over the whole game, and the visits each line actually got. The full-solve proposal then gives a measured time for a measured target.
- **If rare lines turn out to cost too much** (decided after the trial, not now): warm-start every kept line on its own first, on Baseline v2's ranges, then hand its regrets to the joint solve.
  - In the line solver every deal trains every seat in the line. 20M deals for each of the 112 lines would take about 3 hours (estimate).

## 5. What gets built

1. **Tables sized by street.** Each decision gets as many columns as its street needs:

   | Street | Columns |
   |---|---|
   | Preflop | 16,432 hand classes |
   | Flop | 128 × 256 |
   | Turn | 16 × 256 |
   | River | 16 × 256 |

   Today every row has the widest street's width. That would be 28 GB here, even at 12 bytes a cell.
2. **One tree.**
   - Each kept line's postflop tree is attached where Baseline v2's tree reaches its flop.
   - Postflop players are mapped back to their seats.
   - Pots and amounts put in carry over from preflop.
3. **Pots outside the kept lines** (1.2% of deals) keep Baseline v2's frozen flop value, flagged as least trusted (decision 1).
4. **The deal.**
   - One five-card board per hand. Preflop all-ins keep exact equity over 4 boards, the first being the hand's board.
   - Each live seat's flop, turn and river group is worked out at the first postflop decision of the deal. It is kept for every seat's walk, as the river group is now.
5. **A seat that folded preflop skips the postflop walk.** Its result is already fixed.
   - The average strategy postflop is then built from the walks of seats still in the hand.
   - That is the same kind of sampled average as now; the averages stay plain visit-weighted.
6. **Visit counters** per line and seat, to confirm section 4's rates in the real game.
7. **The check:** seat-by-seat best response over preflop and postflop decisions.
   - It is rebuilt for street-sized tables, one seat at a time, from saved files.
   - A seat now has more decision levels on one path (preflop plus three streets). That makes the check slower; step B times it.
8. **Save and resume** as now (checkpoints every batch).

**Tests before anything long runs:**
- With no kept lines, the new game gives the same tables as today's preflop solver, seed for seed.
- Kuhn and Leduc give the same results with street-sized tables as before.
- Kuhn cards on a small joint game (a short preflop tree with the 3-way postflop tree attached): exact best response per seat, as in M4. This checks the attachment, the seat mapping and the pot accounting.
- The groups the joint deal gives each seat match the line solver's groups for the same cards (as in M3: 0 mismatches in 3,000 deals).

## 6. Steps and compute

| Step | Done when | Compute |
|---|---|---|
| A. Build and test | All tests pass | Minutes |
| B. Full-size short run, 20M deals | Speed, memory and check time measured in the real game | Minutes |
| C. **Trial, 300M deals** | Report below | 1.7–2.4 h estimate, plus about an hour of checks (asked first) |
| D. Full-solve proposal | Measured time for a measured target | None |

**The trial report:**
- Preflop frequencies against Baseline v2: do the limps go away?
- Flop reach by line, and reach in the pots outside the kept lines. If that reach grows past about 3% of deals, the frozen flop value is drawing play and gets revisited.
- Visits per line and seat.
- Each seat's best response including postflop decisions (held out, a lower bound; **statistical confidence**).
- Speed and memory.

**Stop for review after step C.** The full solve (step D) is proposed with a measured time and run only on the owner's approval.

## 7. Decisions for the owner

1. **Pots outside the kept lines.** These are 857 lines, 1.2% of deals, including 4-way and larger pots at 0.44%.
   - Recommended: keep Baseline v2's frozen flop value there, flagged as least trusted. It needs no new code, and those pots keep the value preflop play has seen so far.
   - The approved plan had two other treatments: the nearest kept line's strategy for the rare 2- and 3-way lines, and checked down for 4-way pots. The nearest line's strategy needs a tree for every rare line, and checking down gives every hand its full equity.
2. **Drop the second average from the full solve.**
   - Recommended: yes. It is unused in production and costs 4.9 GB.
   - It stays available for small games.
