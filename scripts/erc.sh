#!/usr/bin/env bash
# Electrical rules check on the schematic. Fails on any error or warning.
source "$(dirname "$0")/common.sh"
kicad_cli sch erc --severity-all --exit-code-violations --format json -o "$OUT/erc.json" "$SCH"
echo "ERC clean -> $OUT/erc.json"
