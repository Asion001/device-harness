"""Parametric two-part enclosure (base + lid) driven by params.py.

Run:  python mechanical/enclosure.py   -> output/mech/{base,lid}.stl/.step
                                        output/mech/assembly.glb (coloured, for scripts/preview.py)
If output/<project>.step exists (from scripts/export.sh), also writes an
assembly STEP with the PCB placed inside, and fails if they collide.
"""
from pathlib import Path
import sys

from build123d import (
    Align, Box, Cylinder, Location, Locations, RectangleRounded, Compound,
    BuildPart, BuildSketch, Color, Mode, extrude, export_gltf, export_stl, export_step, import_step,
)

sys.path.insert(0, str(Path(__file__).parent))
import params as p  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "mech"
OUT.mkdir(parents=True, exist_ok=True)

inner_w = p.BOARD_W + 2 * p.GAP
inner_l = p.BOARD_L + 2 * p.GAP
outer_w = inner_w + 2 * p.WALL
outer_l = inner_l + 2 * p.WALL
inner_h = p.STANDOFF_H + p.BOARD_T + p.COMPONENT_H
base_h = p.FLOOR + inner_h

# Board origin (lower-left corner) in enclosure coordinates; enclosure centred on XY origin.
bx0 = -p.BOARD_W / 2
by0 = -p.BOARD_L / 2
pcb_z = p.FLOOR + p.STANDOFF_H


def holes_xy():
    return [(bx0 + x, by0 + y) for x, y in p.MOUNT_HOLES]


def cutout_location(wall, off, z, w, h):
    zc = pcb_z + p.BOARD_T + z + h / 2
    if wall in ("front", "back"):
        y = -outer_l / 2 if wall == "front" else outer_l / 2
        return Location((bx0 + off, y, zc)), (w, p.WALL * 3, h)
    x = -outer_w / 2 if wall == "left" else outer_w / 2
    return Location((x, by0 + off, zc)), (p.WALL * 3, w, h)


with BuildPart() as base:
    with BuildSketch():
        RectangleRounded(outer_w, outer_l, p.CORNER_R + p.WALL)
    extrude(amount=base_h)
    with BuildSketch(Location((0, 0, p.FLOOR))):
        RectangleRounded(inner_w, inner_l, p.CORNER_R + p.GAP)
    extrude(amount=inner_h, mode=Mode.SUBTRACT)
    with Locations(*[(x, y, p.FLOOR) for x, y in holes_xy()]):
        Cylinder(p.STANDOFF_D / 2, p.STANDOFF_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        Cylinder(p.SCREW_PILOT_D / 2, p.STANDOFF_H, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    for c in p.CUTOUTS:
        loc, size = cutout_location(*c)
        with Locations(loc):
            Box(*size, mode=Mode.SUBTRACT)

with BuildPart() as lid:
    with BuildSketch():
        RectangleRounded(outer_w, outer_l, p.CORNER_R + p.WALL)
    extrude(amount=p.LID)
    # locating lip that drops inside the base walls
    with BuildSketch(Location((0, 0, -2.0))):
        RectangleRounded(inner_w - 0.4, inner_l - 0.4, p.CORNER_R + p.GAP - 0.2)
        RectangleRounded(inner_w - 0.4 - 2 * 1.2, inner_l - 0.4 - 2 * 1.2, max(p.CORNER_R - 1.0, 0.5), mode=Mode.SUBTRACT)
    extrude(amount=2.0)

lid_part = lid.part.moved(Location((0, 0, base_h)))

for name, part in (("base", base.part), ("lid", lid_part)):
    export_stl(part, str(OUT / f"{name}.stl"))
    export_step(part, str(OUT / f"{name}.step"))
print(f"enclosure: outer {outer_w:.1f} x {outer_l:.1f} x {base_h + p.LID:.1f} mm -> {OUT}")

# Optional fit check against the KiCad 3D export.
pcb_steps = sorted((ROOT / "output").glob("*.step"))
if pcb_steps:
    pcb = import_step(str(pcb_steps[0]))
    bb = pcb.bounding_box()
    # KiCad exports with board origin at its own coords; recentre on the enclosure cavity.
    pcb = pcb.moved(Location((-bb.center().X, -bb.center().Y, pcb_z - bb.min.Z)))
    assy = Compound(children=[base.part, lid_part, pcb])
    export_step(assy, str(OUT / "assembly.step"))
    clash = sum(s.volume for s in (base.part & pcb).solids()) + sum(s.volume for s in (lid_part & pcb).solids())
    if clash > 1e-3:
        sys.exit(f"FIT CHECK FAILED: PCB intersects enclosure by {clash:.2f} mm^3")
    print(f"fit check OK against {pcb_steps[0].name}")
else:
    pcb = None


# Coloured GLB for the web preview (scripts/preview.py). Each labelled child becomes a part
# the viewer can hide or explode; add your own parts here with a label and colour.
def labelled(shape, label, rgb):
    shape.label, shape.color = label, Color(*rgb)
    return shape


preview = [labelled(base.part, "base", (0.36, 0.40, 0.48)), labelled(lid_part, "lid", (0.55, 0.58, 0.64))]
if pcb is not None:
    pcb.label = "pcb"   # keeps the colours KiCad wrote into the STEP
    preview.append(pcb)
export_gltf(Compound(children=preview, label="assembly"), str(OUT / "assembly.glb"), binary=True,
            linear_deflection=0.05, angular_deflection=0.3)
