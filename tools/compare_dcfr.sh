#!/usr/bin/env bash
# Step 5: discounted CFR (alpha 1.5, beta 0, gamma 2) against the production rule (signed regret, plain
# average) on the 30bb tree with flop value v0.1. Equal budgets of 300M deals, three seeds, first-in
# frequencies logged every 30M deals (track.jsonl in each folder), every seat checked with the sharper check
# at 40M training deals. Each solve is about 8 minutes; about 2.5 hours in all. The check needs about
# 15.5 GB: run nothing else heavy beside it (2026-12-11, out of memory with M1 alongside).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
DEALS=300000000
V="--train 40000000 --eval 40000000 --eps 0.3"
mkdir -p reports/validation logs
for seed in 11 12 13; do
  for rule in signed dcfr; do
    # steps already finished are skipped, so the script can be rerun after an interruption
    grep -q "^saved" logs/dcfr-cmp-$rule-s$seed.log 2>/dev/null || \
      $PY -m plo.solve --out data/dcfr-cmp-$rule-s$seed --seed $seed --deals $DEALS --regret $rule \
        --track-every 30000000 > logs/dcfr-cmp-$rule-s$seed.log 2>&1
    [ -f reports/validation/dcfr-cmp-$rule-s$seed.json ] || \
      $PY -m plo.validate data/dcfr-cmp-$rule-s$seed $V --seed $seed --out reports/validation/dcfr-cmp-$rule-s$seed.json
  done
done
date > logs/dcfr-cmp-done
