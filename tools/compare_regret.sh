#!/usr/bin/env bash
# Step 2 comparison: regret matching+ vs signed regret on the 30bb tree, equal budgets, three seeds,
# every seat validated by best response on held-out deals. Also the planted-leak check and the
# current production solution as a reference. About 3 hours on the Aurora.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
DEALS=300000000
V="--train 40000000 --eval 40000000 --eps 0.3"
mkdir -p reports/validation logs
$PY -m plo.validate data/trial-s1 --plant blinds-fold-to-btn $V --out reports/validation/plant-btn.json
for seed in 11 12 13; do
  for rule in plus signed; do
    $PY -m plo.solve --out data/cmp-$rule-s$seed --seed $seed --deals $DEALS --regret $rule > logs/cmp-$rule-s$seed.log 2>&1
    $PY -m plo.validate data/cmp-$rule-s$seed $V --seed $seed --out reports/validation/cmp-$rule-s$seed.json
  done
done
$PY -m plo.validate data/trial-s1 $V --seed 99 --out reports/validation/trial-s1.json
date > logs/compare-done
