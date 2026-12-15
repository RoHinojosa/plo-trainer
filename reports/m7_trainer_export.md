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
- `data/trainer-postflop-v1.npz` is gitignored and lives in the trunk checkout's `data/` folder, like the other solution files.
