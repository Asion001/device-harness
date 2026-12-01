#!/usr/bin/env python3
"""Convert a KiCad position CSV into JLCPCB's CPL format.

JLCPCB columns: Designator, Mid X, Mid Y, Layer, Rotation.
Many footprints sit rotated differently in JLC's library than in KiCad's;
fix that per footprint in hardware/jlc_rotations.csv (footprint regex, degrees
to add, optional X/Y offset mm). Check the placement preview on JLCPCB before
ordering and add rows here for any part that looks wrong.
"""
import csv, re, sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
rules_file = Path(__file__).resolve().parents[1] / "hardware" / "jlc_rotations.csv"
rules = []
if rules_file.exists():
    for row in csv.DictReader(l for l in rules_file.open() if not l.startswith("#")):
        rules.append((re.compile(row["footprint_regex"]), float(row["rotation"]),
                      float(row.get("dx") or 0), float(row.get("dy") or 0)))

with src.open() as f, dst.open("w", newline="") as g:
    w = csv.writer(g)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in csv.DictReader(f):
        x, y, rot = float(r["PosX"]), float(r["PosY"]), float(r["Rot"])
        bottom = r["Side"].lower().startswith("b")
        for rx, drot, dx, dy in rules:
            if rx.search(r["Package"]):
                rot += -drot if bottom else drot
                x += dx; y += dy
                break
        w.writerow([r["Ref"], f"{x:.4f}mm", f"{y:.4f}mm", "Bottom" if bottom else "Top", f"{rot % 360:g}"])
print(f"JLC CPL -> {dst}")
