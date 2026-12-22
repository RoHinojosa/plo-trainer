# M4: the 3-way line (2026-12-12)

Fourth milestone of `POSTFLOP_PLAN.md`, approved by the owner on 2026-12-12. The line: BTN opens to 3.5, SB calls, BB calls. Pot 10.5, 26.5 behind (SPR 2.5), pot-only menu, at most 2 raises per street. Ranges are frozen from Baseline v2; after the flop the SB acts first, then the BB, then the BTN.

Board memory as locked for M5: 128 flop textures, 16 turn textures, and on the river the hand's own turn strength in 16 levels; 256 hand groups per street.

Branch `build/dcfr`. Raw numbers: `reports/m4.json`. Rerun: `tools/m4.py` (steps kuhn, solve, check).

## In short

- **The engine handles three players on the real postflop tree.**
  - Kuhn cards (one card each from 13, highest wins) dealt on the actual 3-way tree.
  - Scored by an exact best response per seat over all 1,716 deals.
  - What the three best responses win together falls from 1.42% of the pot at 1M deals to 0.54% at 10M and 0.41% at 100M. Label: **solved game theory, small game**.
  - Seat values come out as they should for position: SB −0.21, BB −0.06, BTN +0.26 bb.
- **Our sampled check stays a lower bound with three players.** It finds 0.65, 0.23 and 0.35 bb/100 against exact gains of 1.56, 1.68 and 1.03 bb/100 (SB, BB, BTN). It never overstates, and it finds 14–42% of the exact gain, about as in M1.
- **The 3-way line runs as fast as the heads-up line.** 206,000 deals a second; 300M deals in 25 minutes; peak memory 7.3 GB, of which the strategy is 0.38 GB. The river group is needed on 92% of deals.
- **Self-check at 300M deals** (held out, a lower bound; label: **statistical confidence**): SB 1.01 ± 0.07, BB 1.04 ± 0.06, BTN 0.81 ± 0.06 bb/100. The heads-up line in M3 reached 0.20 per seat with no board memory, so 256 strategy columns against 32,768 here.
- **Not measured: an exact score for the 3-way line.**
  - An exact three-player scorer on real ranges grows with the cube of the hand count. That is not practical at the ~2,000 hands per range that the heads-up yardstick uses.
  - The three-player tree mechanics are covered by the Kuhn check above.
  - The cost of hand groups and board memory is covered by the heads-up measurements (M2, M3b), on the assumption that it carries over.
- **For M5 planning (estimate):** this line comes up on about 2.1% of all deals, and BTN open / SB fold / BB call on about 7.0% (from Baseline v2, ignoring card removal).
  - For this line to get the 300M deals it had here, the full game needs about 14 billion deals. Lines rarer than 2% get fewer.
  - At 200,000 deals a second that would be about 20 hours, longer than the plan's 1–2 billion deals.
  - The full game's speed and the deals each line really needs are what M5 should settle first.

## 1. Exact three-player check: Kuhn cards on the 3-way tree

The 3-way postflop tree exactly as in the line: 33 / 93 / 153 decision nodes and 75 / 195 / 315 actions on flop / turn / river, 307 endings.

- Each player gets one card from a small deck and keeps it on every street; the highest card wins at showdown.
- The engine solves it with signed regret and the plain average, as in production.
- The exact best response of each seat is computed by enumerating every deal (`plo/smallgames.py`).

13-card deck (1,716 deals):

| Deals | SB | BB | BTN | Sum, share of the 10.5bb pot | Values SB / BB / BTN (bb) |
|---|---|---|---|---|---|
| 1M | 0.0498 | 0.0460 | 0.0535 | 1.42% | −0.198 / −0.053 / 0.251 |
| 10M | 0.0160 | 0.0241 | 0.0166 | 0.54% | −0.207 / −0.053 / 0.261 |
| 100M | 0.0156 | 0.0168 | 0.0103 | 0.41% | −0.208 / −0.055 / 0.264 |

The SB, BB and BTN columns are what each seat's exact best response wins (bb per hand).

Our sampled best-response check on the 100M result, per seat, against the exact gain:

| Seat | Held out (bb/100) | Exact gain (bb/100) |
|---|---|---|
| SB | 0.65 ± 0.19 | 1.56 |
| BB | 0.23 ± 0.33 | 1.68 |
| BTN | 0.35 ± 0.18 | 1.03 |

Three-player CFR has no guarantee of reaching an equilibrium, and the gains level off at about 0.4% of the pot. They are small and steady, and every seat's best response gains something, as it must.

The standard 4-card version solves to 0.00% of the pot by 100M deals; it is too simple to test much beyond the tree's bookkeeping. Both versions are in `reports/m4.json`.

## 2. The 3-way line at scale

Ranges from Baseline v2 (share of all hands): SB call 21%, BB call 66%, BTN open 33%. Hands are dealt in proportion to the three ranges, rejecting deals the ranges make unlikely; about 4.6% of draws are kept.

| Deals | Deals per second | River group needed on | Peak memory |
|---|---|---|---|
| 0 → 100M | 201,100–209,200 | 88.9–91.4% | 7.3 GB |
| 100M → 300M | 197,800–208,800 | 91.5–92.0% | 7.3 GB |

The strategy uses 32,768 columns: 128 flop textures × 256 groups (16 × 256 on the turn and the river). That is 0.38 GB, regret plus averages.

### Sampled best-response check, 300M deals (statistical confidence, lower bound)

| Seat | Held out (bb/100) | In sample (bb/100) | Decisions priced | Time |
|---|---|---|---|---|
| SB | 1.01 ± 0.07 | 1.20 | 99% | 15 min |
| BB | 1.04 ± 0.06 | 1.27 | 99% | 14 min |
| BTN | 0.81 ± 0.06 | 1.11 | 99% | 12 min |

The check changes a group's strategy only, never a single hand's. It shows how far the solve is from settling within its grouped game, not how far the grouped game is from the real one.

## 3. Engine changes

- The line deal takes any number of players: each hand is drawn in proportion to its player's range, then the board.
- The 3-way line uses the pot-only menu by default (`solver.line`, three entries in `invested`).
- Kuhn cards keep their column on later streets, so Kuhn-style games can run on postflop trees. The deck size can be larger than players + 1.
- `subgame.three_way_ranges()`: SB, BB and BTN ranges for BTN open, SB call, BB call.
- Tests: 3-player line deals follow each range and use the right groups; Kuhn on the 3-way tree solves.

## 4. Memory note for M5 and M6 (owner, 2026-12-12)

The full M5 solve: 9.0 GB postflop strategy (128 flop textures), 3.1 GB preflop, 3.6 GB group tables, about 15.7 GB in all. That is fine for solving. M6 validation must stay within the 20 GB free, for example by loading and checking one seat at a time.
