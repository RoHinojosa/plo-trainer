# Postflop solver for 30bb six-max PLO4: architecture (approved by the owner 2026-12-11, with the changes marked)

Goal: a 30bb six-max PLO4 solver where **every pot that sees a flop is played out with real flop, turn and river betting**, instead of being scored by a nut-frequency formula. This is PLAN.md, revised plan, step 4. No code until approved.

Frozen as of 2026-12-11: the flop value at v0.1 (Baseline v2). It is the comparison point only: no more tuning, seeds or preflop-only baselines.

**What it will still not be:** a full PLO4 solution. Bet sizes and hand groupings stay abstracted, so results remain **approximated game theory**. They must never be called "GTO".

Numbers below are **measured** (on this machine, today) or **estimated** (to be confirmed by the milestone named next to them).

---

## 0. What the postflop solver has to cover (measured, Baseline v2)

300,000 deals played through Baseline v2:

| Deal ends | Share of deals |
|---|---|
| Everyone folds preflop | 20.6% |
| All-in preflop | 3.1% |
| **Flop with betting left** | **76.3%** |
| of which heads-up | 58.7% |
| of which 3-way | 17.1% |
| of which 4-way or more | 0.45% |

- The preflop tree has 969 different ways to reach a flop with betting left (487 heads-up, 466 three-way, 16 with 4 or more). Reach is very concentrated: **121 lines** cover 99% of heads-up and 3-way flop reach (75.1% of all deals). The other 848 lines are 1.2% of deals.
- **Stack-to-pot ratios (SPR) are wider than 1–3.5:**
  - Heads-up: single-raised pots at 3.5 (BTN/CO/HJ/UTG vs BB, pot 7.5); SB raise vs BB at 4.5 (pot 6); 3-bet pots under 1; and **SB limp / BB check at 14.5 (pot 2), 5.1% of all deals**.
  - 3-way: open plus two calls at 2.5 (pot 10.5); limped 3-way pots at 9.7.
  - The betting tree has to handle SPR from about 0.7 to 14.5. Deep limped pots are 6–10% of deals.

Largest single lines: SB raise / BB call, SPR 4.5, 8.2%; BTN open / BB call, SPR 3.5, 7.5%; CO/BB 6.8%; HJ/BB 6.0%; UTG/BB 5.3%; SB limp / BB check, SPR 14.5, 5.1%; BTN open / SB and BB call, SPR 2.5, 2.3%.

---

## 1. Abstraction and game-tree scope

### 1a. Betting tree (pot-limit, same all-in rule as preflop: a bet or raise of 60% of the stack or more becomes all-in)

| Pot type | Flop, turn, river | Raises per street |
|---|---|---|
| Heads-up | check, bet ½ pot, bet pot; raise pot | at most 2 |
| 3-way | check, bet pot; raise pot | at most 2 (owner, 2026-12-11; was 3) |
| 4-way or more (0.45% of deals) | v1: checked down to showdown, flagged as least trusted; real betting in a later milestone | none |

Size of one postflop tree, in actions per street (flop / turn / river); estimated with a counter sketch, confirmed exactly in M1:

| Pot | SPR | Heads-up menu above | Richer menu (bet ⅓, ¾, pot; cap 3) |
|---|---|---|---|
| Heads-up | 0.75 | 8 / 8 / 8 | 20 / 36 / 52 |
| Heads-up | 3.5 | 26 / 82 / 170 | 44 / 216 / 596 |
| Heads-up | 4.5 | 26 / 134 / 338 | 44 / 240 / 820 |
| Heads-up | 14.5 | 26 / 222 / 1,002 | 56 / 552 / 3,088 |
| 3-way (pot-only menu) | 2.5 | 75 / 195 / 315 | — |
| 3-way (pot-only menu) | 9.7 | 186 / 759 / 1,788 | — |

Over the 121 kept lines: **141,097 postflop actions** (flop 6,023, turn 26,391, river 108,683). Three-way lines are 83% of that. The richer heads-up menu triples the heads-up part. It is a later option once M2 measures what the ½-pot size buys.

**Lines not kept** (848 lines, 1.2% of deals) use the strategy of the nearest kept line with the same players, the same order of play after the flop and the nearest SPR. This is the usual "action translation"; it is flagged in the trainer.

### 1b. Cards: hand groups ("buckets") per street

Each player's information on a street is (the betting so far, which group their hand is in on this board). Groups are recomputed every street (imperfect recall, as in Pluribus and MonkerSolver). Lossless play is impossible at this size. A single flop has 211,876 four-card hands per player, and the river has 1,176 runouts per flop.

| Street | v1 grouping | Cost |
|---|---|---|
| Flop | Table over the 1,755 suit-distinct flops × every hand. k-means on each hand's distribution of river strength over sampled runouts. | About 1 GB in memory; one-time build estimated at 1–2 hours (M2) |
| Turn | Same method over the 16,432 suit-distinct turn boards, **or computed during play** | Must sit fully in memory: random boards would thrash a disk-backed table (owner, 2026-12-11). 4.4 GB at B ≤ 256 (1 byte per entry); B = 1,024 needs 2 bytes, about 8.9 GB, which does not fit beside the solve. Decided in M2: B ≤ 256 in memory, or computed during play. |
| River | Computed during play: the share of all 1,081 possible two-card holdings our hand beats on this board (exact), cut into B levels | About 10,000 five-card lookups per board, shared by all players |

**Group counts:** start at B = 256 per street (M2 measures it), and aim for 1,024. Each step up is tested in M2, by how much a lossless counter-strategy wins against the grouped strategy in a small exact game.

### 1c. Heads-up vs 3-way

- **Same engine, separate trees.** Each kept preflop line gets its own postflop tree and tables, so the preflop line is remembered exactly.
- **3-way gets the smaller menu.** Its trees are 3–10 times larger at the same menu, and it is 17% of deals against 59% heads-up.
- **4-way and more** is checked down in v1 (0.45% of deals). It moves to a pot-only tree once M5 runs.

---

## 2. Preflop ↔ postflop integration

| | **One game, preflop and postflop solved together (recommended)** | Separate flop solves feeding a value table |
|---|---|---|
| What the preflop solver sees at a flop | The real postflop tree, played by the same sampled solver | A table or trained estimate of what each hand is worth |
| Is there one equilibrium to check? | Yes: one game, and our seat-by-seat best-response check applies directly (extended to postflop decisions) | No. Values depend on the ranges, ranges depend on the values: an iteration with no convergence guarantee. |
| What the value of a pot depends on | All live players' actual hands and the board, exactly as at showdown | Usually each hand vs the opponent's range, which loses blockers and card correlation between players. Values for every combination of hands across 2–3 players are far too large to store. |
| Memory | Preflop 3.1 GB + postflop 1.7 GB (B = 1,024) to 6.9 GB (B = 4,096) + group tables. Fits. | Smaller during the preflop solve, but each line's subgame has to be redone whenever preflop ranges move |
| Accuracy per subgame | Limited by the hand groups | Can be finer per subgame (lossless flop) |

**Recommendation: one game.** It is the only option that gives a single, checkable answer, and it fits in memory. Separate subgame solves are kept for two jobs:
- the exact test harness (M1);
- a later accuracy check: re-solve one line with fine hand groups and the end-to-end ranges, and compare.

Mechanically, a flop with betting left is no longer an end point. The deal gets a full five-card board, and each player gets a group per street. The kernel walks into that line's postflop tree, and the hand ends at a fold or a river showdown scored with the actual board. The four-random-boards equity and the realization factor disappear from those pots; all-in preflop pots keep exact equity.

---

## 3. Solver engine: signed-regret sampled CFR, not Discounted CFR (for the full game)

**Measured today** (`tools/bench_dcfr.py`): exact NashConv, 3 seeds, one work unit, 200 batches. Lower is better.

| | Kuhn 2-player | Kuhn 3-player | Leduc |
|---|---|---|---|
| **Signed regret, plain average (production)** | **0.0008** | **0.0027** | **0.0108** |
| DCFR 1.5 / 0 / 2 | 0.0022 | 0.0041 | 0.0141 |
| DCFR 1.5 / 0.5 / 2 | 0.0013 | 0.0033 | 0.0121 |
| LCFR 1 / 1 / 1 | 0.0012 | 0.0032 | 0.0117 |

Leduc with DCFR 1.5 / 0 / 2 also gets worse as batches get smaller: 0.0124 with 50 batches, 0.0141 with 200, 0.0152 with 800. Signed regret stays at 0.010 at every batch count.

DCFR's published advantage is for full-width CFR, where every update is exact. Under sampling, discounting gives the most weight to the newest, noisiest updates. It also has to define an "iteration" (here, one batch), and that choice matters.

**Decision proposed:**
- **Full game:** signed-regret external-sampling CFR, the engine we already validated.
- **M1 exact reference solver** (full-width, range against range, small subgames): DCFR. That is where it is known to work, and the same harness lets us test it against our sampled engine on a real poker subgame.
- The running 30bb preflop comparison (3 seeds, 300M deals) is reported when it finishes. This decision changes only if DCFR wins clearly there.

---

## 4. Compute and memory budget

**Memory, full end-to-end solve:**

| Part | B = 1,024 | B = 4,096 |
|---|---|---|
| Preflop tables (regret float32 + plain average float64; no linear average) | 3.1 GB | 3.1 GB |
| Postflop tables (141,097 actions × B × 12 bytes) | 1.7 GB | 6.9 GB |
| Flop group table | 1.0 GB | 1.0 GB |
| Turn group table (fully in memory, or none if computed during play) | 0–4.4 GB (B ≤ 256 per turn) | not in memory: computed during play |
| **Solve total** | **about 7–10 GB** | **about 12–15 GB** |
| Best-response check (adds a float64 copy of the average plus policy tables) | +5 GB | +10 GB |

The B = 1,024 solve and its check fit in the 20 GB free. B = 4,096 is tight during the check; it would need the check to run on one seat's tables at a time.

**Speed (estimated; measured in M3).** Preflop alone runs at 690,000 deals/s (measured). A deal that reaches a flop now walks 3 streets. The player being trained tries every action at each of their own nodes: about 4–5 own decisions with 2–3 actions each, so 30–100 times more leaf evaluations than preflop. **Estimate: 15,000–40,000 deals/s.**

**Wall clock (estimated).** The number of deals needed scales with how often each table cell must be visited. That is comparable to preflop, where 1.8 billion deals gave a 1.8 bb/100 lower bound. **First full solve: 1–2 billion deals, about 14–36 hours.** Validation at the current budget: a few more hours. Every solve over one hour is put to the owner first. M3 replaces these estimates with measurements before anything long runs.

**GPU (RTX 5080, 16 GB):** not needed for this plan. The sampled engine is branchy, CPU work. The one clear GPU use is the M1 exact reference solver (range-against-range matrix work), only if the CPU version is too slow. Ollama also holds 14.7 GB of it when loaded.

---

## 5. Phased build: each milestone ends in a test and a stop for review

| # | Milestone | Done when | Estimated effort / compute |
|---|---|---|---|
| **M1** (done 2026-12-11, `reports/m1_subgame.md`) | **Exact heads-up flop subgame.** BTN open / BB call, pot 7.5, SPR 3.5, three fixed flop textures. Ranges taken from Baseline v2 and sampled down to 2,000 hands each; a fixed sample of 6 turns × 6 rivers; heads-up menu; no hand groups. Exact full-width DCFR solver plus exact best response (NashConv). The same subgame is also solved by our sampled engine. | Exact solver reaches NashConv under 0.1% of the pot. The sampled engine converges to the same values. Our sampled best-response estimate brackets the exact one. Tree counts exact. | Code 2–3 sessions; compute minutes |
| M2 | **Hand groups.** Flop and turn tables, river strength on the fly. Measured on M1 games with the full runout set: what a lossless counter-strategy wins against grouped strategies at B = 64 / 256 / 1,024. | We know the cost of each B in pot share, and pick B | Table builds: estimated 1–2 h (flop) + a few h (turn), asked first. **Done 2026-12-12** (`reports/m2_groups.md`): measured on the M1 games (7-card runout deck; groups built over every runout). Recommendation: B = 256, river as strength × blockers. |
| M3 | **One full heads-up line at scale.** BTN vs BB single-raised pot, all flops sampled, groups on, preflop ranges frozen from Baseline v2. Measure deals/s and memory; best response per seat. | Measured speed and memory replace section 4's estimates; best-response lower bound reported per seat | 1–3 h compute, asked first if over 1 h **Done 2026-12-12** (`reports/m3_line.md`): 205,000 deals/s, 7.3 GB; settles within its grouped game, but the exact counter-strategy in the M1 games wins 45–63% of the pot because the strategy does not know the board. Board memory proposed (M3b). **M3b done 2026-12-12** (`reports/m3b.md`): engine matches exact under the same grouping; recommended 64–128 flop textures, 16 turn textures, river memory of the hand's own turn strength: 7.8–9.0 GB in the full game. 20-card yardstick: 128 flop textures beat 64 (31.6 against 34.5% of the pot), chosen for M5 at 9.0 GB. |
| M4 | **3-way line.** BTN open, SB and BB call, pot 10.5, SPR 2.5, pot-only menu. Three-player validation, starting with exact three-player Kuhn-style checks of the postflop tree. | Same checks as M3, for three players | Similar to M3. **Done 2026-12-12** (`reports/m4_three_way.md`): 13-card Kuhn on the 3-way tree solves to 0.41% of the pot (exact); line at 206,000 deals/s, 7.3 GB; per-seat check 0.8–1.0 bb/100 at 300M deals. |
| M5 | **End-to-end.** Preflop plus the 121 kept lines, nearest-line mapping for the rest, 4+-way checked down. First a 300M-deal trial. | Trial runs within memory; frequencies and best response reported; full solve proposed with a measured time | Trial about 3–6 h (asked first); full solve 14–36 h (asked first). **Plan proposed 2026-12-13** (`reports/m5_plan.md`), measured from Baseline v2: 112 kept lines hold 75.2% of deals with 55,656 postflop actions (not 141,097: counted before the 3-way cap of 2 raises); solve about 10.8 GB; speed estimated at 35,000–50,000 deals/s, so the 300M-deal trial takes 1.7–2.4 h. Approved 2026-12-13. Steps A and B done (11.0 GB, check fits). **Trial done** (`reports/m5_trial.md`): 300M deals in 41 min at 114,000–130,000 deals/s; best response summed 5.60 bb/100 (lower bound); preflop drifts from Baseline v2 (BB defends less, more limps, 6.0% of deals in pots outside the kept lines). Proposed: continue to 1B deals and compare before the full solve. |
| M6 | **Full validation and baseline.** Seat-by-seat best response including postflop decisions, the report, and a comparison with Baseline v2 (do the limps go away?). | "Six-max PLO4 30bb Postflop Baseline v1" report, every figure labelled | Hours of validation compute **Done 2026-12-13** (`reports/postflop_baseline_v1.md`): `data/m5-trial` continued to 2.0B deals (4.9 h of solving in all); six-seat held-out best response 0.50 ± 0.10 bb/100 summed (lower bound; 5.60 at 300M; BB 59% priced); average moved 5.5 points over the last billion deals, so not settled. Limps do not go away: BTN 20.7%, UTG 8.3%; BB calls 27–33% of opens. **Continued to 4B deals (owner approved; 2026-12-14), now the final baseline:** six-seat sum 0.07 ± 0.09 bb/100 (only UTG still above zero, 0.10 ± 0.03); average moved 4.7 points from 2B to 4B against 5.5 from 1B to 2B; SB limp/raise split and BB calls still trending by 1–2 points. |
| M7 | **Trainer export.** Preflop drills re-priced from Postflop Baseline v1; flop, turn and river drills from a pool dealt in real play, valued per hand group and board class. | Trainer shows postflop drills, every figure labelled | Value pass about 2 h at 100M deals per seat (asked first). **Plan proposed 2026-12-14** (`reports/trainer_export_plan.md`); approved with the four picks. E1–E4 done on `build/trainer-postflop`; value pass measured at about 1 h for 100M deals per seat (73% of drills priced). E5 done at 300M deals per seat (`reports/m7_trainer_export.md`): 307,081 drills, 89.4% priced in bb. Whole hands, flop to showdown (owner's request, 2026-12-14), done 2026-12-15 (section 9): 119,995 hands, 280,708 decisions as played, 91.3% priced in bb; the trainer's default. Merged into `main` 2026-12-22 (pull request #1); the project then paused for the owner to play. |

**Risks we'll know about early:**
- **Speed:** M3 could show the estimate is optimistic by 2–3 times. Then the first full solve uses B = 256 and the smaller menus.
- **3-way share of memory:** three-way trees dominate. If needed, deep limped 3-way pots (SPR 9.7) get a pot-only, one-raise menu.
- **Group quality:** M2 may show 256 groups lose too much. The flop table can grow to 4,096 cheaply; the turn table is the expensive one.

## Owner's answers (2026-12-11)

1. One game, preflop and postflop together: approved.
2. Betting menu: heads-up as proposed; 4-way and more checked down in v1; **3-way capped at 2 raises per street**.
3. Engine: signed-regret sampling for the full game; DCFR only in the M1 exact reference solver.
4. Start M1 and stop for review when done.

Note for M2 (owner): the turn table cannot be read from disk under random boards, and B = 1,024 needs 2 bytes per entry. Plan for it fully in memory (B ≤ 256 in one byte) or computed during play.

## Questions as asked

1. **One game, preflop and postflop together** (recommended), not separate flop solves feeding a table?
2. **Betting menu:** heads-up ½ pot and pot with up to 2 raises; 3-way pot only with up to 3; 4-way and more checked down in v1?
3. **Engine:** keep signed-regret sampling for the full game, and use DCFR only in the M1 exact reference solver?
4. **Start with M1** (exact heads-up flop subgame), then stop for review?
