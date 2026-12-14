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
