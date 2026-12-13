# M3b: board memory for grouped strategies (2026-12-12)

Follow-up to M3 (`reports/m3_line.md`), approved by the owner on 2026-12-12. The owner asked for:

- the engine-in-M1 bug check first;
- then the exact-harness texture measurements;
- and, beside flop memory per exact flop, a scalable option that fits the full game (M5): flop textures (64–128) or a weighted flop subset (74–184 flops), compared by accuracy against full-game memory.

Branch `build/dcfr`. Raw numbers: `reports/m3b.json`. Tools: `tools/m3b.py` (steps: engine-m1, classes, exact, line), `tools/m3b_exact.sh`, `tools/m3b_lines.sh`.

## Update: the 20-card yardstick (2026-12-12)

The owner approved section 6 with a tight scope: score the saved 64-texture, 128-texture and single-flop lines on a 20-card yardstick, with no new solves and no exact solve on the larger game, then delete the saved line solves.

**128 flop textures it is.** On the 20-card yardstick the exact counter-strategy wins:

| Saved line | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ | Mean |
|---|---|---|---|---|
| 64 flop textures | 30.86 | 31.12 | 41.41 | 34.5 |
| 128 flop textures | 28.57 | 31.59 | 34.49 | 31.6 |
| That flop only (same turn and river memory) | 17.93 | 16.91 | 19.41 | 18.1 |

Share of the 7.5bb pot. Label: **solved game theory, for these small games only**.

- **128 textures beat 64** by 2.3 points on the dry flop and 6.9 on the monotone flop, and tie on the two-tone flop (−0.5). The 7-card games pointed the same way. The extra flop memory costs 1.2 GB in the full game (9.0 GB of strategy in all, against 7.8 GB).
- **Sharing strategies across flops still costs 11–15 points** at 128 textures: the 128-texture line against the line solved for that flop alone.
- **The 7-card games overstated the loss by 5–11 points.** Single-flop lines dropped from 24–28% to 17–19%, and the texture lines by 9–11 points on the dry and two-tone flops. The monotone 64-texture line rose from 36.4% to 41.4%. The 20-card game still allows only 20 of the 49 turn cards, so these figures still overstate the real loss somewhat, by an amount not measured.
- **No exact solve on the 20-card game:** scoring a line takes about 35 seconds and peaks at 14 GB, but a 150-iteration exact solve would need roughly an hour per flop and more memory. As agreed, the scores alone settle the choice.

**How the yardstick works:**

- Same three flops, ranges and seeds as M1. The runout deck has 20 cards: 20 turns × 19 rivers = 380 boards.
- Unlike M1, hands may hold runout cards. Keeping them out would have removed 20 of the 49 cards from both ranges. The exact scorer instead weights each turn and river by its chance given both hands (`plo/exact.py`, `removal`).
- Checked against a brute-force walk over every hand pair and board. With no hand holding a runout card it gives the same scores as the 7-card scorer (`tests/test_postflop.py`).
- Tool: `tools/m3b.py yardstick`. Raw numbers: `reports/m3b.json`, step `yardstick`.

**Deleted after scoring, as approved:** the nine saved line solves `data/m3b-*` (4.2 GB, of which 3.2 GB was the exact-flop line). Their results stay in `reports/m3b.json`.

## In short

- **The engine has no bug.** Inside the M1 games, with the same grouping, the sampled engine reaches what the exact solver reaches:
  - tied as M3 plays: 18.5 / 16.0 / 14.1% of the pot, against exact 19.3 / 16.8 / 14.2%;
  - every card its own strategy: 4.9 / 6.7 / 7.4%, against exact 4.8 / 6.6 / 7.2%.
- **Most of the loss within a flop is on the river, and the best cheap fix is for the river to remember how strong the hand was on the turn.**
  - In the exact harness, giving every river card its own strategy cuts the loss from 14–19% to 8–9% of the pot. Giving every turn card its own strategy cuts it by only 2–3 points.
  - Of the affordable river memories, the hand's own turn strength in 16 levels does best: 10.9 / 9.3 / 9.6% with 16 turn textures. The other measured options do worse: the turn's texture carried to the river gives 13.2 / 9.8 / 10.6%, and hand-made river textures 15.9–16.6 / 14.2 / 10.6%.
- **Flop memory, scalable options against exact flops (line, 300M deals, scored in the M1 games):**
  - 128 flop textures does best overall: 38.1 / 42.6 / 33.3% of the pot.
  - 64 textures is close: 39.8 / 41.2 / 36.4%.
  - Exact flops do no better (38.6 / 45.2 / 39.4%) at 14 times the memory of 128 textures on this line, and would need 32.5 GB in the full game.
  - Weighted flop subsets do worse than textures of the same size: 74 flops 44.2 / 46.7 / 38.8%, 184 flops 39.0 / 44.0 / 41.0%.
  - Single runs with one seed each: differences of 1–3 points are not reliable.
- **The yardstick now limits what we can see.** The M1 games allow only 7 turn cards, and a strategy solved for the full deck cannot be fitted to that.
  - The same line on one flop, with the same memory, scores 27.8 / 27.3 / 23.7% in the M1 games.
  - The exact solver playing inside the M1 games with that memory reaches 10.9 / 9.3 / 9.6%.
  - So about 14–18 points of every line score above come from the 7-card game itself, not from the strategy.
- **Recommendation for M5 (before the yardstick; now 128 flop textures):** 64 flop textures (or 128), 16 turn textures, and on the river the hand's own turn strength in 16 levels. Full-game strategy memory: **7.8 GB with 64 flop textures (9.0 GB with 128)** at 12 bytes a cell, against 0.4 GB with no board memory. Next, a larger yardstick (section 6) before tuning further.

Labels: exact-harness and M1-game scores are **solved game theory, for these small games only**. Line scores are the exact best response in the M1 games against the line's sampled strategy.

## 1. Engine-in-M1 check

The M1 games (BTN vs BB, SPR 3.5, about 1,950 hands a side, a 7-card runout deck), played by the sampled engine with the shared group tables. The engine reads each hand's strategy column from a map (`kernel.card_data(maps=...)`). Scored by the exact best response; the exact column is the exact solver with the same grouping, 150 iterations (`reports/m3_line.json`, `exact_tied`).

| Grouping | Flop | Engine, 10M deals | 30M | 100M | Exact solver |
|---|---|---|---|---|---|
| Tied over turn and river cards (as M3) | K♠7♦2♣ | 18.17 | 18.46 | 18.52 | 19.30 |
| | J♥T♥8♣ | 16.11 | 15.73 | 16.01 | 16.80 |
| | 9♠6♠3♠ | 13.98 | 13.81 | 14.10 | 14.15 |
| Every card its own strategy (as M2) | K♠7♦2♣ | 7.10 | 5.56 | 4.89 | 4.77 |
| | J♥T♥8♣ | 9.30 | 7.47 | 6.70 | 6.55 |
| | 9♠6♠3♠ | 10.05 | 8.08 | 7.35 | 7.17 |

## 2. Turn and river memory in the exact harness

Same games, exact solver, 150 iterations; the strategy column is (board or hand class) × 256 + group. Classes:

- **Turn textures:** k-means over each stored four-card board's share of hands in each of the 256 shared turn groups (`plo/texture.py`). On these flops, 16 textures split the 7 turn cards into 2–4 classes and 64 into 4–5.
- **River textures:** hand-made from the five cards. Fine: flush 4 levels × pairing 4 × straight 3 = 48 classes. Coarse: 3 × 2 × 2 = 12.
- **The hand's own turn strength:** the 256 shared turn groups ranked by expected river strength and cut into 16 equal shares of hands. During play it is read off the hand's turn group, so it costs nothing.

| Turn / river memory | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ | Full-game cost (turn + river) |
|---|---|---|---|---|
| none / none (as M3) | 19.30 | 16.80 | 14.15 | 0.4 GB |
| every turn card / none | 16.75 | 15.04 | 11.89 | not possible |
| none / every river card | 7.56 | 8.07 | 8.72 | not possible |
| 16 textures / none | 18.34 | 16.14 | 12.91 | 1.6 GB |
| 64 textures / none | 17.46 | 15.29 | 12.19 | 5.5 GB |
| 16 textures / 12 river textures | 16.63 | 14.17 | 10.55 | 5.3 GB |
| 16 textures / 48 river textures | 15.86 | 14.17 | 10.59 | 17.3 GB |
| 16 textures / turn's texture carried to the river | 13.16 | 9.75 | 10.64 | 6.6 GB |
| none / hand's own turn strength (16) | 12.00 | 10.08 | 10.75 | 5.4 GB |
| **16 textures / hand's own turn strength (16)** | **10.86** | **9.25** | **9.63** | **6.6 GB** |
| every card (as M2) | 4.77 | 6.55 | 7.17 | not possible |

Full-game costs use the plan's action counts (turn 26,391, river 108,683), 256 groups and 12 bytes a cell: 81 MB per turn class and 334 MB per river class.

## 3. Flop memory in the line

The M3 line (all flops, 300M deals, signed regret) with 16 turn textures and the hand's own turn strength on the river; only the flop memory changes. Flop textures are k-means over each stored flop's share of hands in each shared flop group, weighted by how many real flops each stored flop stands for. A flop subset deals only the flop nearest each texture's centre, weighted by how many real flops that texture holds. Real flops use their texture's strategy.

| Flop memory | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ | Columns on this line | Flop memory in the full game (6,023 flop actions) |
|---|---|---|---|---|---|
| none | 41.33 | 43.26 | 56.75 | 4,096 | 18.5 MB |
| 64 textures | 39.84 | 41.23 | 36.42 | 16,384 | 1.2 GB |
| 128 textures | 38.13 | 42.64 | 33.34 | 32,768 | 2.4 GB |
| 74 representative flops | 44.20 | 46.67 | 38.76 | 18,944 | 1.4 GB |
| 184 representative flops | 38.99 | 43.95 | 41.00 | 47,104 | 3.4 GB |
| every stored flop (1,755) | 38.55 | 45.24 | 39.44 | 449,280 | 32.5 GB |
| M3, no memory on any street | 45.29 | 51.97 | 63.19 | 256 | — |

For reference, the textures group sensible flops together:

- K♠7♦2♣ with K72, Q72 and K82 rainbows (17 stored flops at 64 textures);
- J♥T♥8♣ with connected two-tone flops;
- 9♠6♠3♠ with low monotone flops.

Speed with board memory: 171,000–212,000 deals a second (no memory: 205,000). Peak memory 7.3 GB, or 8.5 GB with every stored flop.

Why exact flops are no better at this budget: each stored flop gets about 1/1,755 of the deals. Its turn and river strategies are also still shared with every other flop through the turn and river classes.

## 4. What the 7-card runout deck adds to every line score

The same line, dealt only one M1 flop with every turn and river card (100M deals), scored the same way:

| | K♠7♦2♣ | J♥T♥8♣ | 9♠6♠3♠ |
|---|---|---|---|
| Line on that flop only, full deck, scored in the M1 game | 27.82 | 27.34 | 23.72 |
| Exact solver inside the M1 game, same memory | 10.86 | 9.25 | 9.63 |

Both play one flop with the same memory. The only difference is that the line is solved for 49 turn cards and scored in a game with 7, where the best response knows exactly which 7 can come. That costs it about **14–18 points of the pot**, and it sits inside every line score in section 3. The line scores are therefore much worse than the line's real loss, and they compare options only roughly.

## 5. Recommendation for M5

| Street | Memory | Full-game cost (12 bytes a cell) |
|---|---|---|
| Flop | 64 textures (128 if memory allows; slightly better on 2 of 3 flops) | 1.2 GB (2.4 GB) |
| Turn | 16 textures | 1.3 GB |
| River | the hand's own turn strength, 16 levels | 5.3 GB |
| **Total** | | **7.8 GB (9.0 GB)**, plus 3.6 GB of group tables |

Fewer cells per line means more visits per cell, so the rare lines are less starved than with exact flops.

## 6. Open: a larger yardstick

The M1 games' 7-card runout deck now hides differences of the size we are measuring. Proposed next:

- the same three flops with a 20-card runout deck (20 turns × 19 rivers = 380 boards, 9 times the M1 games, an estimated 6–8 GB of memory);
- scored by exact best response only (no exact solve needed for the line);
- the exact grouped solve on it as the target.

This tells how much of the line's 33–45% is real, and whether 64 or 128 flop textures is worth the extra memory.
