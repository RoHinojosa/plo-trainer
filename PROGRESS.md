# Progress

## Where we stopped

**Revised plan in progress (PLAN.md, "Revised plan").** Step 1 (stabilize the solver) is done on branch `build/stabilize-solver`: see `reports/stabilization.md`. Waiting for the owner before step 2 (best-response validation). The Phase 3 trainer is parked on `build/phase-3`.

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

- **Faster averaging is built and tested** on branch `build/linear-averaging` (cut from `build/phase-2`): about half the gain-by-deviating at the same number of deals (mean 6.8 to 3.6 bb/100 after 10 minutes). Needs a merge decision. For Phase 3, solve a fresh folder with it for a longer time (owner OK needed if over an hour).
- **Limps look too common** (UTG 7.3% after the longer solve, down from 11.5%, vs under 0.5% in one public source). Part of it was under-solving; the rest is probably the guessed flop values, not fixable before Phase 5. Do we keep limps in the trainer's first 48 spots? My pick: yes, but flag them as "v0 estimate, least trusted".
- **Local model.** `qwen3:30b` thinks aloud and failed the 18-of-20 test on log summaries. Phase 3's per-hand "why" lines and the leak report need a different setup. My pick: when we reach Phase 3, try the model's thinking switch via a different Ollama call or ask to download a smaller model.
- Merge `build/phase-2` into `main`? Delete `probes/tree_probe.py`?

## Rules for a new session

Follow the Phase list in the owner's brief. One phase at a time. Ask before deleting, pushing, spending money, or any solve over one hour. This session is the shepherd for the repo; no other shepherd exists.
