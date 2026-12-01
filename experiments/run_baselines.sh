#!/bin/bash
# baselines.py --allrules on one Stitch run; log to final/logs
cd "$(dirname "$0")/.."
name=$(basename "$1" .json)
../.venv/bin/python baselines.py "$1" --allrules > "results/logs/final/bl_$name.txt" 2>&1
echo "done bl $name"
