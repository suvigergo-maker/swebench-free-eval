#!/bin/sh
# Repair the latest patches, copy them in, push (triggers the evaluation).
set -e
cd "$(dirname "$0")"
PY=/c/Users/Suvi/code/otp-T-094/.venv/Scripts/python
$PY -I scripts/repair.py data data/repaired
cp data/predictions/*.jsonl predictions_raw/
cp data/repaired/*.jsonl predictions/
git add -A predictions predictions_raw
git commit -q -m "More patches ($(cat predictions_raw/*.jsonl | wc -l) total)" || exit 0
git pull -q --rebase && git push -q
