#!/usr/bin/env bash
# Shared settings for all scripts. Source, don't execute.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT="${PROJECT:-board}"
HW="$ROOT/hardware"
SCH="$HW/$PROJECT.kicad_sch"
PCB="$HW/$PROJECT.kicad_pcb"
OUT="$ROOT/output"
KICAD_CLI="${KICAD_CLI:-kicad-cli}"

# Fall back to the official KiCad 9 container when kicad-cli is not installed.
if ! command -v "$KICAD_CLI" >/dev/null 2>&1; then
  if command -v docker >/dev/null 2>&1; then
    kicad_cli() { docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$ROOT:$ROOT" -w "$ROOT" kicad/kicad:9.0 kicad-cli "$@"; }
  else
    echo "kicad-cli not found and docker not available. Install KiCad 9 or set KICAD_CLI." >&2
    exit 127
  fi
else
  kicad_cli() { "$KICAD_CLI" "$@"; }
fi
mkdir -p "$OUT"
