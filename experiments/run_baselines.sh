#!/bin/bash
# baselines.py --allrules on one Stitch run; log to results/logs/final
cd "$(dirname "$0")/.."
name=$(basename "$1" .json)
../.venv/bin/python -m experiments.baselines "$1" --allrules > "results/logs/final/bl_$name.txt" 2>&1
echo "done bl $name"
