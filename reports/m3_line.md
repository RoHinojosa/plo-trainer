# M3: one heads-up line at scale (2026-12-12)

Third milestone of `POSTFLOP_PLAN.md`. Branch `build/dcfr`. Raw numbers: `reports/m3_line.json`. Rerun: `bash tools/m3_run.sh` (solve, exact scoring, per-seat check), `.venv/bin/python tools/m3_tied.py` (the checks in section 4).

The line: BTN opens, SB folds, BB calls. Pot 7.5bb, 26.5bb behind (SPR 3.5), heads-up menu (½ pot and pot, at most 2 raises per street), every flop. Ranges frozen from Baseline v2. 256 hand groups per street as approved: flop and turn groups come from the tables, and the river is 64 strength levels × 4 blocker levels, worked out during play the first time a deal needs it.

## In short

- **Speed and memory are fine.** The line runs at **205,000 deals a second** (estimated before: 15,000–40,000), so 300M deals take 25 minutes. Peak memory is **7.3 GB**, including 3.6 GB of tables and the preflop solution loaded for the ranges.
- **Computing the river group only when needed saves nothing on this line.** The river group is needed on 99.9–100% of deals, because almost every deal reaches a river decision for at least one player when the walking player tries every action. It is computed once per deal and kept for both players. The speed above already includes it.
- **The solve settles within its own grouped game.** Our sampled best-response check finds **0.20 ± 0.06 bb/100 (BB) and 0.20 ± 0.05 bb/100 (BTN)** held out at 300M deals. Label: **statistical confidence, a lower bound**. M1 showed this check finds only a fraction of the real gain.
- **But the strategy plays badly in the real game, and more deals make it slightly worse.** On the three M1 flops, the exact counter-strategy that sees every hand wins **45 / 52 / 63% of the pot** at 300M deals, against 41 / 50 / 60% at 20M deals. Label: **solved game theory, for this small game only**. For comparison, M2 measured 3.3–5.6% for the same 256 groups.
- **The cause is what the strategy remembers, not the number of groups.**
  - The engine's strategy depends only on the betting so far and the hand's group on the current street.
  - It does not know the board, and it does not know the hand's group on earlier streets.
  - So a group on K♠7♦2♣ plays the same strategy as the same group on 9♠6♠3♠, and the same turn strategy whatever the turn card was.
  - M2 gave every board and every turn and river card its own strategy for each group, so it measured only part of the cost.
- **No sign of an engine bug.**
  - The engine finds the same group for every hand as the scoring does (3,000 random deals, no mismatch).
  - The tables reproduce M2's quality when each card keeps its own strategy.
  - The exact solver, tied the way the engine is tied but on one flop, already loses 14–19% of the pot.
  - I have not yet run the engine itself inside the M1 games with these groups, which would rule a bug out completely.
- **Decision for the owner: section 5.** My recommendation is to give the strategy board memory, measure what each kind of board memory recovers, then rerun this line.

## 1. Group numbers shared by every board (a fix made during M3)

The first run used the tables as M2 built them: each board numbered its own 256 groups in no particular order. The engine shares a group's strategy across boards, so group 17 on one flop had nothing in common with group 17 on another. That run lost 47 / 53 / 60% of the pot at 20M deals and 49 / 55 / 60% at 100M (kept in `reports/m3_line.json` under `before_shared_numbers`).

The fix is a second pass over the tables (`python -m plo.tables <street> --shared`; 30 minutes for the flop, 60 for the turn):

- every board's groups are described by their average features;
- one global k-means puts them into 256 shared groups, weighted by how often each board and group comes up;
- each board's numbers are renamed to the shared ones.

A board now uses 21–152 of the 256 shared groups on the flop (median 121) and 28–144 on the turn (median 113). The per-board tables are kept beside them (`data/groups/*-local.npy`).

The fix helped only a little (47 → 41% of the pot on the dry flop at 20M deals). That pointed to the deeper cause in section 3.

## 2. Results

### Speed, memory, river group (measured)

| Deals | Deals per second | River group needed on | Peak memory |
|---|---|---|---|
| 0 → 20M | 193,290 | 99.9% | 7.3 GB |
| 20M → 100M | 192,000–207,800 | 99.9–100% | 7.3 GB |
| 100M → 300M | 198,900–207,900 | 99.9–100% | 7.3 GB |

### Exact score in the M1 games (share of the 7.5bb pot; solved game theory, for this small game only)

The line's average strategy is played in each M1 game: each hand plays its group's strategy on that board. The exact best response there sees every hand.

| Deals | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ |
|---|---|---|---|
| 20M | 40.81 | 49.75 | 60.49 |
| 100M | 43.15 | 49.94 | 63.04 |
| 300M | 45.29 | 51.97 | 63.19 |
| BB value at 300M (bb) | −1.047 | 0.298 | −1.050 |

The score gets worse as the solve continues. This is the known behaviour of a strategy that forgets information: the more closely it fits its own simplified game, the more a player who sees the real game can exploit it.

### Sampled best-response check, 300M deals (statistical confidence, lower bound)

| Seat | Held out (bb/100) | In sample (bb/100) | Decisions priced | Time |
|---|---|---|---|---|
| BB | 0.20 ± 0.06 | 0.23 | 100% | 22 min |
| BTN | 0.20 ± 0.05 | 0.28 | 100% | 15 min |

This check looks for gains only by changing a group's strategy, never a single hand's. It says the solve has settled within its grouped game, not that the grouped game is close to the real one.

## 3. Where the loss comes from (solved game theory, for this small game only)

Same M1 games, the shared tables, and the exact solver (150 iterations). Only what the grouped strategy may depend on changes:

| What each group's strategy depends on | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ |
|---|---|---|---|
| The board and every turn and river card (as M2) | 4.77 | 6.55 | 7.17 |
| This flop only: one strategy per group across all 7 turn cards and all 42 rivers (as the engine, but on one flop) | 19.30 | 16.80 | 14.15 |
| Nothing about the board: one strategy per group across all 1,755 flops (the M3 line, 300M deals) | 45.29 | 51.97 | 63.19 |

- **Forgetting the turn and river card** costs 7–15 points of the pot.
- **Forgetting which flop it is** costs another 30–50 points (measured through the engine).

One caution on the last row. The line was solved for the full deck, but the M1 games have only 7 possible turn cards. A counter-strategy that knows the runout can come from only 7 cards gains something from that alone. The size of that effect is not measured. The second row has no such mismatch: it is solved inside the M1 game.

With the board known (first row), the shared numbering itself costs little: 4.8 / 6.6 / 7.2% against M2's 3.5 / 5.9 / 7.7% with each board's own groups.

## 4. Checks against an engine bug

- **Groups agree:** the engine's own group lookup during a deal against the tables' lookup used for scoring: 3,000 random deals, flop and turn, no mismatch (`tools/m3_tied.py`).
- **Tables are sound:** with each card keeping its own strategy, the shared tables give M2-level loss (section 3, first row).
- **Tests:** 87 of 87 pass (`tests/`), including two on the line: hands follow the ranges, groups come from the tables, and the river group is computed once per deal.
- **Not done:** running the engine itself inside the M1 games with these groups. It should approach the exact tied figure (14–19%). This would rule out an engine bug completely, and it would measure the 7-card mismatch above. It needs a small change so a line can be dealt from a fixed flop and a fixed runout deck.

## 5. What next (for the owner)

The approved design (256 groups per street, no board memory) is not good enough. The number of groups was never the limit; what the strategy remembers is. Ways to add memory, with their sizes on this line (26 / 106 / 250 actions on flop / turn / river; 16 bytes per cell for regret plus average):

| Option | Strategy cells | Memory | Note |
|---|---|---|---|
| Flop strategy per exact flop (1,755 × 256 groups) | 11.7M | 0.2 GB | Each flop can then use its own 256 groups (the per-board tables), so the flop is as good as M2 measured |
| Turn and river per board texture class (say 64 classes × 256 groups) | 1.7M turn, 4.1M river | 0.1 GB | Texture: pairs, flush and straight possibilities, high card; the classes still need designing |
| Turn per exact turn board (16,432 × 256) | 446M | 7.1 GB | Too many cells to visit often enough in the full game |
| Remember the earlier street's group (flop group × turn group) | 65,536 columns per turn and river node | 0.4 GB on this line | Large in the full game and does not tell the strategy about the board itself |

**Recommendation:** an M3b with three parts.

1. **In the exact harness** (minutes per run): measure how much of the 14–19% each kind of turn and river memory recovers (texture classes of different sizes), so the classes are chosen by measurement.
2. **In the engine:** flop strategy per exact flop with the per-board tables, plus turn and river per chosen texture class. Rerun this line (25 minutes at 300M deals) and score it in the M1 games.
3. **Engine-in-M1 check:** run the engine inside the M1 games to rule out a bug and to size the 7-card mismatch.

Every run is under an hour. Full-game cost (more cells to visit, so more deals) is measured on the way, before anything long runs.
