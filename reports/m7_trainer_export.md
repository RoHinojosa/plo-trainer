# M7 step E5: Postflop Baseline v1 in the trainer

2026-12-14. Branch `build/trainer-postflop`, not pushed. Plan: `reports/trainer_export_plan.md`.

Each figure carries one of these labels:
- **approximated game theory**: what the solution plays;
- **estimated EV**: what an action is worth;
- **statistical confidence**: noise and shares.

Nothing here is a solved game.

## 1. The run

Owner approved 300M deals per seat on 2026-12-14.

```
tools/m7_export.py --deals 300000000 --out data/trainer-postflop-v1.npz
```

| | Value |
|---|---|
| Solution | Postflop Baseline v1, 4B deals (`data/m5-trial/checkpoints/0003999974400`) |
| Time | 178 min: 12 passes (two halves × six seats) of 13.5–17 min each |
| Peak memory | 10.2 GB, under the 17 GB cap |
| Drill pool | 2M deals with every seat playing the solution: 6,457,968 postflop decisions at 17,755 spots |
| Drills kept | 307,081, in proportion to how often each spot comes up; 7,874 rare spots raised to one drill |
| Values recorded | 914,001 hand-and-spot columns (640,848 preflop), 2,640,317 action values |
| File | `data/trainer-postflop-v1.npz`, 23.8 MB |

## 2. Check against the solution

`tools/m7_check.py` picked 20 random drills. For each, it worked out from the cards alone which hand group and board class the solution uses there:
- flop and turn groups;
- the remembered flop and turn textures;
- on the river, the river group together with the hand's own turn strength.

It then compared the drill's frequencies with the solution's average at that point.

**20 of 20 match**, both the board class and the frequencies. The details are in `reports/m7_check.json`. The 20 drills cover:
- the flop, turn and river;
- heads-up and 3-way pots;
- limped, raised and 3-bet pots;
- the drill sizes Fold, Call, Check, half pot, pot and All-in.

## 3. How much is priced in bb

A drill's actions get bb values only when at least 30 effective deals stand behind them. These figures carry statistical confidence.

| Street | Drills | Share of drills | Priced in bb |
|---|---|---|---|
| Flop | 159,895 | 52% | 91.2% |
| Turn | 88,963 | 29% | 92.4% |
| River | 58,223 | 19% | 79.9% |
| All postflop | 307,081 | 100% | **89.4%** |
| Preflop hands, weighted by how often they reach the spot | | | 100% |

At 10M deals per seat I projected about 95% on the river. The real river share is lower, 79.9%, because that projection was rough.

A drill without bb values is still dealt. It shows how often the solution plays each action, and you are judged on that alone. In other words, an action the solution plays at least 10% of the time counts as correct.

## 4. Noise (statistical confidence)

**How the noise is measured.** The value pass ran in two independent halves. For each spot, the noise figure is the typical error of a hand's "EV given up", in bb. It is taken from how far the two halves disagree.

**Where the figure appears.** The page shows it under every answer as "good to about ±X bb".

| Spots | Noise per hand |
|---|---|
| First in (open:UTG to open:SB) | 0.06–0.09 bb |
| Facing a limp | 0.10–0.23 bb |
| Facing a raise | 0.27–0.33 bb |
| Facing a 3-bet | 0.50–0.59 bb |
| Postflop (6,999 spots with enough deals in each half) | median 0.86 bb, 90th percentile 2.2 bb |

Postflop pots are often 10–50 bb, so 0.86 bb is small next to the pot.

**Comparison with Preflop Baseline v2's file.** That file, also at 300M deals per seat, has:
- open 0.03–0.04 bb;
- facing a raise 0.08–0.11 bb;
- facing a 3-bet 0.31–0.35 bb.

**Why the new file is noisier.** Each sample now plays the hand out on the flop, turn and river instead of using a formula. Each sample is also weighted by how often the hero really gets there.

**What this means for practice.** The default mistake allowance is 0.05 bb. That is below the noise everywhere except the first-in spots. So, outside the first-in spots, whether a rarely played action is "within your allowance" is mostly noise. The frequencies, approximated game theory, are the sturdier guide.

The 20 checked drills include an example:
- *HJ on the turn, 3-way, A♠Q♣T♥T♣ on 7♥3♦7♣J♠*: the solution checks 50% and bets pot 50%.
- The estimated EVs put the pot bet 0.95 bb behind the check, but only 51 deals stand behind them.
- The page shows this as "good to about ±X bb" for the spot and marks the answer correct whenever the action is played at least 10% of the time.

## 5. Other checks

- **Tests:** `tests/test_drills.py` and `tests/test_trainer.py`, 14 passed. These include exact values on a small three-player game.
- **Dealing from the new file:** flop, turn, river, facing-a-limp and "all spots" drills deal from the new file, each with its board and the betting so far. For example: "Preflop: HJ limps, BB raises to 3.5, HJ calls. Flop: BB bets 3.75 (half pot)" on K♣Q♠2♥.

## 6. How to play it

From the worktree `~/IdeaProjects/worktrees/plo-trainer/trainer-postflop`:

```
make trainer        # Postflop Baseline v1 (default)
make trainer-v2     # Baseline v2, preflop only
```

Or run `python -m plo.trainer --data <file>`.

## 7. Least-trusted spots, marked on the page

These spots carry their marks from the M6 report:
- **open:UTG**: the one seat the six-seat check could still exploit, by 0.10 bb/100.
- **open:SB**: the limp/raise split was still moving at 4B deals.
- **vs_open:BTN>BB**: the BB's calls were still moving.
- **Every big blind postflop spot**: the least checked part of the solution (the BB's best response priced 59% of its hands in M6).
- **Every river drill**: the hero's last decision in the hand, the least checked kind.

## 8. Not done

- Nothing is pushed or merged.
- The solution files are gitignored and live in the trunk checkout's `data/` folder, like the other solution files.

## 9. Update 2026-12-15: whole hands, flop to showdown

The owner asked to play a hand on past the first decision, from the flop to the turn, the river and the showdown, with values at every step (option 1: keep whole hands in the export).

**Why a new value pass was needed.** The first export did not keep its full value tables. It recorded values only for the drill columns it had picked, so the new hands needed a fresh 300M-deal pass.

### How a hand is kept

1. **Pick hands as they come up in play.** 2M deals are played with every seat following the solution. Each seat's first postflop decision is a candidate hand: 2,764,143 of them. 119,995 are kept, in proportion to how often each first spot comes up, with at least one hand at each of the 641 first spots.
2. **Follow every answer.** Each kept hand is dealt again with the same cards. It is then followed through every answer the hero could give except folding, while the other seats play the solution. This records every later decision and every end of the hand, with the real result on the hand's own board and who wins.
3. **Price every decision.** One value pass, as in section 1, prices every decision column of every hand.

The trainer deals a hand at its first decision. After an answer it shows the verdict, then offers "Play on" to the next street or "See how the hand ends". The end shows the showdown with the other players' cards face up, or the fold, and what you won or lost on the hand.

### A bug found and fixed in the first run

The first 300M-deal run finished at 01:13 but could not be used. In step 1, each deal shuffled the deck left by the deal before it. In step 2, the replay started from a fresh deck. So apart from the first deal of each batch, the replayed cards were not the cards that reached the spot. The betting line and the board were right, but the hero held a random hand. For example, UTG might face the BB's check with a hand the solution never opens.

The frequencies and values were right for the cards shown, and a 2,000-drill check found no mismatch. Only the share of priced drills gave it away: 85% overall and 82% on the flop. In spot after spot with the same drill counts, the old file priced 98–99% and the new one 86–90%.

The small test game in `tests/test_drills.py` resets its deck on every deal, so its replay test passed. Three changes fix it:
- step 1 now starts every deal from a fresh deck;
- the replay test also runs the real four-card deal; it failed before the fix;
- the export stops if any replayed hand differs from the cards that reached its spot.

A short test export confirmed the fix. At the same small value pass, the drills priced as played rose from 20% to 26%, and on the flop from 14% to 21%.

### A run killed for memory, and resuming

The second 300M-deal run was killed at 20:16, 2 h 40 min in. It was under its own 17 GB cap; the whole machine ran out of memory, with swap full. At the time, other projects' test runs were using about 8 GB, a game editor 3.4 GB and in-memory temporary files 4.6 GB.

The value pass now saves its running sums after every seat's pass, next to the output, and a second run resumes from the last finished pass. Each pass has its own seed, so the result is the same up to rounding. A test stops an export partway, resumes it, and checks it against an uninterrupted export. The other two projects' shepherds held their heavy jobs during the third run.

### The run

```
tools/m7_export.py --deals 300000000 --hands 120000 --out data/trainer-postflop-v1-hands.npz
```

| | Value |
|---|---|
| Time | 180 min |
| Peak memory | 10.8 GB, under the 17 GB cap |
| Hands | 119,995 from 641 first spots; none ran out of room |
| Decisions | 894,007 at 17,064 postflop spots: 280,708 on the hand as the solution plays it, 613,299 reached only after another answer |
| Ends of hands | 1,159,961 at 20,909 kinds of end, counting every answer followed; 60% of them are showdowns |
| Values recorded | 1,396,697 columns (640,848 preflop), 3,828,649 action values |
| File | `data/trainer-postflop-v1-hands.npz`, 48.0 MB |

### Checks

**Against the solution.** 2,000 random decisions, plus the usual 20, were checked by `tools/m7_check.py`. Each one's column and frequencies were worked out from the cards alone. **2,000 of 2,000 match.**

**Priced in bb** (statistical confidence). The drills are the decisions on the hand as the solution plays it, which is the line you are dealt.

| Street | Drills | First file (section 3) | Whole hands |
|---|---|---|---|
| Flop | 149,089 | 91.2% | 91.4% |
| Turn | 81,534 | 92.4% | 94.3% |
| River | 50,085 | 79.9% | 85.8% |
| All drills | 280,708 | 89.4% | **91.3%** |
| Decisions reached only after another answer | 613,299 | | 68.2% |

By depth in the hand, the hand's first decision is priced 93.3% of the time. The second is 91.7%, the third 89.1%, and the fourth or later 81.8%. A decision without bb values still shows the solution's frequencies and is judged on them alone, as in section 3.

**Noise** (statistical confidence). The postflop median is 1.10 bb and the 90th percentile 2.2 bb, over 9,432 spots. The first file showed 0.86 bb over 6,999 spots. The new figure also covers spots reached only after another answer, which come up less often and so have fewer deals behind them. The preflop figures are unchanged.

**In the browser:**
- *A flop drill*: CO raises, SB calls with Q♦J♠T♣8♠ on T♠9♣8♣. The solution bets half pot 79% of the time. The estimated EV is +9.62 bb for half pot and +9.02 for pot. Answering pot, the CO folds, and the end reads "You win the 16 bb pot: everyone else folds. You are up 4.50 bb on the hand."
- *A limped pot to the turn*: a 3-way limped pot checks the flop. After "Play on: the turn", the turn card comes with the new moves highlighted.
- *A river showdown*: the SB, with A♠K♥4♦3♠, checks the river. The BTN's Q♠Q♦7♠3♣ is shown face up and loses to kings full: "You win the 18 bb pot. You are up 9.50 bb on the hand."

**Tests:** the full suite passes, 118 tests. That includes the replay test on the real four-card deal and the resume test.

### The trainer's default

`make trainer` now opens the whole-hand file, `data/trainer-postflop-v1-hands.npz`. The first file, one decision per drill, stays selectable as `make trainer-drills`. The owner said to carry on to here without stopping (2026-12-15).

### Also since section 7

- **The table page.** Each drill is drawn as a 6-max table in the Sim Royale poker room look: seats with their chips, the board, the pot and the betting so far.
- **The 3-bet flag.** Facing a 3-bet is no longer marked "your last decision in the hand" in full-game files, because there the hand goes on after a call.
