# Later

Anything beyond the current phase goes here. Newest at the bottom of each section.

## Preflop

- **7-handed.** Set `seats` back to the 7-seat list in `config.toml` (it is in a comment there). The tree and its tests already work; 30bb with limps is about 6.7 GB. Needs its own solve and its own check against public ranges.
- **Limps at 100bb.** About 30 GB 7-handed, too big for 30 GB of RAM. 6-handed it may fit; measure the tree in Phase 4 before deciding. (Limps at 30bb are already in; see `DECISIONS.md`.)
- Other raise sizes than pot.

- **More solving.** Run each seed to a few billion deals to settle the fine mixing; re-measure the gain from deviating (target well under 1 bb/100).
- **Better flop values** than the guessed table: Phase 5.
- **Hand-by-hand check of limps and blind defence** against a human expert before trusting them.

## Postflop

- Everything in Phase 5 of the brief: flop labels, BTN open + BB call flop solves, turn, river, 3-bet pots, multiway pots.

## Trainer

- Weekly leak report from SQL totals, written by the local model (Phase 3).
- Per-hand-type "why" lines written overnight (Phase 3).
