#!/usr/bin/env bash
# Design rules check on the layout, including schematic/PCB parity. Fails on any error or warning.
source "$(dirname "$0")/common.sh"
kicad_cli pcb drc --schematic-parity --severity-all --exit-code-violations --format json -o "$OUT/drc.json" "$PCB"
echo "DRC clean -> $OUT/drc.json"
