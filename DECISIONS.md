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
