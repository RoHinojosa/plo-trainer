#!/usr/bin/env bash
# Six-max PLO4 Preflop Baseline v1: one production solve (signed regret, plain visit-weighted average,
# 1.8 billion deals, stopped at 57 minutes if slower than expected), then best-response validation on fresh
# deals at two budgets, and the RM+ solution data/trial-s1 at the larger budget for comparison.
#
# Deal seeds never overlap: solve 1,001,000,000 to about 1,002,000,000; validation training
# 20,000,000 + 1,000,000 * seed + ...; validation held-out 900,000,000 + 1,000,000 * seed + ...
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
OUT=data/baseline-v1
mkdir -p reports/validation logs
sha256sum data/trial-s1/* > logs/trial-s1.sha256
$PY -m plo.solve --out $OUT --name "Six-max PLO4 Preflop Baseline v1" --seed 1001 \
    --deals 1800000000 --minutes 57 --keep-every 300000000 > logs/baseline-v1-solve.log 2>&1
$PY -m plo.validate $OUT --train 40000000 --eval 40000000 --eps 0.3 --seed 21 \
    --out reports/validation/baseline-v1-40m.json
$PY -m plo.validate $OUT --train 120000000 --eval 80000000 --eps 0.3 --seed 22 \
    --out reports/validation/baseline-v1-120m.json
$PY -m plo.validate data/trial-s1 --train 120000000 --eval 80000000 --eps 0.3 --seed 22 \
    --out reports/validation/trial-s1-120m.json
sha256sum -c logs/trial-s1.sha256 > logs/trial-s1-check.log
date > logs/baseline-v1-done
