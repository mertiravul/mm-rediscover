#!/bin/sh
# Fetch set.mm. The baseline used the copy with sha256 9c4bcad2...610c12 (downloaded 2026-11-27).
set -e
mkdir -p data
curl -L -o data/set.mm https://raw.githubusercontent.com/metamath/set.mm/develop/set.mm
shasum -a 256 data/set.mm
