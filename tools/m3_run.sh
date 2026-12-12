#!/usr/bin/env bash
# M3 run after the tables and the speed probe: exact score in the M1 games at 20M, 100M and 300M deals, then
# the best-response check per seat. About 45 minutes; resumable (the solve resumes from its folder).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY tools/m3_line.py m1
$PY tools/m3_line.py solve --deals 100000000
$PY tools/m3_line.py m1
$PY tools/m3_line.py solve --deals 300000000
$PY tools/m3_line.py m1
$PY tools/m3_line.py check --deals 40000000
date > logs/m3-run-done
