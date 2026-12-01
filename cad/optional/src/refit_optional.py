"""
Optional stand and grinder adapter seat for the current base, which has the
15 mm cellar tray (09_cellar_tray) under it.

The stand is a fixed frame plus two small parts you swap per jar:
  stand_locator_<jar>  drops into the plate and holds the jar under the outlet
  stand_slide_<jar>    funnel on a plate that slides in from the front, just under
                       the doser's outlet. Pull it out and beans fall straight into a cup
Add your container to CONTAINERS, run the script, print the small parts.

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

# ---------------------------------------------------------------- containers
# One funnel slide is written per entry: stand_slide_<name>. Its spout is cut to
# length so it ends TIP_GAP above a container `h` mm tall standing on the plate.
# Give `od` as well to get a matching jar locator, stand_locator_<name>.
# Add your own container here and rerun.
CONTAINERS = [
    # Craiglyn Bean Vault. GUESS: their page says "a little over 32 mm" across and
    # "125 mm" tall (not clear if that includes the cap) and gives no mouth size.
    dict(name="bean_vault", h=125.0, od=32.5),
    # Generic lengths for cups and jars of about this height, no locator.
    dict(name="h100", h=100.0),
    dict(name="h080", h=80.0),
    dict(name="h060", h=60.0),
]
TIP_GAP = 3.0           # GUESS: air between funnel tip and container rim, so it slides out the front
LOCATOR_CLEAR = 0.8     # GUESS: diametral clearance in the jar locator (PETG)
LOCATOR_H = 6.0         # height of the horseshoe that holds the jar
LOCATOR_WALL = 2.5

# ---------------------------------------------------------------- funnel slide
SLIDE_HALF_W = 50.0     # plate is 100 mm wide and rides on two ledges inside the spine
SLIDE_T = 3.0
SLIDE_FRONT_X = 40.0    # front edge; the last few mm carry a finger tab
SLIDE_PLAY = 0.3        # GUESS: clearance each side and above (PETG)
LEDGE_IN = 46.0         # ledges reach in to y = +-46, so the plate bears on 4 mm each side
FUNNEL_TOP_R = 14.0     # just over the cellar tray bore (13.5) so beans meet no ledge
FUNNEL_TIP_ID = 18.0    # same as the carrier nozzle; beans never meet a narrower hole
FUNNEL_WALL = 1.6
FUNNEL_CONE_L = 10.0    # cone from FUNNEL_TOP_R down to the tip bore

# ---------------------------------------------------------------- stand frame
# Layout copied from the original stand.step.
CLEAR_H = 150.0         # GUESS: room from the plate top to the doser shelf, for jar + funnel
PLATE_R = 62.0
PLATE_T = 6.0
SOCKET_R = 30.3         # pocket in the plate that takes a swappable jar locator
SOCKET_D = 3.0
KEY_W = 6.0             # tab at the back of the locator so it can't turn
SPINE_R_IN, SPINE_R_OUT = 56.5, 59.5
SPINE_HALF_GAP_DEG = 75.0   # spine and top ring are open across the front (+x), +-75 deg
RING_R_OUT = 62.2
SHELF_T = 5.4               # ring the doser sits on
LIP_H = 5.0                 # lip that hugs the cellar tray (tray is 15 mm tall)
LIP_R_IN = 59.8             # 0.3 mm radial clearance on the 59.5 mm tray, as before

def c_sector(r_in, r_out, z0, z1, half_gap_deg=SPINE_HALF_GAP_DEG):
    """Annular wall from z0 to z1, open across the front (+x) by +-half_gap_deg."""
    ring = (cq.Workplane("XY").workplane(offset=z0)
            .circle(r_out).circle(r_in).extrude(z1 - z0))
    L = 200
    a = math.radians(half_gap_deg)
    wedge = (cq.Workplane("XY").workplane(offset=z0 - 1)
             .polyline([(0, 0), (L * math.cos(a), L * math.sin(a)),
                        (L, L * math.sin(a)), (L, -L * math.sin(a)),
                        (L * math.cos(a), -L * math.sin(a))]).close()
             .extrude(z1 - z0 + 2))
    return ring.cut(wedge)

SHELF_Z = PLATE_T + CLEAR_H          # top of the shelf = doser's bottom face
DOSER_Z = SHELF_Z
SLIDE_TOP = SHELF_Z - SLIDE_PLAY     # slide plate runs just under the doser
LEDGE_TOP = SLIDE_TOP - SLIDE_T - SLIDE_PLAY

def key(r0, r1, z0, h, grow=0.0):
    return (cq.Workplane("XY").workplane(offset=z0)
            .center(-(r0 + r1) / 2, 0).rect(r1 - r0, KEY_W + grow).extrude(h))

def build_stand():
    """Fixed frame. Jar-specific parts are the locator and the funnel."""
    plate = cq.Workplane("XY").circle(PLATE_R).extrude(PLATE_T)
    plate = plate.cut(cq.Workplane("XY").workplane(offset=PLATE_T - SOCKET_D)
                      .circle(SOCKET_R).extrude(SOCKET_D + 1))
    plate = plate.cut(key(SOCKET_R - 1, SOCKET_R + 4.3, PLATE_T - SOCKET_D, SOCKET_D + 1, grow=0.4))
    spine = c_sector(SPINE_R_IN, SPINE_R_OUT, PLATE_T - 0.01, SHELF_Z - SHELF_T + 2.5)
    top = (cq.Workplane("XZ")
           .polyline([(SPINE_R_IN, SHELF_Z - SHELF_T - 2.5), (SPINE_R_OUT, SHELF_Z - SHELF_T - 2.5),
                      (RING_R_OUT, SHELF_Z - SHELF_T), (RING_R_OUT, SHELF_Z + LIP_H),
                      (LIP_R_IN, SHELF_Z + LIP_H), (LIP_R_IN, SHELF_Z),
                      (SPINE_R_IN, SHELF_Z)]).close()
           .revolve(360, (0, 0, 0), (0, 1, 0)))
    top = top.intersect(c_sector(0.1, 80, -10, 400))
    # two ledges inside the spine that the funnel slide rides on, chamfered 45 deg below
    d = SPINE_R_IN + 0.5 - LEDGE_IN
    prof = [(LEDGE_IN, LEDGE_TOP), (LEDGE_IN + d, LEDGE_TOP),
            (LEDGE_IN + d, LEDGE_TOP - 3 - d), (LEDGE_IN, LEDGE_TOP - 3)]
    bar = cq.Workplane("YZ").polyline(prof).close().extrude(60, both=True)
    inside = cq.Workplane("XY").workplane(offset=LEDGE_TOP - 40).circle(SPINE_R_IN + 0.5).extrude(60)
    front = cq.Workplane("XY").workplane(offset=LEDGE_TOP - 40).center(-50 + 7.5, 0).rect(115, 200).extrude(60)  # x <= 15
    ledge = bar.intersect(inside).intersect(front)
    ledges = ledge.union(ledge.mirror("XZ"))
    return plate.union(spine).union(top).union(ledges)

def build_locator(od):
    """Drops into the plate socket. Horseshoe open to the front so the jar slides in."""
    z0 = PLATE_T - SOCKET_D
    r_in = (od + LOCATOR_CLEAR) / 2
    assert r_in + LOCATOR_WALL < SOCKET_R, "jar too wide for the plate socket"
    disc = cq.Workplane("XY").workplane(offset=z0).circle(SOCKET_R - 0.3).extrude(SOCKET_D)
    disc = disc.union(key(SOCKET_R - 1.3, SOCKET_R + 4.0, z0, SOCKET_D))
    shoe = (cq.Workplane("XY").workplane(offset=PLATE_T)
            .circle(r_in + LOCATOR_WALL).circle(r_in).extrude(LOCATOR_H))
    shoe = shoe.cut(cq.Workplane("XY").workplane(offset=PLATE_T - 1)
                    .center(50, 0).rect(100, 2 * r_in).extrude(LOCATOR_H + 2))
    return disc.union(shoe)

def build_slide(h):
    """Plate that slides in from the front on the ledges, with the funnel under it.
    Its rear corners stop against the spine when the funnel is centred under the outlet."""
    hw = SLIDE_HALF_W
    rear_x = -math.sqrt((SPINE_R_IN - 0.1) ** 2 - (hw - SLIDE_PLAY) ** 2)
    z0 = SLIDE_TOP - SLIDE_T
    plate = (cq.Workplane("XY").workplane(offset=z0)
             .center((rear_x + SLIDE_FRONT_X) / 2, 0).rect(SLIDE_FRONT_X - rear_x, 2 * hw - 2 * SLIDE_PLAY)
             .extrude(SLIDE_T))
    tab = (cq.Workplane("XY").workplane(offset=z0 - 6)
           .center(SLIDE_FRONT_X - 1.5, 0).rect(3, 40).extrude(6))
    body = plate.union(tab)
    tip_z = PLATE_T + h + TIP_GAP
    drop = z0 - tip_z
    assert drop >= FUNNEL_CONE_L, f"container too tall for this stand: raise CLEAR_H by {FUNNEL_CONE_L - drop:.1f} mm"
    r_tip, w = FUNNEL_TIP_ID / 2, FUNNEL_WALL
    outer = [(0, z0 + 0.01), (FUNNEL_TOP_R + w, z0 + 0.01), (r_tip + w, z0 - FUNNEL_CONE_L), (r_tip + w, tip_z), (0, tip_z)]
    inner = [(0, SLIDE_TOP + 1), (FUNNEL_TOP_R, SLIDE_TOP + 1), (FUNNEL_TOP_R, z0), (r_tip, z0 - FUNNEL_CONE_L), (r_tip, tip_z - 1), (0, tip_z - 1)]
    rev = lambda pts: cq.Workplane("XZ").polyline(pts).close().revolve(360, (0, 0, 0), (0, 1, 0))
    return body.union(rev(outer)).cut(rev(inner))

def build_blank():
    """Flat disc that fills the plate socket when a cup stands there instead of a jar."""
    z0 = PLATE_T - SOCKET_D
    disc = cq.Workplane("XY").workplane(offset=z0).circle(SOCKET_R - 0.3).extrude(SOCKET_D)
    return disc.union(key(SOCKET_R - 1.3, SOCKET_R + 4.0, z0, SOCKET_D))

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
    print(f"stand: plate top z={PLATE_T}, shelf z={SHELF_Z}, doser bottom z={DOSER_Z}, "
          f"total with doser ~{DOSER_Z + 161:.0f} mm")
    export(build_stand(), "stand")
    for c in CONTAINERS:
        spout = SLIDE_TOP - SLIDE_T - PLATE_T - c["h"] - TIP_GAP
        print(f"{c['name']}: rim z={PLATE_T + c['h']}, spout {spout:.1f} mm below the slide plate")
        export(build_slide(c["h"]), f"stand_slide_{c['name']}", flip=True)
        if c.get("od"):
            export(build_locator(c["od"]), f"stand_locator_{c['name']}")
    export(build_blank(), "stand_locator_blank")
    export(build_seat(), "grinder_adapter_seat")
