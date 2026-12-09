# Progress

## Where we stopped

**Phase 2 (preflop solver v0, 6-handed 30bb with limps) is built, measured and written up on branch `build/phase-2`, waiting for the owner's go-ahead.** `main` has Phase 1 (merged earlier). Nothing for Phase 3 has started.

Read `reports/phase2.md` first (results, public-figure comparison, how far from settled).

Try it (all commands from `~/IdeaProjects/root/plo-trainer`):

```bash
git switch build/phase-2 && make install && make test
```

Expect 32 passed in about 30 seconds (includes Kuhn and Leduc through the real solver).

```bash
.venv/bin/python -m plo.check data/trial-s1 data/trial-s2
.venv/bin/python -m plo.report data/trial-s1
```

The two solution folders in `data/` are not in git (about 2 GB each). To make new ones: `.venv/bin/python -m plo.solve --out data/NAME --minutes 30 --seed 1` (same `--out` resumes).

## What is done

- Phase 0 and 1: plan, config, cards, 16,432 hand classes, 4-card evaluator, equity, tree with limps. Switched to 6-handed at the owner's request.
- Phase 2: one solver kernel (`plo/kernel.py`) proven on Kuhn and Leduc, then run on the real tree. Two seeds (2.5B and 2.7B deals, after the extra 80 minutes the owner approved) agree within 0.2 points; ranges widen UTG to BTN. Measured gain from deviating: 0.8 bb/100 at UTG, 0.5 at HJ, about zero for the other seats (was 1.9 to 3.4 after 30 minutes). Report compares with three public sources.

## Open items for the owner

- **Faster solving method?** The owner asked whether this is the fastest route to equilibrium. It is not: linear weighting of the average strategy (and a few other standard changes) would likely converge faster. See `DECISIONS.md`, newest entry. My pick: a 10-minute comparison trial before Phase 3.
- **Limps look too common** (UTG 7.3% after the longer solve, down from 11.5%, vs under 0.5% in one public source). Part of it was under-solving; the rest is probably the guessed flop values, not fixable before Phase 5. Do we keep limps in the trainer's first 48 spots? My pick: yes, but flag them as "v0 estimate, least trusted".
- **Local model.** `qwen3:30b` thinks aloud and failed the 18-of-20 test on log summaries. Phase 3's per-hand "why" lines and the leak report need a different setup. My pick: when we reach Phase 3, try the model's thinking switch via a different Ollama call or ask to download a smaller model.
- Merge `build/phase-2` into `main`? Delete `probes/tree_probe.py`?

## Rules for a new session

Follow the Phase list in the owner's brief. One phase at a time. Ask before deleting, pushing, spending money, or any solve over one hour. This session is the shepherd for the repo; no other shepherd exists.
