# Six-max PLO4 30bb Postflop Baseline v1 (M6, 4B deals, 2026-12-14)

**This is not a PLO4 GTO solution.** It approximates an equilibrium of a restricted game: preflop plus the postflop play of the 112 most common pots. Hands are sorted into groups after the flop, boards are remembered only coarsely, and the betting options are cut down. Its figures measure how hard the strategy is to exploit **inside that model**, not how close it is to real PLO play.

Labels used below:
- **approximated game theory:** what the strategy does;
- **estimated EV:** values in big blinds;
- **statistical confidence:** ± 95% intervals and figures from sampled deals.

Nothing here is **solved game theory**.

**Status.** The owner decided on 2026-12-13 that the 4B-deal solution, once checked, is the final 30bb Postflop Baseline v1. It is checked. Its tables are kept unchanged in `data/m5-trial/checkpoints/0003999974400`, so later runs in `data/m5-trial` cannot alter the baseline. The 2B-deal copy is kept beside it. Folder size: 21 GB, outside git.

## In short

- **First baseline with real postflop play.** The 112 kept lines are played street by street to the river. They cover 62.9% of deals (statistical confidence, 2M sampled deals). The frozen flop formula of Preflop Baseline v2 now values only 3.3% of deals; the rest end preflop.
- **Solve:** 4.0 billion deals in 9.7 hours of solving, run in four approved stages (300M, 1B, 2B, 4B). Signed regret with the plain average, seed 1. Memory peaked at 11.0 GB under a 17 GB cap.
- **Six-seat best-response check:** held-out gain summed over the six seats is **0.07 ± 0.09 bb/100** (statistical confidence). That is a lower bound, not exploitability. It is down from 0.50 ± 0.10 at 2B and 5.60 ± 0.15 at 300M.
  - Only UTG is still measurably exploitable, at 0.10 ± 0.03.
  - The check prices 80–93% of the decisions for UTG to the SB, and **59% for the BB**.
- **Stability between checkpoints:** from 2B to 4B the average strategy moved 4.7 points per decision, and 17% of the weight moved more than 10 points (approximated game theory, measured as movement). From 1B to 2B it was 5.5 points and 20%. Movement per 100M deals fell from 0.35 points to 0.19 points. **Still not settled,** but each doubling of deals now moves it less.
- **Limps do not go away.** First-in limps are UTG 7.7%, HJ 9.4%, CO 13.1%, BTN 20.9% (Preflop Baseline v2: 2–4%). The BB calls 29–35% of opens against Baseline v2's 61–66%. You agreed Baseline v2 is not the target here, because its formula paid the out-of-position caller 7–20 points of equity more than real play does (`reports/m5_flopev.md`).
- **Still drifting, in one direction:** over the last 2B deals, the SB's limps rose 2.1 points and its raises fell 1.6. The BB's calls against the BTN rose 1.9 points, and UTG limps fell 0.6. Open-raises from UTG to BTN and the BTN's limps changed by at most 0.2 points.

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
| Continued | 1B → 2.0B | 2 h 27 min | 2026-12-13 |
| Continued to the baseline | 2.0B → 3,999,974,400 | 4 h 53 min | 2026-12-13 |

- Speed was 101,000–130,000 deals/s on 24 threads, and 112,000–116,000 deals/s in the last stage. Solving time across the 800 batches adds up to 9.7 h.
- Engine: external-sampling CFR with signed regret and the plain visit-weighted average, the setting chosen in `reports/stabilization.md`.
- Because threads share tables, a rerun gives a statistically equivalent solution, not a bit-identical one.
- **Kept copies:** full tables at 2.0B and 4.0B deals in `data/m5-trial/checkpoints/`.
  - Copies made along the way (1.0B to 1.84B, 2.5B to 3.6B) were measured and then deleted, as the owner allowed. Their figures stay in `reports/m6_stability.json`, `reports/m6_stability_4b.json` and `reports/m5_compare.json`.

## Validation: best response per seat

Method: `reports/check_v2.md`, with the same settings at every deal count: 40M training deals, 40M held-out deals, exploration 0.3.
- The best response may change every decision the seat makes, preflop and postflop.
- Its gain on fresh deals is a **lower bound** on how much that seat can be exploited inside this game (statistical confidence).
- Units: bb per 100 hands.

| Seat | Held-out at 300M | Held-out at 2B | **Held-out at 4B** | In-sample at 4B | Decisions priced at 300M → 2B → 4B |
|---|---|---|---|---|---|
| UTG | 1.55 ± 0.07 | 0.23 ± 0.04 | **0.10 ± 0.03** | 0.12 | 88% → 92% → 93% |
| HJ | 1.20 ± 0.06 | 0.14 ± 0.04 | **0.03 ± 0.03** | 0.09 | 87% → 91% → 91% |
| CO | 0.95 ± 0.06 | 0.12 ± 0.04 | **0.02 ± 0.03** | 0.05 | 85% → 88% → 88% |
| BTN | 0.78 ± 0.06 | 0.01 ± 0.04 | **0.02 ± 0.04** | 0.02 | 78% → 82% → 83% |
| SB | 0.68 ± 0.06 | 0.04 ± 0.05 | **−0.02 ± 0.04** | 0.03 | 72% → 80% → 80% |
| BB | 0.44 ± 0.05 | −0.04 ± 0.04 | **−0.08 ± 0.04** | 0.01 | 52% → 59% → 59% |
| **Sum** | 5.60 ± 0.15 | 0.50 ± 0.10 | **0.07 ± 0.09** | 0.32 | |

- **Run:** the 4B check took 2 h 7 min; memory peaked at 11.4 GB.
- **Only UTG is still measurably exploitable.** HJ to BTN are within noise of zero.
- **The check has reached its noise floor for the blinds.** A negative held-out figure means the best response did worse on fresh deals than the strategy. Its training run chased noise in spots it had sampled too thinly. The BB's −0.08 ± 0.04 is the clearest case.
- **The BB in limped pots:** at 1B deals the BB's gain from changing only its limped-pot play was 0.018 ± 0.017, so there is no visible leak from the BB's lighter training there (`reports/m5_flopev.md` section 5).
- **How much the check misses:** on exact small games (M1), this check found 9–21% of the true gain. A sum near zero says the check can no longer find a counter-strategy at this budget. It does not say the strategy is unexploitable.
- **Against Preflop Baseline v2:** under the same check settings Baseline v2 summed 1.04 ± 0.03 (`reports/baseline_v2.md`). The two games differ, so neither number says which strategy plays better poker. Each is measured inside its own model.

## Stability between checkpoints

Measured with `tools/m6_stability.py` (`reports/m6_stability.json` for 1B → 2B, `reports/m6_stability_4b.json` for 2B → 4B). For every decision and every column (hand class, or hand group and board) it compares the plain average strategy at two checkpoints. Each column is weighted by how often the later checkpoint visited it.

- **Moved:** half the sum of absolute differences, in points; 100 means a completely different action.
- **Over 10 points:** the share of the weight in columns that moved more than 10 points.
- **Recent play:** how far the strategy played between the two checkpoints is from the later average.

These are approximated game theory, measured as movement. They are not a distance from an equilibrium.

### One doubling against the next

| Part of the game | Share of visits | Moved 1B → 2B | **Moved 2B → 4B** | Over 10 points, 1B → 2B | **Over 10 points, 2B → 4B** |
|---|---|---|---|---|---|
| **All decisions** | 100% | 5.5 | **4.7** | 20.0% | **17.0%** |
| Preflop | 43% | 5.0 | **4.3** | 18.1% | **15.4%** |
| — UTG / HJ / CO / BTN | | 4.1–4.4 | **3.4–3.6** | 14–16% | **12–13%** |
| — SB / BB | | 6.2 / 5.8 | **5.5 / 5.0** | 23% / 21% | **20% / 18%** |
| Flop | 15% | 6.6 | **5.7** | 24.8% | **21.1%** |
| — limped / raised pots | | 5.8 / 7.0 | **5.0 / 6.0** | 22% / 26% | **18% / 22%** |
| Turn | 19% | 5.4 | **4.5** | 19.7% | **16.5%** |
| River | 23% | 5.7 | **4.9** | 20.5% | **17.8%** |
| Postflop, BB (flop / turn / river) | | 6.1 / 5.1 / 5.7 | **5.2 / 4.3 / 5.0** | 19–23% | **16–20%** |

Preflop Baseline v2 for reference, preflop only, measured the same way: 3.4 points and 10.9% over its doubling from 902M to 1,802M deals. This solution's preflop is still about 1.3 times as unsettled as that. It has more than four times as many decisions, and its postflop values come from sampled play rather than a formula.

### Checkpoint by checkpoint

| Interval | Deals in it | Moved | Moved per 100M deals | Recent play |
|---|---|---|---|---|
| 1,000M → 1,105M | 105M | 0.94 | 0.90 | 8.5 |
| 1,105M → 1,315M | 210M | 1.57 | 0.75 | 7.8 |
| 1,315M → 1,525M | 210M | 1.30 | 0.62 | 7.7 |
| 1,525M → 1,840M | 315M | 1.58 | 0.50 | 7.3 |
| 1,840M → 2,000M | 160M | 0.70 | 0.44 | 7.8 |
| 2,000M → 2,525M | 525M | 1.82 | 0.35 | 6.6 |
| 2,525M → 3,050M | 525M | 1.43 | 0.27 | 6.6 |
| 3,050M → 3,575M | 525M | 1.16 | 0.22 | 6.6 |
| 3,575M → 4,000M | 425M | 0.81 | 0.19 | 6.6 |

- **How to read this:** the plain average moves less with each step because each new deal is a smaller part of it.
- **Recent play has not converged:** what the solver plays over 500M deals stays 6.6 points from the average. Most of that is sampling noise within an interval. Over a full 2B deals it is 4.4 points, against 5.0 over the billion deals before.
- **Expect slow change from here.** Each doubling now moves the average about 15% less than the doubling before.

### Preflop frequencies across the checkpoints

Percent of all hands (approximated game theory). "Outside kept lines" is the share of deals valued by the frozen formula (statistical confidence, 2M sampled deals).

| Deals | UTG raise / limp | HJ | CO | BTN | SB | BB vs BTN raise / call / fold | Outside kept lines | All-in preflop |
|---|---|---|---|---|---|---|---|---|
| 300M | 10.3 / 13.7 | 12.1 / 13.1 | 14.6 / 14.7 | 18.9 / 20.4 | 32.3 / 35.1 | 10.4 / 27.9 / 61.7 | 6.0% | 11.3% |
| 1,000M | 10.6 / 9.4 | 12.8 / 9.9 | 15.3 / 13.0 | 19.6 / 20.4 | 28.8 / 39.4 | 10.5 / 31.3 / 58.2 | 3.8% | 6.2% |
| 2,000M | 10.6 / 8.3 | 12.5 / 9.6 | 15.1 / 13.1 | 19.6 / 20.7 | 26.9 / 41.9 | 10.3 / 33.4 / 56.3 | 3.4% | 4.7% |
| 2,525M | 10.6 / 8.1 | 12.5 / 9.5 | 15.1 / 13.1 | 19.6 / 20.8 | 26.3 / 42.7 | 10.2 / 34.1 / 55.7 | 3.3% | 4.3% |
| 3,050M | 10.6 / 7.9 | 12.5 / 9.5 | 15.1 / 13.1 | 19.6 / 20.8 | 25.8 / 43.3 | 10.2 / 34.6 / 55.2 | 3.3% | 4.0% |
| 3,575M | 10.6 / 7.8 | 12.5 / 9.4 | 15.1 / 13.1 | 19.6 / 20.9 | 25.5 / 43.7 | 10.1 / 35.0 / 54.8 | 3.3% | 3.8% |
| **4,000M** | **10.7 / 7.7** | **12.5 / 9.4** | **15.1 / 13.1** | **19.6 / 20.9** | **25.3 / 44.0** | **10.1 / 35.3 / 54.6** | **3.3%** | **3.7%** |
| Preflop Baseline v2, 1.8B | 16.0 / 3.2 | 19.9 / 2.3 | 25.0 / 2.2 | 32.7 / 3.5 | 31.4 / 38.5 | 6.9 / 66.2 / 26.9 | 1.2% | 3.1% |

**Settled:** open-raises from UTG to BTN, HJ and CO limps, and the BTN's limps changed by at most 0.2 points over the last 2B deals.

**Still moving:** the SB's raise/limp split and the BB's calls move the same way at every checkpoint, so this is a trend, not noise.
- The plain average at 4B is half the average at 2B and half what was played since. So the play of the last 2B deals can be worked out from the two averages.
- Worked out that way, it was:

  | Spot | Average at 4B | Played in the last 2B deals |
  |---|---|---|
  | BB calls vs BTN raise | 35.3% | about 37% |
  | SB limps | 44.0% | about 46% |
  | SB raises | 25.3% | about 24% |
  | UTG limps | 7.7% | about 7% |

- The average is still catching up with the play. Read these frequencies as moving 1–2 points further in the same direction.

**Outside the kept lines:** the share is flat at 3.3%, so it will not fall under the plan's 3% warning line. The owner decided not to add postflop trees for these pots.

## What the strategy looks like

Percent of all hands at 4B deals (approximated game theory).

| | Postflop Baseline v1 | Preflop Baseline v2 |
|---|---|---|
| UTG first in: raise / limp | 10.7 / 7.7 | 16.0 / 3.2 |
| HJ first in | 12.5 / 9.4 | 19.9 / 2.3 |
| CO first in | 15.1 / 13.1 | 25.0 / 2.2 |
| BTN first in | 19.6 / 20.9 | 32.7 / 3.5 |
| SB first in | 25.3 / 44.0 | 31.4 / 38.5 |
| HJ vs UTG open: 3-bet / call | 5.8 / 5.5 | 4.9 / 6.7 |
| BTN vs CO open | 7.4 / 7.9 | 5.9 / 10.2 |
| SB vs BTN open | 10.9 / 7.9 | 7.8 / 21.4 |
| BB vs UTG / HJ / CO / BTN open: 3-bet / call | 5.9 / 28.6, 6.7 / 30.4, 7.9 / 33.2, 10.1 / 35.3 | 3.5 / 61.1, 4.0 / 62.6, 4.8 / 64.3, 6.9 / 66.2 |

Where hands end, from 2M sampled deals (statistical confidence):

| | Postflop Baseline v1 | Preflop Baseline v2 |
|---|---|---|
| Everyone folds | 30.1% | 20.5% |
| All-in preflop | 3.7% | 3.1% |
| Flop heads-up / 3-way / 4 or more | 51.6% / 13.5% / 1.1% | 58.8% / 17.1% / 0.4% |

**Answering "do the limps go away?": no.** Once the flop is played out, out-of-position callers realize less than the v0.1 formula assumed:
- the BB calling a raise realizes 85% of its equity, against 93%;
- in heads-up limped pots it realizes 70–74%, against 90–92% (estimated EV, `reports/m5_flopev.md`).

So the blinds defend less against raises, and limping in front of them gets cheaper. At 1B deals the BTN's limp and raise values were in balance for the hands that mix (limp +0.30, raise +0.14 bb for hands that limp; estimated EV). So the limps are what this game wants, not a training gap. The blind-defence figures, and how often each seat limps, are the parts of this baseline most likely to change as the game is refined, for example with more raise sizes or finer board memory.

## Known limitations (carry these into the trainer)

1. **Not fully settled.** The average moved 4.7 points from 2B to 4B. The SB's raise/limp split and the BB's calls are still trending by 1–2 points; treat them as approximate to that degree. Only UTG is still measurably exploitable by the check.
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
6. **3.3% of deals still use the frozen flop formula.** The largest of these pots are 4-way limped pots. They are valued by a guess (estimated EV). The owner decided not to add postflop trees for them.
7. **One seed.** The owner decided not to run a second seed, so seed noise in the frequencies is not measured.

## How the trainer must label figures from this baseline

- **Approximated game theory:** preflop frequencies, and postflop frequencies in the kept lines (per hand group and board texture). Never call them "solved", "GTO" or "equilibrium".
- **Estimated EV:** every value in big blinds, and anything from pots outside the kept lines.
- **Statistical confidence:** intervals and sampled shares.
- **Least trusted, flag them:**
  - the BB's spots;
  - every seat's last decision in a hand;
  - the SB's limp/raise split and the BB's calling frequencies (point 1 above).
- Nothing here is **solved game theory**.

## Reproduce

```bash
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 300000000 --every 50000000
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 1000000000 --every 100000000
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 2000000000 --every 100000000 --keep-every 250000000
.venv/bin/python tools/m5.py solve --folder data/m5-trial --deals 4000000000 --every 100000000 --keep-every 500000000
.venv/bin/python tools/m5.py check --folder data/m5-trial --deals 40000000           # about 2 h
.venv/bin/python tools/m5_compare.py                                                 # and --trial <kept copy>
.venv/bin/python tools/m6_stability.py --since 1990000000 --out reports/m6_stability_4b.json
```

- Run each heavy step on its own, under the 17 GB memory cap (`systemd-run --user -p MemoryMax=17G -p MemorySwapMax=0`).
- The kept copy at 1B was made by hand before the third stage.
- Logs: `data/m5-trial.log`, `data/m5-check2b.log`, `data/m5-check4b.log`, `data/m5-compare.log`, `data/m6-stability.log`.
