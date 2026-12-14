# Progress

## Where we stopped

**Revised plan in progress (PLAN.md, "Revised plan").** Steps 1, 2 and the Baseline v1 production run are done on branch `build/stabilize-solver`: see `reports/stabilization.md`, `reports/validation.md` and `reports/baseline_v1.md`. Signed regret with the plain average is now the default. The Phase 3 trainer is parked on `build/phase-3`.

**After the external review: steps 1–3 done on branch `build/check-v2`** (sharper check, float64 averages, guards; `reports/check_v2.md`), pushed and merged into `main` on 2026-12-11.

**Step 4 done on branch `build/smooth-flop-value`: flop value v0.1 (smooth factor by nut percentile) and Baseline v2** (`reports/baseline_v2.md`). Not pushed, not merged. **The flop value is frozen at v0.1** (owner, 2026-12-11): no more preflop-only work.

**Step 5 (DCFR) done on branch `build/dcfr`:** DCFR loses to signed regret under sampling on Kuhn, Leduc, the M1 subgame and the 30bb game (`reports/dcfr_30bb.md`: 8.46 against 5.80 bb/100 summed held-out gain, three seeds). Not adopted.

**Now: postflop solver (`POSTFLOP_PLAN.md`, approved 2026-12-11).** M1 done on `build/dcfr`: `reports/m1_subgame.md`. Exact heads-up flop subgame solved to under 0.1% of the pot on three flops; the sampled engine converges toward it (3.6–3.9% of the pot at 300M deals); our sampled best-response check is unbiased but finds only 9–21% of the exact gain. M2 done (owner said "Start M2", 2026-12-11): `reports/m2_groups.md`. 256 groups per street cost 3.5–7.7% of the pot; river groups by strength stop at about 100 (74–104 distinct strengths per board); river as 64 strength × 4 blocker levels brings it to 3.3–5.6%. Owner picked B = 256 with the blocker river (2026-12-12); tables built. M3 done: `reports/m3_line.md`. The line runs at 205,000 deals/s in 7.3 GB and settles within its grouped game (0.20 bb/100 per seat, lower bound), but in the M1 games the exact counter-strategy wins 45–63% of the pot: the strategy does not know the board (one strategy per group across every flop, turn and river card). M2's 3.3–5.6% gave each board its own strategy, so it measured only part of the cost. M3b done (owner approved 2026-12-12): `reports/m3b.md`. The engine matches the exact solver under the same grouping (no bug). Best affordable memory: 64 (or 128) flop textures, 16 turn textures, river remembers the hand's own turn strength (16 levels); 7.8 GB (9.0 GB) of strategy in the full game. Exact flops are no better at this budget; flop subsets are worse than textures. Line scores in the M1 games carry about 14–18 points from their 7-card runout deck. 20-card yardstick done (owner approved 2026-12-12; `reports/m3b.md`, Update): 128 flop textures beat 64 (mean 31.6 against 34.5% of the pot; single-flop lines 18.1%), so M5 uses 128 flop textures, 16 turn textures and the hand-strength river: 9.0 GB of strategy. Saved M3b line solves deleted as approved. Owner locked 128 flop textures, 16 turn textures, 16 turn-strength river levels (2026-12-12). M4 done: `reports/m4_three_way.md`. Exact three-player check (13-card Kuhn on the 3-way tree): best responses win 0.41% of the pot at 100M deals; the sampled check stays a lower bound. The 3-way line runs at 206,000 deals/s in 7.3 GB; per-seat check at 300M deals 0.8–1.0 bb/100 (lower bound). Estimate for M5: this line is 2.1% of deals, so giving it 300M deals takes about 14 billion deals in the full game. The owner asked for the M5 plan (2026-12-13): `reports/m5_plan.md`. 112 kept lines, 75.2% of deals; solve about 10.8 GB; estimated 35,000–50,000 deals/s, so a 300M-deal trial takes 1.7–2.4 h. Owner approved the plan as proposed (2026-12-13). Steps A (build, tests) and B (20M-deal full-size run: 11.0 GB, 135,000 deals/s from a cold start, check fits in 11.1 GB) done; see `reports/m5_plan.md`, Update. Step C done (owner approved 2026-12-13): `reports/m5_trial.md`. 300M deals in 41 minutes (114,000–130,000 deals/s, 11.0 GB); held-out best response summed over seats 5.60 bb/100 (lower bound, preflop and postflop). Preflop moves away from Baseline v2 at the same deal count: BB defends far less, limps rise, pots outside the kept lines 6.0% of deals against 4.0%. Owner approved continuing to 1B deals with comparisons at 600M and 1B, and holding the check (2026-12-13): `reports/m5_trial.md`, section 6. At 1B deals (1 h 47 min, 109,000–117,000 deals/s, 11.0 GB): pots outside the kept lines 3.8% (falling, above 3%); BTN limp unchanged at 20%; BB calls 31% of BTN opens against Baseline v2's 66%. The owner's bar for the full solve is not met, so the check was not run. Limped 2–3-player pots and every single-raised BB pot are kept lines, so the frozen value does not explain the gap. Owner approved the flop-value comparison (2026-12-13): `reports/m5_flopev.md`. Real play pays the out-of-position preflop caller much less than the v0.1 formula did (BB keeps 85–86% of equity after calling a raise against the formula's 93%, 70–78% in limped pots against 90–93%); with the initiative, real play and the formula agree at about 100%. BTN first in: limpers get +0.30 bb limping against +0.14 raising; raisers +0.84 raising against +0.65 limping, so the mix is in balance. BB training in BTN-vs-BB pots: about 70% of the BTN's updates in raised pots, 25–35% in limped pots. Baseline v2 is therefore not the target for BB defence and limping. Owner approved option 3 and agreed Baseline v2 is not the target for BB defence or limping (2026-12-13). BB best response at 1B (`reports/m5_flopev.md`, section 5): held-out 0.02 ± 0.05 bb/100 (0.44 ± 0.05 at 300M); its changes inside limped pots alone 0.018 ± 0.017, heads-up behind one limper 0.008 ± 0.016 (lower bounds). No heavy limped-pot leak visible. Owner approved the 2B run, the six-seat check and the M6 report (2026-12-13). **M6 done: `reports/postflop_baseline_v1.md`, Six-max PLO4 30bb Postflop Baseline v1** (`data/m5-trial`, 2.0B deals, 4.9 h of solving; full table copies at six deal counts in `data/m5-trial/checkpoints/`, 41 GB). Six-seat held-out best response summed 0.50 ± 0.10 bb/100 (lower bound; 5.60 at 300M; UTG 0.23, HJ 0.14, CO 0.12, others within noise of zero; BB 59% priced). The average moved 5.5 points over the last billion deals (`tools/m6_stability.py`), about 1.5 times Preflop Baseline v2's preflop movement over the same doubling: not settled. Limps stay (BTN 20.7%, UTG 8.3%), BB calls 27–33% of opens, 3.4% of deals still on the frozen formula. Owner approved continuing to 4B (no second seed, no trees for the last 3.4%) and pruning kept copies to 2B and 4B (2026-12-13). **At 4B deals (9.7 h of solving in all), the final Postflop Baseline v1:** six-seat held-out sum 0.07 ± 0.09 bb/100 (only UTG above zero, 0.10 ± 0.03); average moved 4.7 points from 2B to 4B (5.5 from 1B to 2B); SB limp/raise split and BB calls still trending by 1–2 points. Baseline tables: `data/m5-trial/checkpoints/0003999974400`. Owner asked for the export plan (2026-12-14). **M7 plan proposed: `reports/trainer_export_plan.md`.** Preflop drills re-priced from the 4B solution; new flop, turn and river drills from a pool of about 300,000 decisions dealt in real play; values per action from a 100M-deals-per-seat pass on the full game (about 2 h, asked again before it starts; 81% of flop, 92% of turn, 87% of river decisions priced in bb, estimated from `tools/m7_ev_budget.py`). **Waiting for the owner's four decisions in that plan.**

Trainer labels done on `build/trainer-v2` (worktree `~/IdeaProjects/worktrees/plo-trainer/trainer-v2`). Its data from Baseline v2 is built: `data/trainer-baseline-v2.npz` (35 spots, 28 minutes; the old `data/trainer.npz` is kept). Play it from that worktree with `.venv/bin/python -m plo.trainer --data ~/IdeaProjects/root/plo-trainer/data/trainer-baseline-v2.npz`. Waiting for the owner's 100 hands.

**Memory lesson (2026-12-11):** the machine ran out of memory with M1 and a 15.5 GB best-response check running together; the Linux out-of-memory killer took down the Claude app with them. Heavy jobs now run one at a time, each in its own memory-capped unit (`systemd-run --user -p MemoryMax=...`).

Postflop Baseline v1: `data/m5-trial` (4.0 billion deals; 21 GB with kept copies at 2B and 4B), six-seat held-out gain 0.07 ± 0.09 bb/100 (`reports/postflop_baseline_v1.md`).

Baseline v2: `data/baseline-v2` (1.80 billion deals, 3 GB plus 18 GB of checkpoints), held-out gain summed over seats 1.82 ± 0.03 bb/100 with the sharper check. Rerun: `bash tools/baseline_v2.sh` (about 2 hours).

Baseline v1: `data/baseline-v1` (1.80 billion deals, 3 GB plus 18 GB of checkpoints), held-out gain summed over seats **1.85 ± 0.03 bb/100 with the sharper check** (1.76 ± 0.16 with the original one) against 22.33 for the old RM+ solution `data/trial-s1` (kept as the comparison baseline, measured with the original check). Rerun everything: `bash tools/baseline_v1.sh` (about 2.5 hours), then `bash tools/recheck_v2.sh` (about 1.5 hours).

Published (public): https://github.com/RoHinojosa/plo-trainer, all six branches. `main` was brought up to date with `build/stabilize-solver` on 2026-12-10 at the owner's request. Worked hand examples: `reports/hand_examples.md`.

Tools: `plo/validate.py` (best response per seat, held-out lower bound with 95% interval), `tools/summarize_validation.py` (report tables; `solution FILE...` for one solution), `tools/hand_history.py` (plays out sample hands with any solved strategy; hands end at the flop).

Read `reports/phase2.md` first (results, public-figure comparison, how far from settled).

Try it (all commands from `~/IdeaProjects/root/plo-trainer`):

```bash
git switch build/phase-2 && make install && make test
```

Expect 32 passed (33 on `build/linear-averaging`) in about 30 seconds (includes Kuhn and Leduc through the real solver).

```bash
.venv/bin/python -m plo.check data/trial-s1 data/trial-s2
.venv/bin/python -m plo.report data/trial-s1
```

The two solution folders in `data/` are not in git (about 2 GB each). To make new ones: `.venv/bin/python -m plo.solve --out data/NAME --minutes 30 --seed 1` (same `--out` resumes).

## What is done

- Phase 0 and 1: plan, config, cards, 16,432 hand classes, 4-card evaluator, equity, tree with limps. Switched to 6-handed at the owner's request.
- Phase 2: one solver kernel (`plo/kernel.py`) proven on Kuhn and Leduc, then run on the real tree. Two seeds (2.5B and 2.7B deals, after the extra 80 minutes the owner approved) agree within 0.2 points; ranges widen UTG to BTN. Measured gain from deviating, corrected 2026-12-09: 1.2 to 2.1 bb/100 per seat with a 40M-deal probe, up to 3.7 (CO) with 80M; these are lower bounds, not a best response. The earlier "at most 0.8" used a weaker probe. Full details in `reports/solver_audit.md`. Report compares with three public sources.

## Phase 3 state

Trainer built on branch `build/phase-3`: `make trainer`, then open http://127.0.0.1:8000. Needs `data/trainer.npz`, made by `.venv/bin/python -m plo.export data/trial-s1 data/trial-s2` (about 35 minutes). History goes to `data/history.sqlite`. Not yet played by the owner (done-when: 100 hands, totals match SQL, worth using daily).

## Open items for the owner

- **Linear averaging** (branch `build/linear-averaging`) is superseded: it helps only with RM+, and signed regret with the plain average beats both. It is kept as an option on `build/stabilize-solver`.
- **Limps look too common** (UTG 3.5% in Baseline v1, down from 7.3% with RM+, vs under 0.5% in one public source, and still falling slowly). The rest is probably the guessed flop values, not fixable before Phase 5. Do we keep limps in the trainer's first 48 spots? My pick: yes, but flag them as "v0 estimate, least trusted".
- **Checkpoint disk use.** Baseline v1 and v2 keep 18 GB of checkpoints each (each 1.8B copy duplicates its final solution). Disk has 1.3 TB free; nothing deleted. Remove the duplicates later? Needs the owner's OK.
- **Second seed of Baseline v2** (about 1.5 hours with the check) would show how much of the v1 → v2 strategy differences is seed noise. Not started.
- **Local model.** `qwen3:30b` thinks aloud and failed the 18-of-20 test on log summaries. Phase 3's per-hand "why" lines and the leak report need a different setup. My pick: when we reach Phase 3, try the model's thinking switch via a different Ollama call or ask to download a smaller model.
- Merge `build/phase-2` into `main`? Delete `probes/tree_probe.py`?

## Rules for a new session

Follow the Phase list in the owner's brief. One phase at a time. Ask before deleting, pushing, spending money, or any solve over one hour. This session is the shepherd for the repo; no other shepherd exists.
