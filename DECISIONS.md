# Decisions

What we chose and why. Newest at the bottom. "Proposed" means waiting for the owner.

## 2026-12-08 — Minimal is the standard

One page, one command, fewest settings, files and dependencies. Anything past the current phase goes in `LATER.md`.

## 2026-12-08 — Local git only; repo at `~/IdeaProjects/root/plo-trainer`

No GitHub until the owner asks.

## 2026-12-08 — Python with Numba for the fast part

Speed test: Numba 0.68.1 runs on Python 3.14.4, uses all 24 cores, about 20 billion simple operations per second. The 5080 is not needed for the solver. The 30bb tree is 1.5 GB (6.7 GB with limps) against 30 GB of RAM. Revisit only if a measured run is too slow.

## 2026-12-08 — Reuse is ideas, not code

The shelved `plo-river` solver is GDScript for 5 cards and heads-up river only. We port the ideas (evaluator scoring, CFR+ loop, test cases) and rewrite every place that assumed 5 cards. The video poker trainer and Sim Royale look are copied by pattern; the online leaderboard parts are left out.

## 2026-12-08 — Limps are in at 30bb from the start (overrides "no limping")

The owner's last instruction in the brief says to include limps at 30bb immediately; this overrides the earlier "no limping" line and the earlier plan to park limps in `LATER.md`. 100bb stays no-limp (about 30 GB would not fit in RAM). **Proposed rule:** any seat may limp when unraised; the small blind may complete; the big blind may check; a limp does not count toward the 2-callers cap. My tree count under these rules is about 51,000 decision-actions (6.7 GB), which matches the owner's 5.6 GB estimate once the gap in the next entry is allowed for.

## 2026-12-08 — Our code defines the action rules; tree test uses our own count (proposed)

A counter built from the rules as written gives 5,504 decision points and 11,481 actions at 30bb (owner: 5,077 and 9,613), and 18,527 and 39,012 at 100bb (owner: 17,398 and 33,666). Raise sizes match exactly (3.5, 12, 37.5, all-in). Variants tried and rejected: caller cap of 1 or 3; cap counted over the whole hand; capped players fold-only. The owner's pruning rule is unknown. Plan: write our rule list into this file in Phase 1 and test our own count. Probe: `probes/tree_probe.py`.

## 2026-12-08 — Local model: qwen3:30b already installed, no download (proposed)

`~/.llama-app/llama` is llama.cpp with no models. Ollama runs `qwen3:30b` at `127.0.0.1:11434` (also used by Open WebUI). It fills about 14.7 of 16 GB on the 5080, so solving and writing take turns. Warm speed about 10 tokens per second; it writes its reasoning even with thinking off in the request, so `tools/local.py` adds "no thinking" to the prompt and strips leftovers. Per-hand "why" lines are written per hand type, not per hand, to fit one night. A smaller model is a question for the owner if it proves too slow.

## 2026-12-08 — Trainer mistake allowance in bb (proposed)

Same idea as the video poker slider, in big blinds: 0 to 0.5bb, default 0.05bb.

## 2026-12-08 — Owner approved the Phase 0 plan and settings

All four picks stand: our code defines the action rules, limps as proposed, `qwen3:30b` with no download, mistake allowance 0 to 0.5bb default 0.05bb. `config.toml` is the approved settings file.

## 2026-12-08 — The action rules as built (Phase 1)

Implemented in `plo/tree.py`, which is the single source of truth:
1. Seats act UTG, MP, HJ, CO, BTN, SB, BB. Blinds 0.5 / 1, no ante, no rake. Blinds have not "acted" yet, so the big blind gets an option after limps.
2. Actions: fold, call, pot raise. Unraised, a call is a limp (the big blind "checks"). Limps need `limps = true`; the small blind completing needs `sb_may_complete`.
3. Pot raise goes to: current bet + pot + the raiser's call amount. 3.5, then 12, then 37.5 at 100bb. Matches the owner's table.
4. A raise to 60% of the stack or more (or past the stack) is an all-in. Nobody gets an all-in option otherwise.
5. After a raise, at most 2 players may call it, counted afresh after each raise. A capped player can fold or raise, or call if the call is all-in. Limps do not count toward the cap.
6. A decision point is a node where the player to act has 2 or more actions. The betting ends when everyone left has acted and matched the bet; two or more players left means a flop.

Sizes under these rules (tests pin them): 30bb with limps 24,440 decision points and 50,994 actions (6.7 GB at two 4-byte numbers per hand per action); 30bb without limps 5,504 and 11,481; 100bb without limps 18,527 and 39,012. The owner's 5,077 / 17,398 are not matched; the cause stays unknown. `probes/tree_probe.py` is now superseded by `plo/tree.py` and gives the same numbers; delete it when the owner says so.

## 2026-12-08 — Equity checks use fixed seeds and one million samples

Sampled equity must be within 0.2 points of exact enumeration. One million random runouts has a standard error of at most 0.05 points, so the test is stable, and seeds are fixed so it never flakes.

## 2026-12-08 — 6-handed first, 7-handed later (owner request)

Seats are now UTG, HJ, CO, BTN, SB, BB (`config.toml`). Everything else in the action rules is unchanged, and the tree code works for any number of seats, so 7-handed is a one-line config change; its tests stay in `tests/test_tree.py`. Sizes under our rules, with the memory at two 4-byte numbers per hand per action:

| | Decision points | Decision-actions | Memory |
|---|---|---|---|
| 6-handed 30bb with limps | 7,482 | 15,933 | about 2.1 GB |
| 6-handed 30bb without limps | 2,052 | 4,356 | about 0.6 GB |
| 6-handed 100bb without limps | 6,208 | 13,333 | about 1.8 GB |

The earlier 7-handed figures (24,440 with limps at 30bb, and so on) still hold if seats are set back. The owner's 7-handed 5,077 / 17,398 remain unmatched. Limps at 100bb 6-handed would be roughly 6 GB or more, so they may fit; revisit in Phase 4 rather than assume. Public chart comparisons in Phase 2 must use 6-max sources.
