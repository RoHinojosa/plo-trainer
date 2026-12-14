# Six-max PLO4 30bb Postflop Baseline v1 (M6, 2026-12-13)

**This is not a PLO4 GTO solution.** It approximates an equilibrium of a restricted game: preflop plus the postflop play of the 112 most common pots. Hands are sorted into groups after the flop, boards are remembered only coarsely, and the betting options are cut down. Its figures measure how hard the strategy is to exploit **inside that model**, not how close it is to real PLO play.

Labels used below:
- **approximated game theory:** what the strategy does;
- **estimated EV:** values in big blinds;
- **statistical confidence:** ± 95% intervals and figures from sampled deals.

Nothing here is **solved game theory**.

Folder: `data/m5-trial`, outside git. The solution takes 6.9 GB; full copies of the tables kept at six deal counts take another 41 GB.

## In short

- **First baseline with real postflop play.** The 112 kept lines are played street by street to the river. They cover 61.5% of deals (statistical confidence, 2M sampled deals). The frozen flop formula of Preflop Baseline v2 now values only 3.4% of deals; the rest end preflop.
- **Solve:** 2.0 billion deals in 4.9 hours of solving, run in three approved stages (300M, 1B, 2B), signed regret with the plain average, seed 1. Memory peaked at 11.0 GB under a 17 GB cap.
- **Six-seat best-response check:** held-out gain summed over the six seats is **0.50 ± 0.10 bb/100** (statistical confidence). That is a lower bound, not exploitability. It is down from 5.60 ± 0.15 at 300M deals, and every seat improved. The check prices 80–92% of the decisions for UTG to the SB, and **59% for the BB**.
- **Stability between checkpoints:** over the last billion deals the average strategy moved 5.5 points per decision. 20% of the weight moved more than 10 points (approximated game theory, measured as movement). Movement per 100M deals is shrinking: 0.90 points early, 0.44 points at the end. Preflop is moving about 1.5 times as much as Preflop Baseline v2 did over its own doubling from 0.9B to 1.8B deals. **The solution has not settled.**
- **Limps do not go away: they grow.** First-in limps are UTG 8.3%, HJ 9.6%, CO 13.1%, BTN 20.7% (Preflop Baseline v2: 2–4%). Open-raises are smaller: UTG 10.6% against 16.0%. The BB calls 27–33% of opens against Baseline v2's 61–66%. You agreed Baseline v2 is not the target here. Its formula paid the out-of-position caller 7–20 points of equity more than real play does (`reports/m5_flopev.md`).
- **Still moving slowly:** UTG limps fell 1.1 points over the last billion deals. The SB raises 1.9 points less and limps 2.5 points more. The BB's calls rose 2 points. BTN is steady.

## The game

| | |
|---|---|
| Players, stacks | Six-max, 30 bb, blinds 0.5 / 1 |
| Preflop tree | As in Preflop Baseline v2: fold, limp, pot raise, all-in at 60% of the stack, at most two callers; 7,482 decisions |
| Postflop | The 112 kept lines (56 heads-up, 56 three-way), largest first, until they held 99% of the flop reach under Baseline v2. Heads-up menu as in the M5 plan; three-way capped at 2 raises per street; 4-way and more checked down. 1,910 flop, 7,112 turn and 16,314 river decisions |
| What a player knows after the flop | One of 256 hand groups on the board. The strategy also remembers one of 128 flop textures on the flop and turn, one of 16 turn textures on the turn, and, on the river, the hand's own strength on the turn (16 levels) |
| Pots outside the kept lines | The frozen Preflop Baseline v2 flop value v0.1 (estimated EV) |
| All-in before the flop | Equity on 4 sampled boards |
| Postflop showdowns | The hand's own board, scored exactly |
| Tables | 616M cells: 2.5 GB of regret plus 4.9 GB for the average |

## Provenance

| Stage | Deals | Time | Approved |
|---|---|---|---|
| Trial (`reports/m5_trial.md`) | 0 → 300M | 41 min | 2026-12-13 |
| Continued (`reports/m5_trial.md` section 6) | 300M → 1B | 1 h 47 min with the 600M comparison | 2026-12-13 |
| Continued to the baseline | 1B → 1,999,987,200 | 2 h 27 min | 2026-12-13 |

- Speed was 101,000–130,000 deals/s on 24 threads. Solving time across the 400 batches adds up to 4.9 h.
- Engine: external-sampling CFR with signed regret and the plain visit-weighted average, the setting chosen in `reports/stabilization.md`.
- Because threads share tables, a rerun gives a statistically equivalent solution, not a bit-identical one.
- **Kept copies:** full tables in `data/m5-trial/checkpoints/` at 1,000M, 1,105M, 1,315M, 1,525M, 1,840M and 2,000M deals. The gaps are uneven because a copy is made at the first 100M save after each 250M mark.

## Validation: best response per seat

Method: `reports/check_v2.md`, with the same settings as at 300M deals: 40M training deals, 40M held-out deals, exploration 0.3. The best response may change every decision the seat makes, preflop and postflop. Its gain on fresh deals is a **lower bound** on how much that seat can be exploited inside this game (statistical confidence). Units: bb per 100 hands.

| Seat | Held-out gain at 300M | **Held-out gain at 2B** | In-sample at 2B | Decisions priced at 300M → 2B | Levels |
|---|---|---|---|---|---|
| UTG | 1.55 ± 0.07 | **0.23 ± 0.04** | 0.27 | 88% → 92% | 8 |
| HJ | 1.20 ± 0.06 | **0.14 ± 0.04** | 0.17 | 87% → 91% | 8 |
| CO | 0.95 ± 0.06 | **0.12 ± 0.04** | 0.15 | 85% → 88% | 8 |
| BTN | 0.78 ± 0.06 | **0.01 ± 0.04** | 0.10 | 78% → 82% | 6 |
| SB | 0.68 ± 0.06 | **0.04 ± 0.05** | 0.01 | 72% → 80% | 8 |
| BB | 0.44 ± 0.05 | **−0.04 ± 0.04** | −0.02 | 52% → 59% | 7 |
| **Sum** | 5.60 ± 0.15 | **0.50 ± 0.10** | 0.68 | | |

- The check took 2 h 6 min. Memory peaked at 11.4 GB.
- At 1B deals the BB alone scored 0.02 ± 0.05. Kept to limped pots only, its gain was 0.018 ± 0.017, so there is no visible leak from the BB's lighter training there (`reports/m5_flopev.md` section 5).
- **The early seats are still measurably exploitable:** the UTG, HJ and CO gains are clearly above zero. The BTN, SB and BB gains are within noise of zero.
- **How much the check misses:** on exact small games (M1), this check found 9–21% of the true gain. So 0.50 bb/100 is a floor, and the true figure could be several bb/100.
- **Against Preflop Baseline v2:** under the same check settings Baseline v2 summed 1.04 ± 0.03 (`reports/baseline_v2.md`). The two games differ, so neither number says which strategy plays better poker. Each is measured inside its own model, and this one has far more decisions to exploit.

## Stability between checkpoints

Measured with `tools/m6_stability.py` (`reports/m6_stability.json`). For every decision and every column (hand class, or hand group and board) it compares the plain average strategy at two checkpoints. Each column is weighted by how often the later checkpoint visited it.

- **Moved:** half the sum of absolute differences, in points; 100 means a completely different action.
- **Over 10 points:** the share of the weight in columns that moved more than 10 points.
- **Recent play:** how far the strategy played between the two checkpoints is from the later average.

These are approximated game theory, measured as movement. They are not a distance from an equilibrium.

### Over the last billion deals (1,000M → 2,000M)

| Part of the game | Share of visits | Moved | Over 10 points |
|---|---|---|---|
| **All decisions** | 100% | **5.5** | **20.0%** |
| Preflop | 43.2% | 5.0 | 18.1% |
| — UTG / HJ / CO / BTN | | 4.2 / 4.1 / 4.1 / 4.4 | 14–16% |
| — SB / BB | | 6.2 / 5.8 | 23.3% / 21.4% |
| Flop | 15.3% | 6.6 | 24.8% |
| — limped / raised pots | | 5.8 / 7.0 | 21.8% / 26.3% |
| Turn | 18.9% | 5.4 | 19.7% |
| River | 22.6% | 5.7 | 20.5% |
| Postflop, BB (flop / turn / river) | | 6.1 / 5.1 / 5.7 | 19–23% |

### Checkpoint by checkpoint

| Interval | Deals in it | Moved | Moved per 100M deals | Recent play |
|---|---|---|---|---|
| 1,000M → 1,105M | 105M | 0.94 | 0.90 | 8.5 |
| 1,105M → 1,315M | 210M | 1.57 | 0.75 | 7.8 |
| 1,315M → 1,525M | 210M | 1.30 | 0.62 | 7.7 |
| 1,525M → 1,840M | 315M | 1.58 | 0.50 | 7.3 |
| 1,840M → 2,000M | 160M | 0.70 | 0.44 | 7.8 |

- **How to read this:** the plain average moves less with each step because each new deal is a smaller part of it.
- **Recent play has not converged:** what the solver plays over a few hundred million deals stays 7–8 points from the average. Most of that is sampling noise within an interval. Over a full billion deals it is 5.0 points.
- **Preflop Baseline v2 for reference,** preflop only, measured the same way:

  | Interval | Moved | Over 10 points |
  |---|---|---|
  | 902M → 1,802M | 3.4 | 10.9% |
  | 1,502M → 1,802M | 0.8 | 0.8% |

  This solution's preflop moved 5.0 / 18.1% over the same doubling, and 1.4 points over 1,525M → 1,840M. So it is about 1.5 times as unsettled as Baseline v2 was at the same deal count. That is not surprising: it has more than four times as many decisions, and its postflop values come from sampled play rather than a formula.

### Preflop frequencies across the checkpoints

Percent of all hands (approximated game theory). "Outside kept lines" is the share of deals valued by the frozen formula (statistical confidence, 2M sampled deals).

| Deals | UTG raise / limp | HJ | CO | BTN | SB | BB vs BTN raise / call / fold | Outside kept lines | All-in preflop |
|---|---|---|---|---|---|---|---|---|
| 300M | 10.3 / 13.7 | 12.1 / 13.1 | 14.6 / 14.7 | 18.9 / 20.4 | 32.3 / 35.1 | 10.4 / 27.9 / 61.7 | 6.0% | 11.3% |
| 1,000M | 10.6 / 9.4 | 12.8 / 9.9 | 15.3 / 13.0 | 19.6 / 20.4 | 28.8 / 39.4 | 10.5 / 31.3 / 58.2 | 3.8% | 6.2% |
| 1,315M | 10.6 / 8.9 | 12.7 / 9.7 | 15.2 / 13.0 | 19.5 / 20.5 | 28.0 / 40.4 | 10.4 / 32.1 / 57.4 | 3.6% | 5.5% |
| 1,525M | 10.6 / 8.6 | 12.7 / 9.6 | 15.2 / 13.0 | 19.5 / 20.6 | 27.6 / 41.0 | 10.4 / 32.6 / 57.0 | 3.5% | 5.2% |
| 1,840M | 10.6 / 8.4 | 12.6 / 9.6 | 15.1 / 13.1 | 19.6 / 20.7 | 27.1 / 41.6 | 10.3 / 33.2 / 56.5 | 3.4% | 4.8% |
| **2,000M** | **10.6 / 8.3** | **12.5 / 9.6** | **15.1 / 13.1** | **19.6 / 20.7** | **26.9 / 41.9** | **10.3 / 33.4 / 56.3** | **3.4%** | **4.7%** |
| Preflop Baseline v2, 1.8B | 16.0 / 3.2 | 19.9 / 2.3 | 25.0 / 2.2 | 32.7 / 3.5 | 31.4 / 38.5 | 6.9 / 66.2 / 26.9 | 1.2% | 3.1% |

- **Settled:** open-raises from UTG to BTN and the BTN's limps changed by at most 0.3 points over the last billion deals.
- **Still moving:** UTG limps (−1.1), the SB's raise/limp split (−1.9 / +2.5) and the BB's calls (+2.1 against the BTN). Each moved about half as much as over the billion deals before.
- The share outside the kept lines is falling slowly: 3.8% → 3.4%. The plan's warning line was 3%.

## What the strategy looks like

Percent of all hands (approximated game theory).

| | Postflop Baseline v1 | Preflop Baseline v2 |
|---|---|---|
| UTG first in: raise / limp | 10.6 / 8.3 | 16.0 / 3.2 |
| HJ first in | 12.5 / 9.6 | 19.9 / 2.3 |
| CO first in | 15.1 / 13.1 | 25.0 / 2.2 |
| BTN first in | 19.6 / 20.7 | 32.7 / 3.5 |
| SB first in | 26.9 / 41.9 | 31.4 / 38.5 |
| HJ vs UTG open: 3-bet / call | 6.0 / 6.2 | 4.9 / 6.7 |
| BTN vs CO open | 7.5 / 8.1 | 5.9 / 10.2 |
| SB vs BTN open | 10.8 / 8.7 | 7.8 / 21.4 |
| BB vs UTG / HJ / CO / BTN open: 3-bet / call | 6.0 / 27.1, 6.8 / 28.7, 8.0 / 31.4, 10.3 / 33.4 | 3.5 / 61.1, 4.0 / 62.6, 4.8 / 64.3, 6.9 / 66.2 |

Where hands end, from 2M sampled deals (statistical confidence):

| | Postflop Baseline v1 | Preflop Baseline v2 |
|---|---|---|
| Everyone folds | 30.4% | 20.5% |
| All-in preflop | 4.7% | 3.1% |
| Flop heads-up / 3-way / 4 or more | 51.2% / 12.5% / 1.2% | 58.8% / 17.1% / 0.4% |

**Answering "do the limps go away?": no.** Once the flop is played out, out-of-position callers realize less than the v0.1 formula assumed:
- the BB calling a raise realizes 85% of its equity, against 93%;
- in heads-up limped pots it realizes 70–74%, against 90–92% (estimated EV, `reports/m5_flopev.md`).

So the blinds defend less against raises, and limping in front of them gets cheaper. At 1B deals the BTN's limp and raise values were in balance for the hands that mix (limp +0.30, raise +0.14 bb for hands that limp; estimated EV). So the limps are what this game wants, not a training gap. The blind-defence figures, and how often each seat limps, are the parts of this baseline most likely to change as the game is refined, for example with more raise sizes or finer board memory.

## Known limitations (carry these into the trainer)

1. **Not settled.** The average moved 5.5 points over the last billion deals, and the early seats are still measurably exploitable. Treat UTG to CO limps, the SB's raise/limp split and the BB's calls as still drifting by 1–2 points.
2. **Lower bounds only.** Every gain is what one counter-strategy proved on fresh deals. On exact small games, the check found 9–21% of the true gain.
3. **The BB is the least tested seat.** 59% of its decisions are priced. Unpriced spots are played the strategy's way by the best response, so any leak there is not counted.
4. **Coarse board knowledge after the flop.**
   - A hand is known only by its group (256) and the remembered textures. M3b measured what that costs on exact games.
   - On the 20-card yardstick games, an exact counter-strategy won 31.6% of the pot against a 128-texture line. Against a line solved for that one flop it won 18.1% (solved game theory for those small games only, `reports/m3b.md`).
   - Those small games overstate the real loss somewhat, by an amount not measured.
   - Postflop frequencies are per group, not per exact hand.
5. **Restricted betting.**
   - Preflop: one raise size, all-in at 60% of the stack, at most two callers.
   - Postflop: the M5 menus, three-way capped at 2 raises per street, 4-way and more checked down.
   - A real player has options this strategy never faces.
6. **3.4% of deals still use the frozen flop formula.** The largest of these pots are 4-way limped pots. They are valued by a guess (estimated EV).
7. **One seed.** A second seed has not been run, so seed noise in the frequencies is not measured.

## How the trainer must label figures from this baseline

- **Approximated game theory:** preflop frequencies, and postflop frequencies in the kept lines (per hand group and board texture). Never call them "solved", "GTO" or "equilibrium".
- **Estimated EV:** every value in big blinds, and anything from pots outside the kept lines.
- **Statistical confidence:** intervals and sampled shares.
- **Least trusted, flag them:** the BB's spots, every seat's last decision in a hand, and the limp frequencies (point 1 above).
- Nothing here is **solved game theory**.

## Reproduce

```bash
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 300000000 --every 50000000
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 1000000000 --every 100000000
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 2000000000 --every 100000000 --keep-every 250000000
.venv/bin/python tools/m5.py check --folder data/m5-trial --deals 40000000           # about 2 h
.venv/bin/python tools/m5_compare.py                                                 # and --trial <kept copy>
.venv/bin/python tools/m6_stability.py
```

- Run each heavy step on its own, under the 17 GB memory cap (`systemd-run --user -p MemoryMax=17G -p MemorySwapMax=0`).
- The kept copy at 1B was made by hand before the third stage.
- Logs: `data/m5-trial.log`, `data/m5-check2b.log`, `data/m5-compare.log`, `data/m6-stability.log`.
