#!/usr/bin/env python3
"""Check mechanical/params.py against the PCB: board outline size and mounting holes.

Outline = bounding box of Edge.Cuts. Mounting holes = footprints whose name
contains 'MountingHole'. params.py uses board lower-left as origin, Y up.
Skips (exit 0) while the PCB has no outline.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mechanical"))
from kicad_sexp import parse, find, child  # noqa: E402
import params as p  # noqa: E402

TOL = 0.05
ROOT = Path(__file__).resolve().parents[1]
pcb = next((ROOT / "hardware").glob("*.kicad_pcb"))
tree = parse(pcb.read_text())

pts = []
for kind in ("gr_line", "gr_rect", "gr_arc", "gr_poly", "gr_circle"):
    for g in find(tree, kind):
        layer = child(g, "layer")
        if not layer or layer[1] != "Edge.Cuts":
            continue
        for k in ("start", "end", "mid", "center"):
            c = child(g, k)
            if c:
                pts.append((float(c[1]), float(c[2])))
        pl = child(g, "pts")
        if pl:
            pts += [(float(x[1]), float(x[2])) for x in pl[1:] if x[0] == "xy"]
if not pts:
    print("check_mech: PCB has no Edge.Cuts outline yet, skipping")
    sys.exit(0)

x0, x1 = min(x for x, _ in pts), max(x for x, _ in pts)
y0, y1 = min(y for _, y in pts), max(y for _, y in pts)
w, l = x1 - x0, y1 - y0
errors = []
if abs(w - p.BOARD_W) > TOL or abs(l - p.BOARD_L) > TOL:
    errors.append(f"board size {w:.2f} x {l:.2f} mm in PCB, {p.BOARD_W} x {p.BOARD_L} in params.py")

holes = []
for fp in find(tree, "footprint"):
    if "MountingHole" in str(fp[1]):
        at = child(fp, "at")
        holes.append((round(float(at[1]) - x0, 2), round(y1 - float(at[2]), 2)))
want = sorted((round(x, 2), round(y, 2)) for x, y in p.MOUNT_HOLES)
if holes and sorted(holes) != want:
    errors.append(f"mounting holes in PCB {sorted(holes)} != params.py {want}")

for e in errors:
    print("check_mech:", e)
print(f"check_mech: outline {w:.2f} x {l:.2f} mm, {len(holes)} mounting holes" + ("" if errors else ", matches params.py"))
sys.exit(1 if errors else 0)
