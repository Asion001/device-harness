#!/usr/bin/env bash
# Run everything CI runs: ERC, DRC, exports.
set -euo pipefail
D="$(dirname "$0")"
"$D/erc.sh"
"$D/drc.sh"
"$D/export.sh"
