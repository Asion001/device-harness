#!/usr/bin/env python3
"""Convert a KiCad position CSV into JLCPCB's CPL format.

  jlc_cpl.py <pos.csv> <jlc-cpl.csv> [jlc-bom.csv]

JLCPCB columns: Designator, Mid X, Mid Y, Layer, Rotation.
Many footprints sit rotated, or have another centre, in JLCPCB's library than in KiCad.
hardware/jlc_rotations.csv corrects that: `match` is an LCSC part number (exact, wins) or a
regex for the KiCad footprint name; `rotation` is added in degrees; `dx`/`dy` move the part's
centre in mm along the footprint's own KiCad axes (x right, y down, before it is rotated).
With the BOM given, part numbers are known and parts that are not in the BOM (fitted by hand)
stay out of the CPL. scripts/check_rotations.py checks the result against JLCPCB's footprints.
"""
import csv, math, re, sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
lcsc = None
if len(sys.argv) > 3:
    with open(sys.argv[3]) as f:
        lcsc = {d: r["LCSC Part #"] for r in csv.DictReader(f) for d in r["Designator"].split(",")}
rules_file = Path(__file__).resolve().parents[1] / "hardware" / "jlc_rotations.csv"
by_part, by_footprint = {}, []
if rules_file.exists():
    for row in csv.DictReader(l for l in rules_file.open() if not l.startswith("#")):
        fix = (float(row["rotation"]), float(row.get("dx") or 0), float(row.get("dy") or 0))
        if re.fullmatch(r"C\d+", row["match"]):
            by_part[row["match"]] = fix
        else:
            by_footprint.append((re.compile(row["match"]), fix))


def correction(ref, package):
    if lcsc and lcsc[ref] in by_part:
        return by_part[lcsc[ref]]
    return next((fix for rx, fix in by_footprint if rx.search(package)), (0, 0, 0))


with src.open() as f, dst.open("w", newline="") as g:
    w = csv.writer(g)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in csv.DictReader(f):
        if lcsc is not None and r["Ref"] not in lcsc:
            print(f"hand-fitted, not in the CPL: {r['Ref']}")
            continue
        x, y, rot = float(r["PosX"]), float(r["PosY"]), float(r["Rot"])  # y up
        bottom = r["Side"].lower().startswith("b")
        drot, dx, dy = correction(r["Ref"], r["Package"])
        if bottom and (dx or dy):
            sys.exit(f"{r['Ref']}: centre offsets are only worked out for the top side")
        a = math.radians(rot)
        x += dx * math.cos(a) + dy * math.sin(a)
        y += dx * math.sin(a) - dy * math.cos(a)
        rot += -drot if bottom else drot
        w.writerow([r["Ref"], f"{x:.4f}mm", f"{y:.4f}mm", "Bottom" if bottom else "Top", f"{rot % 360:g}"])
print(f"JLC CPL -> {dst}")
