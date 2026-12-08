# Progress

## Where we stopped

**Phase 1 (foundations) is built and passing on branch `build/phase-1`, waiting for the owner's go-ahead.** Not merged to `main`. Nothing for Phase 2 has started.

Try it:

```bash
cd ~/IdeaProjects/root/plo-trainer && git switch build/phase-1 && make install && make test
```

Expect 25 passed in about 10 seconds.

## What is done

- Phase 0: plan approved, `config.toml` approved.
- Phase 1: `plo/` package with cards, 16,432 hand classes, 4-card Omaha evaluator, heads-up equity (exact and sampled), preflop tree with limps at 30bb. Tests in `tests/`.
- Switched to 6-handed (UTG, HJ, CO, BTN, SB, BB) at the owner's request; 7-handed is a config change, see `LATER.md`.
- One departure from the brief: tree sizes are our own (`DECISIONS.md`, "action rules as built"), not 5,077 and 17,398.

## What is next (only after the owner says go)

Phase 2: solve small games with known values (Kuhn, Leduc), then the 7-handed 30bb tree with limps. Needs a plan for terminal values (fold, all-in showdown, flop with realization table) and checkpointing.

## Open questions for the owner

- Merge `build/phase-1` into `main`? (Local only.)
- Delete `probes/tree_probe.py`, now superseded?

## Rules for a new session

Follow the Phase list in the owner's brief. One phase at a time. Ask before deleting, pushing, spending money, or any solve over one hour. This session is the shepherd for the repo; no other shepherd exists.
