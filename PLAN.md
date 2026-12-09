# PLO Trainer: Phase 0 plan (one page)

4-card Pot-Limit Omaha, 7-handed, preflop first. 30bb first, 100bb later. Study tool, never reads a live game.

## 1. What we reuse

| Source | What it really is | What we take |
|---|---|---|
| `plo-river` worktree (shelved) | **GDScript (Godot), 5-card, heads-up river only.** About 1,400 lines. Not Python, so nothing copies over as code. | Ideas and test cases: the evaluator's "category + five tiebreak ranks" scoring, the vector CFR+ loop, the "exactly two + exactly three" test list. Every place that assumes 5 cards gets rewritten: 10 hand combos become 6, and the range presets and spot builder don't apply. |
| `vp-table.js` | Video Poker trainer, 314 lines | The feedback panel, the mistake list, and the "ignore mistakes under X" slider (`S.tol`). We leave out the leaderboard and everything that talks to the Sim Royale online service. |
| `site.css` | Sim Royale look | Colors (`--good`, `--bad`, felt, line) and card styling. Right and wrong are always also written as words. |
| `facts-news` | Python project with Makefile and pyproject | Layout, `make test`, `DECISIONS.md` style, and the rule that code computes numbers while the model only writes words. We use SQLite, not its Postgres container. |

## 2. The fast part: Python + Numba. Speed test passed.

- Python 3.14.4 on this machine. Numba 0.68.1 installs and runs on it, and sees all 24 cores (Core Ultra 9 285K).
- A quick parallel test ran about 20 billion simple operations per second. No reason to look at the graphics card for the solver.
- Memory: 30 GB RAM, 19 GB free right now, 1.4 TB disk free. The 30bb tree fits in RAM with plenty of room, with or without limps. The 100bb tree fits too. Any limps at 100bb would not, which is why they stay in `LATER.md`.
- Evaluator: precomputed lookup tables (5-card hand rank), then two-from-hand and three-from-board picked out of them. Sampling rather than exact enumeration at the terminal spots: we run many random boards per showdown and let the solver average them.

## 3. The local model

- **Found:** `~/.llama-app/llama` is a llama.cpp program with **no models downloaded**. The model that works today is `qwen3:30b` in Ollama, already running at `127.0.0.1:11434` (the Open WebUI container uses it too). 30.5B parameters, 18.5 GB on disk.
- **What I measured:** it loads onto the 5080 (about 14.7 of 16 GB, so the solver and the model must take turns, as you asked). Warm speed was about **10 tokens (roughly 7 words) per second**, reading prompts at about 100 per second.
- **Problem found:** it writes out its reasoning before the answer even when thinking is switched off in the request. `tools/local.py` will add the "no thinking" instruction in the prompt itself and strip any leftover reasoning. I'll test that in Phase 1.
- **What that means for the overnight "why" job:** at 10 tokens per second a night holds about 300,000 tokens. One sentence per hand per spot over 48 spots will not fit. We write the sentences per **hand type** (for example "double-suited A-A-K-K", "rundown with a flush draw") and only for the spots that matter, and the plain template covers the rest. If it is still too slow, we ask you before downloading a smaller model (roughly 5 GB).
- **No download now.** Nothing is installed or pulled in Phase 0.

## 4. The action rules: I could not reproduce your tree sizes

I built a tree counter (`probes/tree_probe.py`) from the rules as written: fold / call / pot raise, 3.5 then 12 then all-in at 30bb, 60% of stack turns into all-in, at most 2 callers per raise, the count starting fresh after each raise. Raise sizes match your table exactly (3.5, 12, 37.5). The tree counts do not:

| | Your numbers | My reading |
|---|---|---|
| 30bb decision points | 5,077 | 5,504 |
| 30bb decision-actions | 9,613 | 11,481 |
| 100bb decision points | 17,398 | 18,527 |
| 100bb decision-actions | 33,666 | 39,012 |

My tree has 6% to 8% more decision points and 16% to 19% more decision-actions, so some rule of yours prunes more than my reading. I tried: caller cap of 1, 2, 3; cap counted over the whole hand instead of per raise; capped players allowed to fold only. None gives your figures. This does not change the plan (about 1.5 GB at 30bb either way). **Recommendation:** our code defines the rules, I write the exact rule list in `DECISIONS.md`, and the Phase 1 test checks our own count. If you remember what your count assumed, tell me and I'll match it.

## 5. Limps at 30bb, built in from the start

Your last instruction overrides "no limping" for 30bb. 100bb stays no-limp for now.

- Rule I propose: any seat may limp (call the 1bb) when nobody has raised, the small blind may complete, the big blind may check, and anyone after a limp may raise pot. **A limp does not count toward the 2-callers cap.** The cap applies once there is a raise.
- Check against your estimate: with these rules my tree grows to about **51,000 decision-actions, 6.7 GB**. Scaling down by the same 19% gap I saw without limps (51,000 to about 42,700), that matches your 5.6 GB figure. A cap of 2 on limpers gives only 3.6 GB, so your number most likely assumed no cap on limpers.
- Cost: hands are still not grouped. 6.7 GB sits in RAM.
- Poker side: with 30bb stacks and no rake, limps will be rare outside the small blind, but the solver decides, not us.

## 6. The hard part: what a hand is worth on the flop (v0)

Plain showdown equity over random boards, times a **realization factor** per hand type, taken from one small readable table. Rows: in position or out of position, pot size against stacks behind, and how often the hand makes the nuts. At 30bb the stacks behind are about 3.5 pots, so the factors stay close to 1.0 and the error is small. The 100bb table is set separately. The trainer shows "v0 estimate" until Phase 2's check passes. Phase 5 replaces the table with our own flop solves.

## 7. The first steps once you say go (Phase 1)

Repo skeleton with `make test`. Cards and suit merging (16,432 classes). The 4-card evaluator. Equity, with the 20-matchup check. The preflop tree with the rule list from section 4 and the limp rules from section 5. One command shows it all passing.

## Questions (none blocks the plan; my pick is stated)

1. **Rules:** OK that our code defines the action rules and the tree test uses our own count, not 5,077 / 17,398? *My pick: yes.*
2. **Limps:** OK with the rule in section 5 (no cap on limpers, small blind may complete, big blind checks)? *My pick: yes.*
3. **Local model:** keep `qwen3:30b`, write "why" lines per hand type, no download unless it proves too slow? *My pick: yes.*
4. **Mistake allowance:** the trainer's slider runs from 0 to 0.5bb, default 0.05bb. OK? *My pick: yes.*
5. **Config:** `config.toml` in the repo root, drafted. Please confirm it.

---

# Revised plan (owner, 2026-12-09)

The current result is a **preflop-only solver with a heuristic flop value**, not a GTO solution, and must never be described as one. Work now goes in this order; the 30bb preflop game stays as the benchmark throughout. No more billion-deal solves until step 2 is done.

1. **Stabilize the solver.** Benchmark regret matching+ against signed-regret MCCFR; investigate own-reach-weighted average-strategy accumulation; quantify lost updates from multithreading; keep the Kuhn and Leduc regression tests. Ground truth comes from small games where exploitability can be computed exactly, including a three-player game.
2. **Improve validation.** A genuine iterative unilateral best response per seat; the one-step policy improvement is never called exploitability; investigate rarely reached information sets; every seat reported with independent validation deals and confidence intervals; lower bounds and best-response estimates kept clearly apart.
3. **Trustworthy preflop baseline.** Document exactly what is and is not solved.
4. **Plan the postflop solver.** A genuine multiway flop solver with real betting decisions and sampled turn/river runouts, grown in steps.

Trainer requirement for when it resumes: every figure is labelled as one of **solved game theory**, **approximated game theory**, **estimated EV**, or **statistical confidence**. The Phase 3 trainer on `build/phase-3` is parked, not merged.
