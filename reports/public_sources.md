# Public figures found for 6-max four-card PLO (raw notes, for the Phase 2 comparison)

Found by a research helper reading the pages (a small model summarized each page, so spot-check before relying on a number). None is a clean, rake-free, 30bb solver output. Treat the three as a loose bracket.

## 1. SolvePoker, `solvepoker.app/plo-preflop-charts` (6-max)
Says its charts are decoded from MonkerSolver files. Does not state rake or ante. First-in raise %:

| Seat | 20bb | 50bb | 100bb | 150bb |
|---|---|---|---|---|
| UTG | 12.8 | 16.4 | 17.2 | 16.2 |
| HJ | 15.2 | 19.9 | 21.9 | 21.1 |
| CO | 19.1 | 25.1 | 29.8 | 30.0 |
| BTN | 26.2 | 35.3 | 47.4 | 51.8 |

SB at 100bb: raise 31.9, limp 10.9; at 20-30bb the page says the SB limps about a quarter of hands. Responses to a 3-bet at 100bb: CO opens, BTN 3-bets, CO 4-bets 14.9 / calls 43.1 / folds 42.0. Caveat: its 17.2% UTG equals a no-limit hold'em figure on another page, which looks suspicious.

## 2. QuintAce article "PLO4 is a different game" (`quintace-external.github.io/articles/ad-hoc/books/book-5/`)
6-max, 100bb, 2.5bb open, 3% rake capped at 3bb. Numbers come from a trained neural-network policy, not an exact solve (helper's inference).

| Seat | VPIP (raise + limp) | BB 3-bet vs this opener, 50bb | at 100bb |
|---|---|---|---|
| UTG | 36.5 | 4.4 | 4.4 |
| MP | 35.7 | 11.6 | 4.7 |
| CO | 39.4 | 14.7 | 6.5 |
| BTN | 52.4 | 17.8 | 10.1 |
| SB | 52.5 | n/a | n/a |

BTN at 50bb: limps 36.9, raises 12.8. At 100bb: limps 13.8, raises 38.6. SB limps 45.1 at 100bb. UTG and MP limp under 0.5 at every depth. BB defends (call + 3-bet) 59.4 to 69.2 at 100bb.

## 3. VIP-Grinders, "PLO strategy: optimal preflop decisions" (`vip-grinders.com/pot-limit-omaha-strategy-optimal-preflop-decisions`)
Coach-style recommendation, 6-max, 100bb. First-in open: UTG 10-13, HJ 14-17, CO 22-26, BTN 32-38. SB 3-bet vs BTN open 15-20. BB defends 40-50 vs BTN, 30-38 vs CO, 20-25 vs UTG or HJ.

## Not found
A free page with per-seat 3-bet % for every seat, or any figure for 30bb 6-max with limps from an exact solve.
