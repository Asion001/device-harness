#!/usr/bin/env python3
"""Check firmware/include/board.h pin names against schematic net labels.

Every `#define PIN_<NAME> <n>` must have a net label <NAME> in the schematic(s).
Skips (exit 0) while the schematic has no labels yet.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from kicad_sexp import parse, find  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
labels = set()
for sch in (ROOT / "hardware").rglob("*.kicad_sch"):
    tree = parse(sch.read_text())
    for kind in ("label", "global_label", "hierarchical_label"):
        labels |= {n[1] for n in find(tree, kind) if len(n) > 1 and isinstance(n[1], str)}

pins = re.findall(r"^\s*#define\s+PIN_(\w+)\s+", (ROOT / "firmware/include/board.h").read_text(), re.M)
if not labels:
    print(f"check_pins: schematic has no net labels yet, skipping ({len(pins)} pins defined)")
    sys.exit(0)
missing = [p for p in pins if p not in labels]
for p in missing:
    print(f"board.h: PIN_{p} has no net label '{p}' in the schematic")
print(f"check_pins: {len(pins) - len(missing)}/{len(pins)} pins match schematic nets")
sys.exit(1 if missing else 0)
