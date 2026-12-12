#!/usr/bin/env bash
# M3 run, after the tables have shared group numbers (python -m plo.tables <street> --shared): solve to
# 300M deals, scored exactly in the M1 games at 20M, 100M and 300M, then the best-response check per seat.
# About 45 minutes; resumable (the solve resumes from its folder).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
for deals in 20000000 100000000 300000000; do
  $PY tools/m3_line.py solve --deals $deals
  $PY tools/m3_line.py m1
done
$PY tools/m3_line.py check --deals 40000000
date > logs/m3-run-done
