#!/bin/bash
# M3b part 3: the M3 line with board memory (16 turn textures, river remembers the hand's turn strength),
# one flop-memory option at a time, 300M deals each and exact scoring in the M1 games; then each M1 flop
# alone (100M deals) to size what the 7-card runout deck adds to the score. Resumable.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python
for flop in none c64 c128 s74 s184 exact; do
  $PY tools/m3b.py line --flop $flop --turn t16 --river hand --deals 300000000
done
for flop in "dry rainbow" "connected two-tone" "monotone"; do
  $PY tools/m3b.py line --flop "$flop" --turn t16 --river hand --deals 100000000
done
date > logs/m3b-lines-done
