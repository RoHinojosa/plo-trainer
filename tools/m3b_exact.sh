#!/bin/bash
# M3b part 2: texture classes, then the exact harness over turn and river memory settings (about an hour).
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python
$PY tools/m3b.py classes
for setting in "card none" "none card" "t16 none" "t64 none" "t16 coarse" "t16 texture" "t16 turn"; do
  set -- $setting
  $PY tools/m3b.py exact --turn $1 --river $2
done
date > logs/m3b-exact-done
