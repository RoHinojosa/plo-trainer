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

## 2026-12-08 — Phase 2 solver: external-sampling MCCFR, one kernel for every game

`plo/kernel.py` is the only solver. Each iteration deals every seat a hand plus 4 random boards; then for each seat in turn that seat tries every action while the others each play one action drawn from their current strategy. Regrets are floored at zero (regret matching+); the average strategy is added up at the other seats' nodes. Threads share the tables without locks. Tables are 32-bit floats: one regret and one strategy-sum number per hand class per action (2.1 GB for the 6-handed 30bb tree with limps). Speed about 650,000 deals per second on the 24 cores (each deal walks the tree once per seat).
Kuhn and Leduc run through the same kernel (Leduc's public card is dealt up front, and round-2 spots use a second class array), so the small-game checks test the real code. Not cached by numba: its cache mishandles recursive functions (we saw a crash).

## 2026-12-08 — Flop value v0 (the main risk, stated plainly)

A pot that reaches the flop pays each live seat its share of the pot: raw equity (averaged over 4 random boards per deal) times a realization factor, normalized so the pot is paid out exactly. Pots where nobody can bet any more (an all-in) use raw equity, factor 1. Otherwise the factor comes from `[realization.30]` in `config.toml`: in position vs out of position (in position = the last seat to act after the flop among those still in), and three tiers of "chance of making the nuts". The tier is from `plo/realization.py`: how often a hand class is in the top 1% of possible hands on 400 random boards, split into thirds by number of hands. The effect fades to nothing when stacks left are small against the pot (full strength at 3.5 pots behind, as at 30bb after a single raise). **The table values are guesses**, chosen to look sensible (out of position 0.80 to 1.05, in position 0.95 to 1.15). Everything the solver says about limping, defending, and multiway pots depends on them. Phase 5 replaces them.

## 2026-12-08 — How "error" is measured

No equilibrium guarantee with 3+ players. Reported instead: for each seat, the gain per 100 hands from switching to the action that looked best against the others' average play (chosen on 20M deals, scored on 20M fresh deals), `deviation_gain` in `plo/solver.py`. It is a lower bound on the most the seat could gain. Seed 1 after 816M deals: 1.9 to 3.4 bb/100, standard error 0.12. The unit test checks it reads large for a bad Kuhn strategy and near zero for a solved one.

## 2026-12-08 — Two seeds agree; run length

Seeds 1 and 2 (816M and 970M deals, about 30 minutes each) agree within 0.8 points on every seat for raise and for raise-plus-limp. I stopped there rather than run longer: a further 80 minutes of solving would be over the one-hour rule and the owner has not been asked. More deals would tighten the finer mixing (the 2 to 3 bb/100 above), not the opening ranges.

## 2026-12-08 — Public figures are a loose bracket

Three free pages with percentages; two look like model output, one is coach advice; none is rake-free 30bb exact solver output. Raise-first-in matches the one solver-like source at 30bb (interpolated) within 1 point. Gaps over 5 points (limping, blind defence) are explained, not fixed, in `reports/phase2.md`.

## 2026-12-08 — Local model: log summaries fail the 18-of-20 test, so they are done another way

`qwen3:30b` through Ollama ignores both the "no thinking" request flag and "/no_think": it writes its reasoning into the answer, and a one-line "say hello" took 45 seconds. On the job "summarize a solver log" I stopped after 9 of 20 examples: none gave a short direct answer (all started thinking aloud and ran out of room before the final line), so 18 usable was already out of reach. (The first version of the checker wrongly counted rambling as usable because the rambling contained numbers from the log; the shipped checker now requires a short direct answer.) Decision: no model for log summaries. The solver already prints one line per batch and saves `meta.json`; read those. The other jobs (per-hand "why" lines, leak report) are Phase 3 and will each be tried on 20 examples first; with this model they will likely need a different setup (a smaller model, or another way to switch thinking off), which is a question for the owner then. `tools/local.py` stays as the one doorway, with the number-grounding check.

## 2026-12-08: 80 more minutes of solving, and is it the fastest method?

The owner approved 40 more minutes per seed (70 total each). Result: 2.5B and 2.7B deals, seeds agree within 0.2 points, gain from deviating fell from 1.9-3.4 to at most 0.8 bb/100 (UTG), and the picture moved: limps fell by a third (UTG 11.5 to 7.3), raise-first-in rose 0.5-1.8 points. So the earlier "ranges are stable" claim was too strong; limp frequencies in particular were under-solved.

The owner asked whether this is really the fastest route. No. What we run is the plain version: sampled CFR with an unweighted average of all past strategies, so the poor early play keeps full weight in the answer. Standard faster choices that I have not tried: weight later iterations more (linear or discounted averaging), skip the earliest iterations in the average, and keep the sampling the same. The graphics card is idle (all work is on the processor); moving the walk to it would be a rewrite, not worth it before Phase 3. With 3 or more players no method has a guarantee, so the test is always the measured gain from deviating.

Decision: not changed yet. Proposed: a 10-minute trial of linear averaging on a fresh folder, compared with the current method at the same number of deals by the deviation measure; adopt only if clearly better. Needs the owner's OK to touch the solver.

## 2026-12-08: linear averaging adopted (trial result)

Trial: one fresh 10-minute solve (334M deals, seed 11) that kept both the plain average and a linearly weighted one (batch number as weight) from the same play, so only the averaging differs. Gain from deviating, bb/100 per seat (UTG HJ CO BTN SB BB): plain 6.0 8.5 9.5 8.4 5.3 3.1 (mean 6.8); linear 3.0 4.1 4.2 4.0 3.8 2.5 (mean 3.6). Average gap to the 2.5B-deal solve on opening raise and raise+limp: plain 3.0 points, linear 2.2. About half the gain left at the same number of deals; roughly what the plain average reached at 2.4 times the deals. Cost: one more table in memory and in the saved folder (about 1 GB), no measurable speed loss (about 620,000 deals/s).

Decision: linear is now the default average (`Solver.linear`); the plain one is still kept and can be switched on. Folders solved before this change (`data/trial-s1`, `data/trial-s2`) have no linear table and load as plain; continuing them would start a linear average from the resume point, so for the Phase 3 solve start a fresh folder. Kept on branch `build/linear-averaging`, cut from `build/phase-2`; not merged.

## 2026-12-09: Phase 3 trainer, as built

- **35 spots, not 48.** The brief's 6 + 21 + 21 was for seven seats. With six seats: 5 opening spots (the big blind never opens), 15 facing one open (opener earlier than you), 15 where you opened and a later seat 3-bet with everyone else folded back to you. `plo/spots.py` finds them in the solved tree; a test pins the counts.
- **One command, no new software.** `.venv/bin/python -m plo.trainer` (or `make trainer`) serves one page on this computer using only Python's own web server and SQLite. The page never holds the solution: the server deals a hand, the page shows it, the server judges the answer. So the "export only these spots" step is `plo/export.py`, which writes one file, `data/trainer.npz`, holding only the 35 spots.
- **Where EVs come from.** The solver gives how often each hand takes each action, not what each action is worth. `plo/export.py` pools the two solved seeds (about 5.2 billion deals), then for each seat tries every action on random deals while everyone else plays the pooled average, and averages what each action won, per hand and spot. Paired on the same deals, so the difference between two actions is much less noisy than either number.
- **Noise, stated.** The sampling is done in two independent halves; how far they disagree gives each spot an error figure (`ev_se`), shown on the page. A test run with 9.6 million deals per seat gave errors of about 0.2 bb in opening spots and 0.7 to 1.4 bb in deeper spots, falling with the square root of the deals. The full export uses 450 million per seat. Deep spots will still be rough; the page says so rather than hiding it.
- **What counts as correct.** The answer is within the owner's allowance (default 0.05 bb, slider 0 to 0.5) of the best action's EV, **or** the solution itself plays that action at least 10% of the time. A hand with fewer than 30 deals behind it is not priced in bb and is judged by frequency only. These rules are my choice; the 10% one exists because EV noise is larger than the allowance in the deeper spots.
- **Hands dealt.** Hands in "you opened and got 3-bet" spots are drawn in proportion to how often the solution raises them first in; other spots draw every hand by how many ways it can be dealt. Suits are shuffled for display, which does not change the hand.
- **"More of what I get wrong".** Spots are drawn more often the more EV you gave up there (up to five times the weight), and 30% of the time a hand you missed in that spot comes back.
- **History.** `data/history.sqlite`, table `answers`: time, stack depth, spot, hand shown, hand class, choice, EV lost, correct, allowance used. Back this file up; it is the only copy and `data/` is outside git.
- **Words on the page come from templates, not the language model.** The one-line why is a hand description worked out by code (suits, pairs, connection, ace-suited) plus the solution's mix and the EV given up. The weekly leak list is the top spots by EV given up in the last 7 days, from SQL. The model is not used because the same `qwen3:30b` setup failed a much simpler job (0 of 9 usable), so I did not spend time on a 20-example trial for these two jobs. Left as an open item: pick a model setup the owner is happy to download.

## 2026-12-09: solver audit and a correction

The owner asked nine implementation questions; answers are in `reports/solver_audit.md`. Two things changed in our understanding:
- The deviation measure depends strongly on its training budget. "At most 0.83 bb/100" (20M training deals) was an understatement; with 40M it is 1.3 to 2.1 per seat, and CO is 3.7 with 80M. It is one policy-improvement step, a lower bound, not a best response.
- Choices that are untested on the six-max tree: regret matching+ (flooring every sampled update) instead of signed regrets, and simple visit-weighted averaging.
Spot titles on the page are now plain words ("You are CO, UTG raised"); stored spot keys are unchanged.

## 2026-12-09: priorities changed by the owner

See PLAN.md, "Revised plan". The trainer (Phase 3) is parked on `build/phase-3`. Stabilization work happens on `build/stabilize-solver`, cut from it. The words "GTO" and "equilibrium" are not used for current results; the model is preflop-only with a heuristic flop value.

## 2026-12-09: step 1 results (stabilization)

Full write-up: `reports/stabilization.md`. In exact small-game tests (two- and three-player Kuhn, Leduc), signed regrets with the plain visit-weighted average are 2.5 to 3 times less exploitable than our regret matching+. Own-reach-weighted averaging (importance-weighted) brings nothing with RM+ and is unstable with signed regrets: we keep visit-weighted averaging. Linear averaging helps only with RM+. Lost updates: harmful only on tiny tables; none detected on the 30bb tree. Proposed default: signed regrets + plain average, held until the step 2 best-response check can confirm it on the 30bb tree.

## 2026-12-09: step 2 results (best-response validation)

Full write-up: `reports/validation.md`. The best response works backwards over each seat's own information sets, with importance-weighted oversampling of rare spots. It switches away from the strategy only on gains that clear two standard errors, and its primary figure is the held-out gain on fresh deals: a lower bound, with a 95% interval. It matches exact best responses and NashConv in two- and three-player Kuhn and Leduc, and it finds planted leaks, including one in a branch entered 1% of the time.

On the 30bb tree, at equal budgets (300M deals, three seeds, identical validation), the sum of held-out gains over the six seats is: signed regret with plain average 5.6 bb/100; RM+ with linear average (current default) 30.6; RM+ with plain average 49.2. The production solution (RM+, plain, 2.5 billion deals) is 12.4. Coverage is weakest at the last decision in a hand and for the big blind (52% priced with signed regret). Rare branches show no hidden profit; switches there cost about 0.03 bb/100 per seat, from passing the two-standard-error bar by luck.

Recommendation: signed regrets with the plain average become the default; RM+ stays as an option. **Not changed until the owner decides.**

## 2026-12-09: signed regret is the production default; Baseline v1

The owner approved the switch. `plo.solve` now defaults to signed cumulative regret with the plain visit-weighted average (`--regret signed --average plain`). RM+ and the linear average stay available (`--regret plus`, `--average linear`). Each solve records its source commit, command, seeds, rule, versions and host in `meta.json`. `--keep-every` keeps full checkpoint copies.

**Six-max PLO4 Preflop Baseline v1** (`data/baseline-v1`, report `reports/baseline_v1.md`): 1.80 billion deals in 45 minutes from commit a365998 (recorded as 96c0eba before the email rewrite below), seed 1001. Held-out best-response gain summed over six seats: 1.76 ± 0.16 bb/100 at 120M training deals (0.70 ± 0.23 at the Step 2 budget), against 22.33 ± 0.33 for the RM+ solution `trial-s1` at the same settings. These are lower bounds that rise with the validation budget. BB coverage 67–82%, BB last decisions 0–4% priced. Limps still drifting down slowly at the end. `trial-s1` is kept unchanged as the comparison baseline (checksums verified). Not a full PLO4 solution: heuristic flop value and restricted betting remain.

## 2026-12-10: published on GitHub, history rewritten

The owner asked for a public GitHub copy of the whole project. Every commit carried the owner's Gmail address. At the owner's choice, the history of all branches was rewritten to GitHub's private address (`93354730+RoHinojosa@users.noreply.github.com`), and the repo now commits with that address. Every commit ID changed; no file did. Baseline v1 was built from `96c0eba`, now `a365998`, with the same file tree `8903f7bc`. The old history is in `data/history-before-email-rewrite.bundle`, with the old branch tips in `data/history-before-email-rewrite.refs` and old commit-to-tree pairs in `data/history-before-email-rewrite.trees`. Solutions and logs (`data/`, `logs/`) are not in git and were not published.

## 2026-12-10: sharper check, float64 averages, guards (steps 1–3 after the external review)

Full write-up: `reports/check_v2.md`, branch `build/check-v2`. The owner approved steps 1–3 only; the flop value v0.1 (steadier hand tiers) and the DCFR experiment are not approved.

- **Check v2 is the validation method from now on:** fresh training deals per height of the backward pass, shared random draws between the strategy and the counter-strategy on held-out deals, and a bar of 3 standard errors (instead of 2) before switching to an action the strategy plays under 5% of the time. Baseline v1 re-checked, solution unchanged: held-out gain over six seats **1.85 ± 0.03 bb/100** (old check 1.76 ± 0.16), in-sample 1.90 (old 3.78), rare-branch part within ±0.002 per seat. Coverage unchanged.
- **Both running averages are float64;** regret stays float32. About 1% slower. Older float32 folders load.
- **Guards:** non-zero ante or rake is refused; a tree where players reach the flop with unequal money in is refused; the hand-tier file is `data/nut_tiers-400boards-top0.01-seed2026.npy` (same contents as before) and each solve records its checksum.

## 2026-12-11: flop value v0.1 (smooth factor) and Baseline v2

The owner approved step 4 with a change: since new tiers already change the game and need a new baseline, replace the three-step table with a smooth function of nut frequency or percentile, so the baseline does not have to break a second time. Full write-up: `reports/baseline_v2.md`, branch `build/smooth-flop-value`.

- **Factor by nut percentile**, a straight line between four values at percentile 0, 1/3, 2/3, 1: out of position 0.76 / 0.84 / 0.96 / 1.14, in position 0.90 / 1.00 / 1.10 / 1.20. Each third of hands averages exactly the old table, so the guess is unchanged on average. Percentile rather than raw frequency, because the old table was defined by thirds of hands and this keeps it as the anchor. Hand ranking from 100,000 boards (5 minutes once): a different seed moves a hand's factor by 0.004 on average and 0.027 at most, against whole steps of 0.10–0.25 for 41% of hands under the old tiers.
- **Each solution folder keeps the factors it was solved with** (`flop_factor.npy`, version and checksum in `meta.json`); older folders load as v0. Three values per row in `config.toml` means v0, four means v0.1.
- **Six-max PLO4 Preflop Baseline v2** (`data/baseline-v2`): 1.80 billion deals in 46 minutes, seed 1002, commit 8fb79b2. Held-out gain over six seats with the sharper check: 1.82 ± 0.03 bb/100 (Baseline v1: 1.85 ± 0.03). First-in frequencies within 0.3 points for UTG to CO; SB limps 42.4% to 38.5%; the weakest hands are played less. Coverage unchanged (BB 82%, BB last decision 3%). Part of the strategy differences may be seed noise: no second signed-regret seed has been run.
- The 100bb-with-limps memory figure in `reports/check_v2.md` was wrong (26 GB counted regret as float64). Corrected to 21.4 GB, or 12.9 GB without the linear average, at the owner's note.

## 2026-12-11: flop value frozen at v0.1; next is the postflop solver

The owner froze `plo/realization.py` at v0.1 (Baseline v2) permanently. No more tuning of the flop formula, no second seed of v0.1, no more preflop-only baselines. The goal is a 30bb six-max PLO4 solver where postflop values come from solved betting. Baseline v2 stays as the comparison point.

Step 5 (Discounted CFR) so far, branch `build/dcfr`: `--regret dcfr` added (regrets discounted between batches, batch t of the average weighted by t^gamma). On Kuhn and Leduc under sampling it is worse than signed regret with the plain average: NashConv 0.0022 / 0.0041 / 0.0141 (DCFR 1.5 / 0 / 2) against 0.0008 / 0.0027 / 0.0108, and it gets worse with smaller batches (`reports/bench_dcfr.json`). The 30bb comparison at 300M deals (three seeds) is still running.

Postflop architecture proposed in `POSTFLOP_PLAN.md`, waiting for the owner's approval: one game with preflop and postflop solved together by signed-regret sampling; per-street hand groups; 121 kept flop lines (75% of deals); milestones starting with an exact heads-up flop subgame.

## 2026-12-11: postflop plan approved; M1 started

The owner approved `POSTFLOP_PLAN.md`: one game with preflop and postflop solved together; heads-up menu ½ pot and pot with at most 2 raises per street; **3-way pot only with at most 2 raises per street** (changed from 3, since 3-way is most of the postflop tree); 4-way and more checked down in v1; signed-regret sampling for the full game and DCFR only in the M1 exact reference solver. For M2: the turn hand-group table must fit fully in memory (B ≤ 256 in one byte) or be computed during play; a disk-backed table would thrash under random boards, and B = 1,024 needs 2 bytes per entry.

## 2026-12-11: M1 results; memory rule for long jobs

M1 (`reports/m1_subgame.md`): the exact heads-up flop subgame (BTN vs BB, SPR 3.5, three flops, about 1,950 hands per range, 42 boards) is solved to under 0.1% of the pot by full-width DCFR. The sampled engine (signed regret) approaches it: 3.6–3.9% of the pot after 300M deals; DCFR in the sampled engine is worse (7.6–8.1%). Our sampled best-response check never overstates (6 of 6 held-out figures equal the exact gain of the policy found) but finds only 9–21% of the exact best-response gain at this level of card detail. Read every earlier lower bound with that in mind.

Long or memory-heavy jobs run one at a time, each in its own `systemd-run --user` unit with a memory cap. On 2026-12-11 two jobs together (about 27 GB) ran the 30 GB machine out of memory, and the out-of-memory kill stopped the Claude app with them.

## 2026-12-11: DCFR not adopted for the sampled engine

30bb preflop game, 300M deals, three seeds per rule (`reports/dcfr_30bb.md`): held-out gain summed over seats 5.80 ± 0.05 bb/100 with signed regret against 8.46 ± 0.07 with DCFR 1.5 / 0 / 2; UTG still limps 13.0% with DCFR against 11.0%. DCFR leads early and is overtaken by about 100M deals, as on Kuhn, Leduc and the M1 subgame. Signed regret with the plain average stays the production rule; DCFR stays only in the exact reference solver.

## 2026-12-12: M2 results (hand groups)

`reports/m2_groups.md`. On the three M1 games, a counter-strategy that sees every hand wins 3.5–7.7% of the pot against strategies with 256 groups per street, 2.6–6.1% with 1,024 (exact, small game). River groups by strength alone stop at about 100: a river board has only 74–104 distinct showdown strengths. The river is the largest single source of loss (up to 4.7% of the pot alone, monotone flop). Splitting the river's 256 groups into 64 strength × 4 blocker levels (share of the opponent's top 5% of two-card holdings our cards remove) halves the monotone river's loss and brings the totals to 3.3 / 5.3 / 5.6%. The cheap river strength that the full solve can compute during play costs no more than the exact ranking. Turn table at B ≤ 256: 3.2 GB (16,432 four-card boards × 194,580 hands), not 4.4. Recommendation, for the owner: B = 256 per street with the blocker river; next, the river measure's speed during play (68 µs per board) is the main risk for M3.

## 2026-12-12: hand groups fixed; DCFR closed

The owner approved B = 256 per street, with the river as 64 strength levels × 4 blocker levels. Build the flop table first (about 1 hour), then the turn table (3–4 hours), one at a time, then move into M3. For the river's speed in M3: compute a deal's river group only when a walk actually reaches a river decision, and keep it for that deal across both players' walks, before any heavier optimization. DCFR is closed: nothing more is run on it.

## 2026-12-12: M3 results; hand groups need board memory

`reports/m3_line.md`. The heads-up line over every flop runs at 205,000 deals/s (estimated 15,000–40,000) in 7.3 GB. The river group is needed on almost every deal, so computing it only when needed saves nothing on this line; it is computed once per deal for both players. Group numbers now mean the same on every board (second pass over the tables, `plo.tables --shared`); before that fix a group's strategy was shared by unrelated hands on different boards.

The line settles within its own grouped game (sampled check 0.20 bb/100 per seat, lower bound), but played in the M1 games the exact counter-strategy wins 45 / 52 / 63% of the pot at 300M deals, a little worse than at 20M deals. The strategy depends only on the betting and the current street's group, not on the board. On one flop, the exact solver held to the same rule already loses 14–19% of the pot, against 5–7% when each turn and river card keeps its own strategy. M2's figures (3.3–5.6%) gave every board its own strategy and so measured only part of the cost of grouping. No sign of an engine bug (group lookups agree; tables reproduce M2 per card); the engine has not yet been run inside the M1 games to rule one out completely.

Proposed to the owner, not yet decided: M3b, board memory. A flop strategy per exact flop (0.2 GB on this line, with each flop's own 256 groups), turn and river per board texture class chosen by measurement in the exact harness, an engine-in-M1 check, then this line again.

## 2026-12-12: M3b approved; results

The owner approved M3b: the engine-in-M1 bug check first, then exact-harness texture measurements. A scaling constraint: flop memory per exact flop costs about 32.5 GB in the full 121-line game (6,023 flop actions, 12 bytes a cell), more than the 20 GB free, and would starve rare lines of visits. So a scalable option (64–128 flop textures, or a weighted subset of 74–184 flops) is measured beside it.

Results (`reports/m3b.md`):

- **No engine bug.** Inside the M1 games the engine matches the exact solver under the same grouping: 18.5 / 16.0 / 14.1% against 19.3 / 16.8 / 14.2% tied, and 4.9 / 6.7 / 7.4% against 4.8 / 6.6 / 7.2% per card.
- **Turn and river.** Most of the loss within a flop is on the river. The best affordable memory is 16 turn textures with the river remembering the hand's own turn strength (16 levels): 10.9 / 9.3 / 9.6% in the exact harness, 6.6 GB in the full game.
- **Flop.**
  - 128 textures: 38.1 / 42.6 / 33.3%. 64 textures: 39.8 / 41.2 / 36.4%.
  - Exact flops: 38.6 / 45.2 / 39.4%, no better at 32.5 GB.
  - Subsets do worse than textures of the same size: 74 flops 44.2 / 46.7 / 38.8%, 184 flops 39.0 / 44.0 / 41.0%.
- **Yardstick.** These line scores include about 14–18 points from scoring a full-deck strategy in a game with 7 turn cards.

Proposed to the owner, not yet decided: 64 (or 128) flop textures, 16 turn textures and the hand-strength river for M5, at 7.8 (9.0) GB; and a larger yardstick (20-card runout deck) before further tuning.

## 2026-12-12: 20-card yardstick; 128 flop textures

The owner approved the 20-card yardstick with a tight scope: score only the saved 64-texture, 128-texture and single-flop lines (no new solves, no exact solve on the larger game unless very fast), delete the saved `data/m3b-*` solves afterwards, then stop for review before M4 (3-way).

The yardstick: the M1 flops with a 20-card runout deck (380 boards). Hands may hold runout cards, and the exact scorer weights each board by its chance given both hands. It was checked against a brute-force walk and against the 7-card scorer.

Results, exact best response, share of the pot (K♠7♦2♣ / J♥T♥8♣ / 9♠6♠3♠):

| Line | Loss |
|---|---|
| 64 textures | 30.9 / 31.1 / 41.4 |
| 128 textures | 28.6 / 31.6 / 34.5 |
| That flop only | 17.9 / 16.9 / 19.4 |

The 7-card games had overstated the loss by 5–11 points. **M5 uses 128 flop textures, 16 turn textures, and on the river the hand's own turn strength in 16 levels: 9.0 GB of strategy in the full game.** The exact solve on the 20-card game was skipped (about an hour per flop). The nine saved line solves (4.2 GB) were deleted.

## 2026-12-12: board memory locked; M4 results

The owner locked the board memory for M5: 128 flop textures, 16 turn textures, 16 turn-strength river levels. M4 was approved (BTN open, SB and BB call, pot 10.5, SPR 2.5, pot-only menu, at most 2 raises per street). Memory note from the owner: the full M5 solve will sit near 15.7 GB (9.0 postflop, 3.1 preflop, 3.6 group tables), which is fine for solving; M6 validation must stay within the 20 GB free, for example one seat at a time.

M4 results (`reports/m4_three_way.md`):

- **Exact three-player check.** Kuhn cards (13-card deck) on the real 3-way postflop tree: the seats' exact best responses win 1.42 / 0.54 / 0.41% of the pot together at 1M / 10M / 100M deals. Our sampled check stays below the exact gain for every seat.
- **The 3-way line at scale.** 206,000 deals a second, 7.3 GB peak, 0.38 GB of strategy. Per-seat check at 300M deals: SB 1.01, BB 1.04, BTN 0.81 bb/100 (lower bounds).
- **Not measured.** No exact score for the 3-way line on real ranges: an exact three-player scorer grows with the cube of the hand count.
- **For M5 (estimate).** The line comes up on 2.1% of deals (heads-up BTN vs BB 7.0%). Matching this test's 300M deals for it would take about 14 billion deals in the full game, about 20 hours at 200,000 deals a second.

## 2026-12-13: M5 plan proposed (waiting for the owner)

The owner asked for the M5 plan after M4. `reports/m5_plan.md`, measured with `tools/m5_budget.py` (`reports/m5_budget.json`).
- Walking Baseline v2's strategy over 2M deals: 112 kept lines (56 heads-up, 56 three-way) hold 75.2% of deals. The other 857 lines hold 1.2%.
- The kept trees have 4,402 / 15,760 / 35,494 postflop actions. The plan's 141,097 was counted before 3-way pots were capped at 2 raises.
- Memory with the locked board memory: postflop 4.25 GB, preflop 3.14, group tables 3.4. About 10.8 GB for the solve, against 15.7 assumed.
- Speed, from each tree timed in the line solver: 17.6 µs of postflop walks plus 1.45 µs of preflop per deal, about 52,000 deals/s. Estimated 35,000–50,000 in the real game.
- Rare lines get few visits (under 0.4% of deals per seat after line 38), so equal training per line is out of reach (500 billion deals). The trial measures each seat's best response over the whole game instead. A per-line warm start is held in reserve.

Proposed for the owner's decision:
1. The 1.2% of pots outside the kept lines, including 4-way and larger, keep Baseline v2's frozen flop value. This replaces the nearest-line mapping and the 4-way check-down.
2. The second (batch-weighted) average is dropped from the full solve, saving 4.9 GB.


## 2026-12-13: M5 plan approved

The owner approved the M5 plan as proposed ("Approve as proposed"), with both decisions:
1. The pots outside the 112 kept lines (1.2% of deals), including 4-way and larger, keep Baseline v2's frozen flop value, flagged as least trusted.
2. The second (batch-weighted) average is dropped from the full solve.

Steps A (build and test) and B (20M-deal full-size run) go ahead. The 300M-deal trial (step C, estimated 1.7–2.4 h) is asked first.

## 2026-12-13: M5 steps A and B

- The joint game is built (`plo/joint.py`, street-sized tables in `plo/flat.py`, game 5 in the kernel). A seat that folded before a postflop node skips it (its result is fixed). The postflop average is therefore built from the walks of seats still in the hand: the same kind of sampled average as before, now applied to postflop nodes only. Preflop nodes are walked exactly as before.
- 20M-deal run: 11.0 GB peak; 135,000 deals/s from a cold start (not yet representative: untrained preflop play rarely reaches the big lines).
- The best-response check keeps only the hero's own tables. For trees with street-sized nodes its coverage summary works node by node, with a binned median sample size (within 12%). The largest seat's check peaks at 11.1 GB.


## 2026-12-13: M5 step C approved

The owner approved step C: the 300M-deal trial with checkpoints every 50M, the six-seat best-response check, and the comparison against Baseline v2 at 302M and 1.8B deals, in a 17 GB memory-capped unit. The owner approved deleting `data/m5-smoke` (6.9 GB, the 20M-deal run); deleted.

## 2026-12-13: M5 trial results (waiting for the owner)

`reports/m5_trial.md`. 300M deals in 41 minutes (114,000–130,000 deals/s, 3 times the estimate; 11.0 GB). Held-out best response per seat 0.44–1.55 bb/100, sum 5.60 (lower bound; BB only 52% of decisions priced).

Against Baseline v2 at the same deal count (302M checkpoint):
- BB calls 25–28% of opens against 59–64%.
- First-in limps 13–20% against 7–11% (SB aside).
- Pots outside the kept lines (frozen flop value) take 6.0% of deals against 4.0%. The plan's warning line was 3%.

The trial cannot separate young, uneven postflop training from the frozen value drawing play.

Proposed: continue the same run to 1B deals (about 1.7 h), compare at 600M and 1B, check at 1B. Go on to a 2B-deal full solve only if the limps, the pots outside the kept lines and BB defence move back toward Baseline v2's path.


## 2026-12-13: M5 trial continued to 1B deals; check held; flop values measured

The owner approved continuing `data/m5-trial` to 1B deals with comparisons at 600M and 1B. The six-seat check was held until the comparison was read, with this bar for going on to the check and the 2B run: pots outside the kept lines under 3%, limps falling, BB defence recovering. At 1B none was met (3.8%, BTN limp unchanged at 20%, BB calls 31% of BTN opens against Baseline v2's 66%), so the check was not run (`reports/m5_trial.md`, section 6).

The owner then approved measuring real postflop play against the v0.1 formula, the BTN's limp and raise values, and the BB's training counts (`reports/m5_flopev.md`). Real play pays the out-of-position preflop caller 7–20 points of equity less than the formula. The BTN's limp/raise mix is in balance with its own values. So Baseline v2 is not the target for BB defence and limping. Open: whether the BB's limped-pot play, trained at a quarter of the limper's rate, is still weak. Waiting for the owner.

## 2026-12-13: Baseline v2 is not the target for BB defence or limping; BB check at 1B

The owner agreed that Baseline v2 is no longer the target for BB defence or limping, since its formula overpaid the out-of-position caller. The 2B solve is to be judged by the six-seat best-response check and stability between checkpoints, once the BB is shown not to leak heavily in limped pots. The owner approved option 3: the BB's best response at 1B with the limped-pot gain measured on its own. The result is 0.02 ± 0.05 bb/100 for the whole game and 0.018 ± 0.017 for limped pots alone (held out, lower bounds), so no heavy leak is visible (`reports/m5_flopev.md`, section 5). Waiting for the owner's go-ahead for the 2B run.

## 2026-12-13: M6, Postflop Baseline v1 at 2B deals (waiting for the owner)

The owner approved continuing `data/m5-trial` to 2B deals under the 17 GB cap with regular checkpoints, then the six-seat best-response check, then the Postflop Baseline v1 report. Full copies of the tables were kept at 1.0, 1.1, 1.3, 1.5, 1.8 and 2.0B deals (41 GB; `tools/m5.py solve --keep-every`). Results (`reports/postflop_baseline_v1.md`):
- six-seat held-out gain 0.50 ± 0.10 bb/100 summed, down from 5.60 at 300M (lower bound; UTG to CO still clearly above zero; BB 59% priced);
- the average strategy moved 5.5 points over the last billion deals (`tools/m6_stability.py`), about 1.5 times Preflop Baseline v2's preflop movement over the same doubling, so the solution has not settled;
- limps stay (BTN 20.7%, UTG 8.3%), the BB calls 27–33% of opens, and 3.4% of deals still use the frozen flop formula.

## 2026-12-14: Postflop Baseline v1 is the 4B-deal solution

The owner skipped a second seed and postflop trees for the 3.3% of pots outside the kept lines, and approved continuing `data/m5-trial` to 4B deals with the six-seat recheck, under the 17 GB cap. The 4B solution, once checked, is the final 30bb Postflop Baseline v1, to be exported to the trainer. The owner allowed pruning the kept copies to 2B and 4B only; the intermediate copies were measured first, then deleted.

Results at 4B (`reports/postflop_baseline_v1.md`):
- six-seat held-out gain 0.07 ± 0.09 bb/100 summed (lower bound; UTG 0.10 ± 0.03 the only seat above zero; BB 59% priced);
- the average moved 4.7 points from 2B to 4B, against 5.5 from 1B to 2B;
- the SB's limp/raise split and the BB's calls are still trending by 1–2 points; open-raises and the BTN's limps are settled.

The baseline's tables are kept unchanged in `data/m5-trial/checkpoints/0003999974400`. Export to the trainer is the next step, waiting for the owner's review.

## 2026-12-14: M7, Postflop Baseline v1 in the trainer

The owner approved the plan (`reports/trainer_export_plan.md`) with all four of the proposed picks:
1. the value pass uses 100M deals per seat (about 2 h);
2. four limped-pot preflop spots are added: the BB facing the SB's limp, and facing one limper from the CO, the BTN and the SB;
3. postflop drills are dealt as often as they come up in play, with rare spots capped so they still appear;
4. the trainer opens with Postflop Baseline v1 by default; Baseline v2 stays selectable.

Steps E1–E4 go on `build/trainer-postflop`. The E5 export run waits for the owner's OK.

## 2026-12-14: M7 export run at 300M deals per seat

After the dry runs showed that weighting each sample by the hero's own reach prices fewer drills than the plan counted (about 73% at 100M deals per seat, river 55%), the owner chose 300M deals per seat for the export run (about 3 h, about 90% of drills priced, projected).

## 2026-12-15: M7, whole hands in the trainer

The owner asked to play a hand on past its first decision, from the flop to the turn, the river and the showdown, with values at every step. The owner chose option 1, keeping whole hands in the export, over live play, and approved a new 300M-deal value pass. The first export had kept values only for its picked drills.

- **The format.** Hands are kept as they come up in play: each seat's first postflop decision, in proportion to how often it comes up, with at least one hand per first spot. Every answer except folding is followed to the end of the hand, and every decision on the way is priced.
- **A bug and its guard.** The first full run replayed most hands with cards that had not reached the spot, so its file was not used. The export now refuses to write a file whose replayed hands differ from the sampled ones.
- **Resuming after a kill.** The second run was killed by the machine running out of memory at 2 h 40 min. The value pass now saves after every seat's pass and resumes. The other projects' shepherds hold heavy jobs during a long export.
- **Carrying on without stopping.** After approving the re-run, the owner said to carry on without asking at each step. The whole-hand file, `data/trainer-postflop-v1-hands.npz`, became the trainer's default (`make trainer`). The first file stays selectable (`make trainer-drills`).

## 2026-12-22: M7 merged; the project pauses

The owner had the trainer pull request (#1, M1–M7) merged into `main` and put the project on pause. The owner will play hands in the trainer first. The next phase starts only when the owner asks, with feedback from playing. While the project is paused, it runs no heavy jobs, so the limit-solvers project can use the machine for the HORSE games.
