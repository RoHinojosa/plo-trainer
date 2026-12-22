#!/usr/bin/env bash
# Six-max PLO4 Preflop Baseline v2: the same solve as Baseline v1 (signed regret, plain visit-weighted average,
# 1.8 billion deals, stopped at 57 minutes if slower than expected) with flop value v0.1 (smooth realization
# factor by nut percentile), then the v2 best-response check at both validation budgets.
#
# Deal seeds never overlap within this run: solve 1,002,000,000 up; validation training
# 20,000,000 + 1,000,000 * seed + ...; validation held-out 900,000,000 + 1,000,000 * seed + ...
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
OUT=data/baseline-v2
mkdir -p reports/validation logs
$PY -m plo.solve --out $OUT --name "Six-max PLO4 Preflop Baseline v2" --seed 1002 \
    --deals 1800000000 --minutes 57 --keep-every 300000000 > logs/baseline-v2-solve.log 2>&1
$PY -m plo.validate $OUT --train 40000000 --eval 40000000 --eps 0.3 --seed 21 \
    --out reports/validation/baseline-v2-40m.json
$PY -m plo.validate $OUT --train 120000000 --eval 80000000 --eps 0.3 --seed 22 \
    --out reports/validation/baseline-v2-120m.json
date > logs/baseline-v2-done
