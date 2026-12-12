#!/usr/bin/env bash
# After the flop table: the M2 check of the river grouping used during play, the turn table, and a short M3
# speed probe, one at a time. Every step skips work already done, so the script can be rerun after an
# interruption. Run it in a memory-capped unit (about 7 GB peak; 3.6 GB of tables in M3).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY tools/m2_groups.py --sizes 256 --iterations 150 --river play
$PY -m plo.tables flop --workers 8 --threads 3
$PY -m plo.tables turn --workers 8 --threads 3
$PY tools/m3_line.py solve --deals 20000000
date > logs/m3-build-done
