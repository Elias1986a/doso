"""
Rebuild the optional stand and grinder adapter seat for the current base,
which has the 15 mm cellar tray (09_cellar_tray) under it.

Run from the repo root:   python3 cad/optional/src/refit_optional.py
Needs:                    pip install cadquery

Writes cad/optional/*.step (assembled frame, z = 0 at the bottom of the part)
and print/optional/*.stl (print orientation).

Every number marked GUESS is not measured on real parts. Check it before printing.
"""
import math
from pathlib import Path
import cadquery as cq

ROOT = Path(__file__).resolve().parents[3]

# ---------------------------------------------------------------- doser facts
# Read from cad/01_base.step, cad/09_cellar_tray.step and cad/05_carrier.step.
DOSER_R = 59.5          # outer radius of base and cellar tray
TRAY_H = 15.0           # cellar tray height: the "15 mm" the old parts lacked
NOZZLE_UP = 16.5        # carrier nozzle tip sits this far above the doser's bottom face
NOZZLE_ID = 18.0        # nozzle bore; beans leave in an 18 mm stream on the centre line

# ---------------------------------------------------------------- jar (stand)
# GUESS: placeholder until Kingpin's jars are measured.
JAR_OD = 40.0           # outside diameter of the jar body at its base
JAR_H = 100.0           # jar height with the lid off
JAR_MOUTH_ID = 30.0     # must be larger than NOZZLE_ID, checked below
JAR_GAP = 4.0           # GUESS: air between jar rim and doser bottom so the jar slides out the front
POCKET_CLEAR = 0.6      # GUESS: diametral clearance for the jar locating ring (PETG)
POCKET_DEPTH = 6.0      # locating ring height

# ---------------------------------------------------------------- stand layout
# Copied from the original stand.step so the look and print behaviour stay the same.
PLATE_R = 62.0
PLATE_T = 6.0
RECESS_R_IN, RECESS_R_OUT, RECESS_FLOOR = 24.0, 50.0, 1.6   # shallow crumb recess in the plate
SPINE_R_IN, SPINE_R_OUT = 56.5, 59.5
SPINE_HALF_GAP_DEG = 75.0   # spine and top ring are open across the front (+x), +-75 deg
RING_R_OUT = 62.2
SHELF_T = 5.4               # ring under the doser
LIP_H = 5.0                 # lip that hugs the cellar tray (tray is 15 mm tall, so 5 mm is clear)
LIP_R_IN = 59.8             # 0.3 mm radial clearance on the 59.5 mm tray, as before

def c_sector(r_in, r_out, z0, z1, half_gap_deg=SPINE_HALF_GAP_DEG):
    """Annular wall from z0 to z1, open across the front (+x) by +-half_gap_deg."""
    ring = (cq.Workplane("XY").workplane(offset=z0)
            .circle(r_out).circle(r_in).extrude(z1 - z0))
    # cut the front wedge
    L = 200
    a = math.radians(half_gap_deg)
    wedge = (cq.Workplane("XY").workplane(offset=z0 - 1)
             .polyline([(0, 0), (L * math.cos(a), L * math.sin(a)),
                        (L, L * math.sin(a)), (L, -L * math.sin(a)),
                        (L * math.cos(a), -L * math.sin(a))]).close()
             .extrude(z1 - z0 + 2))
    return ring.cut(wedge)

def build_stand():
    assert JAR_MOUTH_ID > NOZZLE_ID + 4, "jar mouth too small for the 18 mm bean stream"
    pocket_id = JAR_OD + POCKET_CLEAR
    assert pocket_id / 2 + 3 < RECESS_R_OUT, "jar too wide for this plate; widen the plate"
    plate = cq.Workplane("XY").circle(PLATE_R).extrude(PLATE_T)
    recess = (cq.Workplane("XY").workplane(offset=RECESS_FLOOR)
              .circle(RECESS_R_OUT).circle(RECESS_R_IN).extrude(PLATE_T))
    plate = plate.cut(recess)
    # jar locating ring replaces the old 30 mm tube socket
    ring = (cq.Workplane("XY").workplane(offset=RECESS_FLOOR)
            .circle(pocket_id / 2 + 2.5).circle(pocket_id / 2)
            .extrude(PLATE_T - RECESS_FLOOR + POCKET_DEPTH))
    # floor under the jar is the recess floor when the jar is wider than the
    # raised centre disc; otherwise cut the centre disc down to match
    if pocket_id / 2 > RECESS_R_IN:
        jar_floor = RECESS_FLOOR
        plate = plate.cut(cq.Workplane("XY").workplane(offset=RECESS_FLOOR)
                          .circle(pocket_id / 2).extrude(PLATE_T))
    else:
        jar_floor = PLATE_T
    shelf_z = jar_floor + JAR_H + JAR_GAP
    spine = c_sector(SPINE_R_IN, SPINE_R_OUT, PLATE_T - 0.01, shelf_z - SHELF_T + 2.5)
    flare = (cq.Workplane("XZ")
             .polyline([(SPINE_R_IN, shelf_z - SHELF_T - 2.5), (SPINE_R_OUT, shelf_z - SHELF_T - 2.5),
                        (RING_R_OUT, shelf_z - SHELF_T), (RING_R_OUT, shelf_z + LIP_H),
                        (LIP_R_IN, shelf_z + LIP_H), (LIP_R_IN, shelf_z),
                        (SPINE_R_IN, shelf_z)]).close()
             .revolve(360, (0, 0, 0), (0, 1, 0)))
    flare = flare.intersect(c_sector(0.1, 80, -10, 400))
    stand = plate.union(ring).union(spine).union(flare)
    return stand, shelf_z, jar_floor

def build_seat():
    """Old seat plus: walls 8 -> 12 mm, orphan magnet pocket at (0, 50) filled."""
    seat = cq.importers.importStep(str(ROOT / "cad/optional/grinder_adapter_seat.step"))
    # wall footprint from a slice through the walls
    walls = seat.intersect(cq.Workplane("XY").workplane(offset=2).rect(200, 200).extrude(1))
    ext = walls.faces(">Z").wires().toPending().extrude(4)
    ext = ext.translate((0, 0, 5))   # slice top is z=3: extrude to z=3..7, move up to z=8..12
    ext = ext.intersect(cq.Workplane("XY").workplane(offset=7.99).rect(200, 200).extrude(4.01))
    plug = cq.Workplane("XY").workplane(offset=-2.3).center(0, 50).circle(3.15).extrude(2.3)
    return seat.union(ext).union(plug)

def export(wp, name, flip=False):
    cq.exporters.export(wp, str(ROOT / f"cad/optional/{name}.step"))
    w = wp.rotate((0, 0, 0), (1, 0, 0), 180) if flip else wp
    bb = w.val().BoundingBox()
    w = w.translate((0, 0, -bb.zmin))
    cq.exporters.export(w, str(ROOT / f"print/optional/{name}.stl"), tolerance=0.02, angularTolerance=0.1)

if __name__ == "__main__":
    stand, shelf_z, jar_floor = build_stand()
    print(f"stand: jar floor z={jar_floor}, doser bottom z={shelf_z:.1f}, "
          f"nozzle tip z={shelf_z + NOZZLE_UP:.1f}, total with doser ~{shelf_z + 161:.0f} mm")
    export(stand, "stand")
    seat = build_seat()
    export(seat, "grinder_adapter_seat")
