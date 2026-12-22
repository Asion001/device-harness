#!/usr/bin/env bash
# Run everything CI runs: ERC, DRC, exports, placement file.
set -euo pipefail
D="$(dirname "$0")"
"$D/erc.sh"
"$D/drc.sh"
"$D/export.sh"
python3 "$D/check_rotations.py"
