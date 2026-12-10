#!/usr/bin/env bash
# Re-check Baseline v1 with the sharper best-response check (v2), at the same budget as the first check
# (120M training, 80M held-out deals per seat, 30% uniform, seed 22), then once more with the old
# switching bar for rare actions (--z-rare 2) to separate the effect of the stricter bar.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY -m plo.validate data/baseline-v1 --train 120000000 --eval 80000000 --eps 0.3 --seed 22 \
    --out reports/validation/baseline-v1-120m-v2.json
$PY -m plo.validate data/baseline-v1 --train 120000000 --eval 80000000 --eps 0.3 --seed 22 --z-rare 2 \
    --out reports/validation/baseline-v1-120m-v2-zrare2.json
date > logs/recheck-v2-done
