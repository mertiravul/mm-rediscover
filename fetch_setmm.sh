#!/bin/bash
# set.mm for the main experiment: github.com/metamath/set.mm at commit 80650938 (2026-11-26),
# the version all recorded runs use. The git blob hash is checked after download.
set -e
cd "$(dirname "$0")"
mkdir -p data
C=806509385370b29fe8b1723804777ac21b1ce194
[ -f data/set.mm ] || curl -L -s -o data/set.mm "https://raw.githubusercontent.com/metamath/set.mm/$C/set.mm"
[ "$(git hash-object data/set.mm)" = 141813b90eb65b4c3c0d68dc02bd18ff9e2dc953 ] || { echo "hash mismatch: data/set.mm"; exit 1; }
echo "ok data/set.mm"
