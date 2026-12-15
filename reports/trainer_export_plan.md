# Plan: Postflop Baseline v1 in the trainer (M7, proposed 2026-12-14)

The trainer today drills 35 preflop spots from Preflop Baseline v2, whose flop values are a formula. This phase brings in the final 30bb Postflop Baseline v1 (`data/m5-trial/checkpoints/0003999974400`, `reports/postflop_baseline_v1.md`). Two things change:

1. **Preflop drills are re-priced.** Frequencies come from the 4B-deal solution. Values in bb now include real flop, turn and river play for every kept pot (62.9% of deals). Only the 3.3% of deals in pots outside the kept lines are still valued by the old formula, and are flagged.
2. **Postflop drills are new.** Flop, turn and river decisions in the kept pots, dealt as they come up in play: your four cards, the board, the betting so far, the pot and the stack behind. You pick an action and get the same verdict as preflop: how often the solution plays each action, and what each is worth in bb.

Nothing is run until you approve this plan. The value pass in step E5 runs for over an hour, so it is asked again before it starts.

## How it works

**The trainer never reads the 7 GB solution.** One export step, run once on this computer, writes a single file of about 30 MB (estimate) that the trainer loads. The old Baseline v2 file still loads, so the two can be compared.

**Step 1: values per action (estimated EV).** This is the same method as today's export, run on the full game. For each seat in turn, the hero tries every action at each of its decisions while everyone else plays the 4B solution. What each action won is averaged per hand. Preflop, "per hand" means the 16,432 hand classes, as now. After the flop it means the hand group and board class the solution itself sees (256 groups × 128 flop textures, and so on). The deals are run in two halves; how far the halves disagree gives each spot's noise figure (statistical confidence), as now.

**Step 2: a pool of postflop drills.** Deal about 2 million hands with everyone playing the solution. Every flop, turn and river decision in a kept pot is a candidate drill. For each one, record:
- the seat and the pot it is in (for example "BTN raised, BB called");
- the betting so far on every street;
- the board and the hero's four cards;
- which hand group and board class the solution sees there.

Keep about 300,000 of these drills. Because they come from real play, common pots (BB against the BTN, SB against BB) come up most often and hand ranges are right without extra work. Rare spots are capped so they do not vanish entirely; each drill keeps its natural weight for the statistics. Before showing a drill, the trainer swaps the suits of the hand and board together, which changes nothing for the solution.

**What a postflop spot is, for your history and the weekly leak report.** The pot, the street and the betting so far form one spot, for example "BTN raise, BB call · flop · BB checks, BTN bets half pot · BB to act". That is about 25,000 spots, too many to rank one by one. The leak report also totals them by family: pot type × street × whether you face a bet.

## How many drills can show a value in bb

A value is shown only if at least 30 deals stand behind it, as now. The share of decisions, weighted by how often they come up, that clear that bar depends on how many deals the value pass uses. These shares are estimated from how often the 4B solve visited each hand group (statistical confidence, approximate):

| Deals per seat in the value pass | Time (estimate) | Preflop | Flop | Turn | River |
|---|---|---|---|---|---|
| 50M | about 1 h | 91% | 70% | 86% | 79% |
| **100M (recommended)** | **about 2 h** | **94%** | **81%** | **92%** | **87%** |
| 300M | about 5 h | 97% | 92% | 97% | 95% |

Time assumes the speed of the 4B solve (about 110,000 deals/s). A short run measures it before the full pass. Memory is estimated at 12–13 GB, run under the 17 GB cap. Drills that fall short still show the solution's frequencies, with "too few samples to price this hand in bb", as today.

## Labels in the trainer

The labels follow the report's rules:

- **How often the solution plays an action: approximated game theory.** After the flop the frequencies belong to the hand's group on that kind of board, not to the exact cards. Each postflop drill says so in one line, for example: "The solution answers for hands like yours on boards like this."
- **Values in bb: estimated EV,** with the spot's noise figure (statistical confidence). Pots outside the kept lines: "valued by the flop formula v0.1, least trusted".
- **Least trusted, flagged on the drill:**
  - the BB's spots;
  - every seat's last decision in a hand;
  - the SB's limp/raise split and the BB's calls (still trending 1–2 points);
  - UTG preflop (the only seat the check still exploits).
- **The bet menu is the solution's.** Heads-up you can bet half pot or pot; three-way only pot, with at most 2 raises per street. The drill offers only those sizes, and the page says so.
- **Mistake rule unchanged.** An action the solution plays at least 10% of the time is never marked wrong. Otherwise it is wrong if it gives up more than your allowance in bb.
- **The page names its source:** "Postflop Baseline v1, 4.0B solved deals". The "flop values are a guess" note goes.

## Steps (each ends with tests passing)

| Step | What | Done when |
|---|---|---|
| E1 | New branch `build/trainer-postflop` from `build/dcfr`, worktree `~/IdeaProjects/worktrees/plo-trainer/trainer-postflop`. Bring in the one trainer commit not yet on `build/dcfr` (your four labels, the solution's name, least-trusted flags). | Full test suite passes |
| E2 | Export the preflop spots from the full game: frequencies from the 4B tables, values from the full game. | On a small test game the exported values match the exact ones within noise; the 35 spots export |
| E3 | Postflop drill pool and values per hand group and board class, in the same file. The file's format version goes up; old files still load. | On a small test game, the drills' frequencies and values match the tables they come from |
| E4 | Trainer page and server for postflop drills: board, betting so far, pot, stack behind, actions; spot and family statistics; labels and flags as above. | Trainer tests pass; a dry run on a short export works in the browser |
| E5 | **Run the export** (100M deals per seat, about 2 h, **asked before it starts**). Check 20 drills by hand against the tables, the noise figures, and the file size. Then report and stop for your review. | Report written, every figure labelled |

## Your decisions

1. **Value pass:** 100M deals per seat (about 2 h). *My pick.* Or 300M (about 5 h) for more flop drills priced in bb.
2. **Limped-pot preflop spots:** today's 35 spots are all "folded to you" or "you opened". The SB now limps 44% of the time, so "BB facing the SB's limp" is one of the most common spots in the game. Add it, plus "facing one limper" from CO, BTN and SB? *My pick: yes*, 4 more preflop spots.
3. **Postflop drill mix:** dealt as often as they come up in play, with rare spots capped so they still appear. *My pick.* The alternative is even shares per pot type, which over-drills rare pots.
4. **Which solution the trainer opens with:** Postflop Baseline v1 by default, Baseline v2 still selectable. *My pick.*

## Not in this phase

- Drills in pots outside the kept lines (3.3% of deals) or in 4-way pots.
- Hand-by-hand play from preflop to river in one drill.
- Any new solving.
- Pushing anything: the branch stays local until you ask.

## Update 2026-12-14: steps E1–E4 done, E5 waiting for the owner's OK

The owner approved the plan with all four picks (DECISIONS.md). Work is on `build/trainer-postflop` (worktree `~/IdeaProjects/worktrees/plo-trainer/trainer-postflop`), not pushed.

**What was built:**
- **E1.** Branch cut from `build/dcfr`, with the trainer commit from `build/trainer-v2` merged in.
- **E2.** Preflop spots exported from the full game (`plo/export.py`, `build_full`), now 39 spots with the four limped-pot spots: HJ>CO, CO>BTN, BTN>SB, SB>BB, "the seat just before you limped and the rest folded".
- **E3.** Drills and values (`plo/drills.py`):
  - The drills are dealt with every seat playing the solution, and kept in proportion to how often each spot comes up, with at least one drill per spot.
  - Values come from one pass in two halves. Each sample is weighted by how often the hero really gets there: after the flop a hand group holds many preflop hands, and the weight keeps hands that would never be there out of the value. Below an action the hero never takes, its play is sampled instead of tried in full: the value stays unbiased and the pass runs about 170,000 deals/s.
  - Checked against exact values on a small three-player game with every pot played to the river (`tests/test_drills.py`).
- **E4.** The trainer deals flop, turn and river drills (`plo/trainer.py`, `plo/trainer.html`):
  - each drill shows the board, the betting so far, the pot, the call and the stack behind, plus the line "the solution answers for hands like yours on boards like this";
  - new practice choices: facing a limp, postflop, flop, turn, river; "All spots" deals postflop half the time;
  - the history records which solution judged each answer, and the history and leak lists add up postflop spots by family;
  - `make trainer` opens Postflop Baseline v1; `make trainer-v2` opens Baseline v2.
- **The export command:** `tools/m7_export.py`.

**Dry runs on the real 4B solution** (statistical confidence for the shares):

| | 2M deals per seat | 10M deals per seat |
|---|---|---|
| Time | 6.7 min | 6.3 min (solution already in memory cache) |
| Peak memory | 10.2 GB | 10.5 GB |
| Drills (pool from 200,000 deals) | 20,529, before the proportional picking | 36,870 at 11,629 spots |
| File size | 13 MB | 14 MB |

The page works in the browser on the dry file: a flop drill dealt, answered and counted in the history by family.

**Correction to the plan's coverage figures.** The plan's table counted raw samples. Weighting each sample by how often the hero really gets there leaves fewer effective samples, most of all on the river. Projected from the 10M-per-seat run (the samples behind a value grow in proportion to deals; rough, because the stored counts are rounded), the share of drills priced in bb is:

| Deals per seat | Time (measured speed) | Preflop hands | Flop | Turn | River | All drills |
|---|---|---|---|---|---|---|
| 100M (approved) | about 1 h | 99% | 80% | 77% | 55% | 73% |
| 300M | about 3 h | 99% or more | about 90% or more | about 90% or more | about 90% | about 90% |

Drills that are not priced still show how often the solution plays each action. **E5 waits for the owner's OK** and for the choice between 100M and 300M deals per seat.

## Update 2026-12-14: E5 done

The owner chose 300M deals per seat. The run took 178 min at 10.2 GB and wrote 307,081 drills at 17,755 postflop spots. Priced in bb (statistical confidence): flop 91.2%, turn 92.4%, river 79.9% (below the rough 300M projection above), all drills 89.4%. 20 of 20 checked drills match the solution. Full report: `reports/m7_trainer_export.md`.
