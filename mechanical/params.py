"""Single source of truth for mechanical dimensions (mm).

Board size and mounting holes must match hardware/<project>.kicad_pcb.
Update both together; scripts/check_mech.py compares them.
"""

# PCB
BOARD_W = 50.0
BOARD_L = 70.0
BOARD_T = 1.6
CORNER_R = 0.0  # PCB corner radius; 0 for a square board (the starter outline is square)
MOUNT_HOLES = [(3.5, 3.5), (46.5, 3.5), (3.5, 66.5), (46.5, 66.5)]  # from board lower-left
MOUNT_HOLE_D = 3.2  # M3 clearance on the PCB

# Enclosure
WALL = 2.0
FLOOR = 2.0
LID = 2.0
GAP = 0.5            # PCB-to-wall clearance on every side
STANDOFF_H = 5.0     # space under the PCB
COMPONENT_H = 15.0   # tallest part above the PCB
STANDOFF_D = 6.0
SCREW_PILOT_D = 2.5  # M3 self-tapping into PLA/PETG

# Cutouts on the side walls: (wall, offset_along_wall, z_above_pcb_top, width, height)
# wall in {"front","back","left","right"}; offset measured from board origin along that wall.
CUTOUTS = [
    # ("front", 25.0, 1.5, 10.0, 4.0),  # e.g. USB-C
]
