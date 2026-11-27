#!/bin/bash
# run one grid line; log name derived from args
cd "$(dirname "$0")"
name=$(echo "$@" | tr -d '-' | tr ' ' '_')
../.venv/bin/python rediscover.py "$@" > "logs/$name.txt" 2>&1
echo "done $name"
