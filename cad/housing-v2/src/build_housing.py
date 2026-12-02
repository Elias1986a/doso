"""
Doso housing v2: writes the SolidCraft command script for every printed part and
runs it headless.

Run from the repo root:   python3 cad/housing-v2/src/build_housing.py
Needs:                    SolidCraft (solidcraft-cli)

Writes cad/housing-v2/doso-housing-v2.sc and .step (all parts in assembled position).
x across (0 on the centre line), y front to back (0 on the outlet axis), z up from the table.

Numbers marked GUESS are not measured on real parts.
"""
import json, math, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
CLI = "/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli"

# ---------------------------------------------------------------- main sizes
W = 93.0; HW = W / 2            # outer width; set by the 86 mm disc
WALL = 2.4
IW = HW - WALL                  # inner half width, 44.1
YF, YR = -44.0, 85.0            # front and rear faces
BATTERY = "--no-battery" not in sys.argv
COUPLER = "--usb-coupler" in sys.argv      # alternative stand: rear USB through a 90 degree female-to-female coupler
# Without the 18 mm deep battery holder the motor plug J2 is the deepest thing behind the board (16 mm with its wires),
# so the board and the head's front wall can sit 4.5 mm nearer the pipe. The base keeps its length: the pad sets it.
DF = 0.0 if BATTERY else 4.5
YFH = YF + DF                   # front face of the head
HB = 16.0                       # base height
PAD_TOP = HB + 2.0              # pad stands 2 mm proud
ZH = 162.0                      # underside of the head: pad top + 136 mm bay + 8.2 mm rails
ZT = 276.0                      # top of the head
FLOOR = ZH + WALL               # head floor, top face
COL_Y = 50.0                    # front face of the column
ZC = ZH - 8.2                   # top of the column; the head's rails and rear block hang 8.2 mm below its floor
S = math.sqrt(0.5)
N = (0.0, S, S)                 # disc axis, pointing up and to the rear
U = (0.0, -S, S)                # up the slope of the plate (toward the front)
C = (0.0, 47.0, 199.0)          # disc centre on the plate's top face
BOARD_Y = YFH + 9.9              # front face of the board: wall 2.4 + screen 4.0 + frame 3.5
BOARD_Z = 168.0                 # bottom edge of the board

cmds = []
def add(command, **params): cmds.append({"command": command, "params": params})
def box(name, x0, y0, z0, x1, y1, z1, op="join", body=None, new=None):
    p = dict(corner=[x0, y0, z0], length=x1 - x0, width=y1 - y0, height=z1 - z0, name=name)
    if new: p.update(operation="new", body_name=new)
    else:   p.update(operation=op, targets=[body])
    add("solid.box", **p)
def cyl(name, base, d, h, op="join", body=None, new=None, axis=None):
    p = dict(base=list(base), diameter=d, height=h, name=name)
    if axis: p["axis"] = list(axis)
    if new: p.update(operation="new", body_name=new)
    else:   p.update(operation=op, targets=[body])
    add("solid.cylinder", **p)
def poly(name, plane, pts, offset=None):
    p = dict(plane=plane, name=name)
    if offset is not None: p["offset"] = offset
    add("sketch.create", **p)
    add("sketch.line", points=[list(q) for q in pts], closed=True)
    add("sketch.finish")
def extrude(name, sketch, dist, op="join", body=None, new=None, direction=None):
    p = dict(sketch=sketch, distance=dist, name=name)
    if direction: p["direction"] = direction
    if new: p.update(operation="new", body_name=new)
    else:   p.update(operation=op, targets=[body])
    add("solid.extrude", **p)
# Magnet seat with crush ribs, the way Kingpin's GRID project does it: the hole is bigger than the magnet and its edge
# is one smooth wave with 8 bumps. The bump tips are slightly tighter than the magnet, so they squash as it presses in
# and the scraped plastic goes into the low spots between them.
MAG_D, MAG_SLACK, MAG_SQUEEZE, MAG_BUMPS, MAG_DEPTH = 6.0, 0.5, 0.1, 8, 2.2    # wall 6.5 mm, across the tips 5.9 mm
def magnet_seat(name, body, x, y, z0, z1):
    """Wavy pocket from z0 (the open face) to z1."""
    r_out, r_tip = (MAG_D + MAG_SLACK) / 2, (MAG_D - MAG_SQUEEZE) / 2
    mid, amp, n = (r_out + r_tip) / 2, (r_out - r_tip) / 2, 96
    pts = [(x + (mid + amp * math.cos(MAG_BUMPS * t)) * math.cos(t), y + (mid + amp * math.cos(MAG_BUMPS * t)) * math.sin(t))
           for t in (2 * math.pi * i / n for i in range(n))]
    poly(f"{name} outline", "XY", [(round(px, 4), round(py, 4)) for px, py in pts], offset=z0)
    extrude(f"{name} pocket", f"{name} outline", abs(z1 - z0), "cut", body, direction="positive" if z1 > z0 else "negative")
def along(p, v, t): return tuple(a + b * t for a, b in zip(p, v))
def mirror2(f):
    for sx in (1, -1): f(sx)

# ================================================================ STAND (base + column, prints floor down)
box("Base block", -HW, YF, 0, HW, YR, HB, new="Stand")
box("Column", -HW, COL_Y, HB, HW, YR, ZC, body="Stand")
box("Pad well", -41, -41, 3, 41, 41, HB, "cut", "Stand")
box("Cell seat", -7, 13, 3, 7, 25, 5, body="Stand")                  # fixed end of the TAL221 (M3 threads, cable)
for sx in (1, -1):
    for sy in (1, -1):                                               # overload stops under the pad corners
        cyl(f"Overload stop {sx}{sy}", (33 * sx, 33 * sy, 3), 8, PAD_TOP - 3 - 3 - 0.8, body="Stand")   # 0.8 mm gap: GUESS
box("Column cavity", -IW, COL_Y + WALL, 4, IW, YR - WALL, ZC + 1, "cut", "Stand")
box("Cable tunnel", -6, 41, 4, 6, COL_Y + WALL, 11, "cut", "Stand")          # passes a JST PH 4 plug
# holder for the snap-off tab board (12 x 22 x 1.6, factory-soldered to the cell's 110 mm leads): it stands on its long
# edge beside the cell, in a slit 1.5 mm into the floor, plug pointing sideways
for i, y0 in enumerate((3, 26)): box(f"Tab holder {i}", 12, y0, 3, 18, y0 + 4, 9, body="Stand")
box("Tab slit", 14.1, 4.6, 1.5, 15.9, 28.4, 10, "cut", "Stand")
POSTS = [(sx * (IW - 3.5), y) for sx in (1, -1) for y in (COL_Y + WALL + 3.5, YR - WALL - 3.5)]
for i, (x, y) in enumerate(POSTS):
    box(f"Column post {i}", x - 3.5, y - 3.5, 4, x + 3.5, y + 3.5, ZH, body="Stand")      # top 8.2 mm is a peg into the head
if not COUPLER: box("Service opening", -30, 60, -1, 30, 78, 5, "cut", "Stand")     # open underneath: the rear USB socket goes in here
for sx in (1, -1):
    cyl(f"Cell screw {sx}", (3 * sx, 20, -1), 3.4, 7, "cut", "Stand")          # into the cell's M3 threads
    cyl(f"Cell screw head {sx}", (3 * sx, 20, -1), 6.2, 2.8, "cut", "Stand")
    cyl(f"Pad screw access {sx}", (3 * sx, -20, -1), 6.5, 5, "cut", "Stand")  # for the screws into the pad
if not COUPLER:
    # rear USB: recess for a magnetic nub, socket of a panel extension behind it. All GUESS: this is the stand as first printed.
    box("USB shroud", -10, 74.6, 4, 10, YR - WALL, 14, body="Stand")
    box("USB nub recess", -8, 76.6, 5.5, 8, YR + 1, 12.5, "cut", "Stand")
    box("USB socket slot", -4.6, 74, 7.3, 4.6, 77, 10.7, "cut", "Stand")
else:
    # Alternative (Kingpin, 2026-12-02): a 90 degree USB-C female-to-female coupler, short leg out the back, long leg up the
    # column. It comes up through the opening under the column, slides back between two spring arms and snaps in.
    CW, C_SHORT, C_LONG = 11.5, 14.1, 19.9        # measured by Kingpin: width, short leg, long leg
    CT = 7.0                                      # GUESS: thickness of each leg, not measured
    ZB, PLAY = 4.5, 0.2                           # underside of the coupler; play each side
    hw = CW / 2 + PLAY
    box("Service opening", -30, 52.6, -1, 30, 80, 5, "cut", "Stand")
    box("Coupler opening", -hw, YR - WALL - 1, ZB - PLAY, hw, YR + 1, ZB + CT + PLAY, "cut", "Stand")
    for sx in (1, -1):
        box(f"Coupler arm {sx}", min(hw * sx, (hw + 1.2) * sx), 69.5, 0, max(hw * sx, (hw + 1.2) * sx), YR - WALL, ZB + CT, body="Stand")
        box(f"Coupler ledge {sx}", min((hw - 1.0) * sx, hw * sx), 71.5, 0, max((hw - 1.0) * sx, hw * sx), 80, ZB - 0.1, body="Stand")
        box(f"Coupler hook {sx}", min((hw - 0.6) * sx, hw * sx), 69.5, ZB, max((hw - 0.6) * sx, hw * sx), YR - C_SHORT - 0.2, ZB + CT, body="Stand")
        add("solid.chamfer", edges=[[(hw - 0.6) * sx, 69.5, ZB + CT / 2]], distance=0.5, body="Stand", name=f"Coupler hook lead-in {sx}")
    box("Coupler short leg", -CW / 2, YR - C_SHORT, ZB, CW / 2, YR, ZB + CT, new="Coupler")
    box("Coupler long leg", -CW / 2, YR - C_SHORT, ZB, CW / 2, YR - C_SHORT + CT, ZB + C_LONG, body="Coupler")
    add("appearance.assign", bodies=["Coupler"], color="#33373d")

# ================================================================ PAD (prints top face down) and base cover
box("Pad plate", -40, -40, PAD_TOP - 3, 40, 40, PAD_TOP, new="Pad")
box("Pad boss", -7, -24, 11, 7, -16, PAD_TOP - 3, body="Pad")
for sx in (1, -1): cyl(f"Pad pilot {sx}", (3 * sx, -20, 10.9), 2.6, 6, "cut", "Pad")

# ================================================================ HEAD (prints floor down)
box("Head block", -HW, YFH, ZH, HW, YR, ZT, new="Head")
box("Head cavity", -IW, YFH + WALL, FLOOR, IW, YR - WALL, ZT + 1, "cut", "Head")
cyl("Outlet hole", (0, 0, ZC - 1), 20.6, 20, "cut", "Head")                    # the pipe ends on the floor; this hole carries on from its bore
# Socket for the pipe: the collar drops 3.5 mm into this ring with 0.15 mm play a side, guided in by a 45 degree lead-in.
# It does the job of a stub through the floor, but leaves the piece with a flat bottom so it prints without support.
SOCKET_H = 3.5
cyl("Pipe socket", (0, 0, FLOOR), 39, SOCKET_H, body="Head")
cyl("Pipe socket bore", (0, 0, FLOOR), 32.3, SOCKET_H + 1, "cut", "Head")
add("solid.chamfer", edges=[[16.15, 0, FLOOR + SOCKET_H]], distance=1.2, body="Head", name="Pipe socket lead-in")
# rails for the slide-on adapters and the block that sits on the column, all part of the head.
# Printed floor down on these: the floor between the rails is a 52 mm bridge, 8.2 mm above the bed.
RAIL_HW = 26.0        # half the gap between the rails: the floor above it is a 52 mm bridge, shorter than the screen window's
box("Column seat", -HW, COL_Y, ZC, HW, YR, ZH, body="Head")
for sx in (1, -1):
    box(f"Rail skirt {sx}", min(RAIL_HW * sx, HW * sx), YFH, ZC, max(RAIL_HW * sx, HW * sx), COL_Y, ZH, body="Head")
    box(f"Rail ledge {sx}", min((RAIL_HW - 3.5) * sx, RAIL_HW * sx), YFH, ZC, max((RAIL_HW - 3.5) * sx, RAIL_HW * sx), COL_Y, ZC + 3, body="Head")
box("Cable opening", -28, 58, ZC - 1, 28, 73, FLOOR + 1, "cut", "Head")
for i, (x, y) in enumerate(POSTS):
    box(f"Peg socket {i}", x - 3.7, y - 3.7, ZC - 1, x + 3.7, y + 3.7, ZH, "cut", "Head")       # 0.2 mm play all round
# The head is held by two M3 screws through its rear face into the two rear pegs. They are reachable from outside
# with everything assembled, and they hold the rear down, which is where the overhanging head pulls up.
JOINT_Z = ZC + 4.1
for sx in (1, -1):
    x = POSTS[1][0] * sx
    cyl(f"Joint screw hole {sx}", (x, YR + 1, JOINT_Z), 3.4, WALL + 2, "cut", "Head", axis=(0, -1, 0))
    cyl(f"Joint screw head recess {sx}", (x, YR + 1, JOINT_Z), 6.2, 2.2, "cut", "Head", axis=(0, -1, 0))
    cyl(f"Joint screw pilot {sx}", (x, YR - WALL + 0.1, JOINT_Z), 2.6, 7, "cut", "Stand", axis=(0, -1, 0))
for sx in (1, -1):
    x0, x1 = (30, IW) if sx > 0 else (-IW, -30)
    box(f"Board shelf {sx}", x0, YFH + WALL, FLOOR, x1, -22 + DF, BOARD_Z, body="Head")              # bottom edge of the board sits here
    box(f"Board front stop {sx}", x0, YFH + WALL, BOARD_Z, x1, BOARD_Y, BOARD_Z + 4, body="Head")
    box(f"Board keeper bump {sx}", min(30 * sx, 40 * sx), BOARD_Y + 1.8, BOARD_Z, max(30 * sx, 40 * sx), BOARD_Y + 2.8, BOARD_Z + 0.6, body="Head")
    g0, g1 = (40.5, IW) if sx > 0 else (-IW, -40.5)                                           # side guides; 0.5 mm play
    if sx > 0:                                                                               # gap for the screen cable at the notch
        box("Board guide R low", g0, BOARD_Y, BOARD_Z, g1, -22 + DF, BOARD_Z + 27, body="Head")
        box("Board guide R high", g0, BOARD_Y, BOARD_Z + 46, g1, -22 + DF, BOARD_Z + 90, body="Head")
        add("solid.chamfer", edges=[[40.5, (BOARD_Y - 22 + DF) / 2, BOARD_Z + 46]], distance=3.5, body="Head", name="Board guide R high slope")   # no ledge to droop
    else:
        box("Board guide L", g0, BOARD_Y, BOARD_Z, g1, -22 + DF, BOARD_Z + 90, body="Head")
    b0, b1 = (36.1, IW) if sx > 0 else (-IW, -36.1)
    box(f"Cover magnet boss {sx}", b0, YFH + WALL, 262, b1, -34.3 + DF, ZT, body="Head")
    add("solid.chamfer", edges=[[36.1 * sx, -38.3 + DF, 262]], distance=7.9, body="Head", name=f"Cover magnet boss gusset {sx}")
    magnet_seat(f"Cover magnet {sx}", "Head", 40.1 * sx, -38.3 + DF, ZT, ZT - MAG_DEPTH)
# screen window: the module's viewing area (57.01 x 29.49) plus 0.25 all round. The module is drawn turned 180 degrees
# (plug toward the board's cable notch), so the viewing area sits 3.93 mm below the module's centre.
MOD_ZC = BOARD_Z + (29.5 + 69.0) / 2
WIN_ZC = MOD_ZC - 3.93
box("Screen window", -28.75, YFH - 1, WIN_ZC - 15, 28.75, YFH + WALL + 1, WIN_ZC + 15, "cut", "Head")
KNOB_Z = BOARD_Z + 14
cyl("Knob hole", (0, YFH - 1, KNOB_Z), 9.5, 5, "cut", "Head", axis=(0, 1, 0))
cyl("Knob recess", (0, YFH - 1, KNOB_Z), 24, 2.2, "cut", "Head", axis=(0, 1, 0))     # shaft stands 5.1 mm proud of the face
# rails that carry the hopper piece along both side walls; it lowers in and stays by its own weight, no screws
UND = lambda y: 241.76 - y                                                        # underside of the plate
for sx in (1, -1):
    off = 41.1 if sx > 0 else -IW
    poly(f"Hopper rail profile {sx}", "YZ", [(6, UND(6)), (72, UND(72)), (72, UND(72) - 4), (6, UND(6) - 4)], offset=off)
    extrude(f"Hopper rail {sx}", f"Hopper rail profile {sx}", 3, body="Head")

# ================================================================ HOPPER PIECE (prints plate down): plate, flush disc surround, pipe
TOP = lambda y: 253.778 - y                                                       # surface level with the top of the disc
poly("Hopper profile", "YZ", [(4.4, TOP(4.4)), (4.4, ZT), (2, ZT), (2, UND(2)), (77.36, FLOOR), (82.5, FLOOR), (82.5, TOP(82.5))])
extrude("Hopper plate and partition", "Hopper profile", 87.8, new="Hopper", direction="symmetric")
# ramps in the two low corners so no bean rests out of reach of the pockets
poly("Corner ramp profile", "XZ", [(-43.9, -FLOOR), (-43.9, -219.9), (0, -176), (43.9, -219.9), (43.9, -FLOOR)], offset=47)
extrude("Corner ramps", "Corner ramp profile", 35.5, new="Ramps")
poly("Ramp trim below", "YZ", [(40, 150), (40, TOP(40)), (TOP(0) - 150, 150)])
extrude("Ramps trimmed to the plate", "Ramp trim below", 100, "cut", "Ramps", direction="symmetric")
poly("Ramp trim above", "YZ", [(40, 192), (40, 300), (90, 300), (90, 242)])
extrude("Ramps trimmed to the lower half", "Ramp trim above", 100, "cut", "Ramps", direction="symmetric")
add("solid.combine", target="Hopper", tools=["Ramps"], operation="join", touching="one_body", name="Ramps joined")
cyl("Disc recess", C, 88, 80, "cut", "Hopper", axis=N)
cyl("Motor pilot hole", along(C, N, -4), 22.4, 6, "cut", "Hopper", axis=N)
for a in (1, -1):
    for b in (1, -1):
        p = along((15.5 * a, C[1], C[2]), U, 15.5 * b)
        cyl(f"Motor screw hole {a}{b}", along(p, N, -4), 3.4, 6, "cut", "Hopper", axis=N)
# The disc's 12 pockets are notches in its rim: 15 mm wide, from 34.2 mm radius out to the rim at 43 (read from 07_disc.step).
# The drop hole in the plate is that shape and no bigger; the pipe widens to 20 mm below it.
POCKET_R0, POCKET_R1, POCKET_W = 34.0, 43.5, 15.0
H = along(C, U, (POCKET_R0 + POCKET_R1) / 2)                                     # drop hole, at the top of the pocket circle
add("sketch.create", plane="YZ", name="Chute path")
RHO = 28.0
by = RHO * (1 - S); straight = H[1] - by
B = (by, H[2] - straight); E = (0.0, B[1] - RHO * S)
add("sketch.line", points=[[H[1], H[2]], list(B)])
add("sketch.arc.tangent", start="l1.end", end=list(E))
add("sketch.line", points=["a1.end", [0, FLOOR]])                           # ends flat on the head floor, so the piece prints standing with no support
add("sketch.finish")
add("sketch.create", plane=dict(origin=list(H), x_dir=[1, 0, 0], y_dir=list(U)), name="Chute section")
add("sketch.circle.center", center=[0, 0], radius=12)
add("sketch.circle.center", center=[0, 0], radius=10)
add("sketch.finish")
for nm, pt, op in (("Chute pipe", [11, 0], "join"), ("Chute bore", [0, 0], "cut")):
    add("solid.sweep", sketch="Chute section", profiles=[{"point": pt}], path_sketch="Chute path", path=["l1", "a1", "l2"],
        operation=op, targets=["Hopper"], name=nm)
cyl("Plate under the drop hole", along(H, N, -3), 24, 3, body="Hopper", axis=N)
add("sketch.create", plane=dict(origin=list(H), x_dir=[1, 0, 0], y_dir=list(U)), name="Drop hole")
add("sketch.rectangle.center", center=[0, 0], corner=[POCKET_W / 2, (POCKET_R1 - POCKET_R0) / 2])
add("sketch.finish")
extrude("Drop hole, pocket shaped", "Drop hole", 8, "cut", "Hopper", direction="symmetric")
for sx in (1, -1): cyl(f"Hood peg socket {sx}", along(along((15 * sx, C[1], C[2]), U, 52), N, 1.4), 3.2, 4.2, "cut", "Hopper", axis=N)
cyl("Pipe collar", (0, 0, FLOOR), 32, 3.5, body="Hopper")
cyl("Pipe collar bore", (0, 0, FLOOR), 20, 4.5, "cut", "Hopper")
add("solid.chamfer", edges=[[16, 0, FLOOR]], distance=0.6, body="Hopper", name="Pipe collar entry")
for sx in (1, -1):
    box(f"Lid magnet boss {sx}", min(30 * sx, 38 * sx), 4.4, 266, max(30 * sx, 38 * sx), 11.8, ZT, body="Hopper")
    add("solid.chamfer", edges=[[34 * sx, 11.8, 266]], distance=7.3, body="Hopper", name=f"Lid magnet boss gusset {sx}")   # prints without support
    magnet_seat(f"Lid magnet {sx}", "Hopper", 34 * sx, 7.7, ZT, ZT - MAG_DEPTH)

# ================================================================ HOOD (prints flat): roof over the top of the disc
# With the hopper full, beans lie over the drop hole. The hood lets only the bean inside a pocket reach it.
add("sketch.create", plane=dict(origin=list(along(C, N, 5.5)), x_dir=[1, 0, 0], y_dir=list(U)), name="Hood outline")
add("sketch.rectangle.two_point", p0=[-24, 20], p1=[24, 58])
add("sketch.finish")
# The pockets are 5 mm deep (the disc's thickness) and a bean is 4 to 7 mm thick, so a fat bean stands up to 2 mm proud.
# HOOD_GAP lets it pass and still stops a second bean riding on top. GUESS: tune on the first print.
HOOD_GAP = 2.5
extrude("Hood plate", "Hood outline", 5, new="Hood", direction="negative")
cyl("Hood clearance over the disc", along(C, N, 5.4), 89, HOOD_GAP + 0.1, "cut", "Hood", axis=N)
add("solid.chamfer", edges=[list(along(along(C, U, 20), N, 5.5 + HOOD_GAP))], distance=2, body="Hood", name="Hood entry slope")
for sx in (1, -1): cyl(f"Hood peg {sx}", along(along((15 * sx, C[1], C[2]), U, 52), N, 1.6), 3.0, 4.0, body="Hood", axis=N)   # push fit, no screws

# ================================================================ COVERS (print top face down) and screen frame
box("Board cover plate", -HW, YFH, ZT, HW, 3.2, ZT + 3, new="BoardCover")
box("Board cover lip", -43.9, -0.4, ZT - 4, 43.9, 1.8, ZT, body="BoardCover")
for sx in (1, -1):
    box(f"Board lock finger {sx}", min(30 * sx, 40 * sx), BOARD_Y + 1.7, BOARD_Z + 91, max(30 * sx, 40 * sx), -22.6 + DF, ZT, body="BoardCover")
    magnet_seat(f"Board cover magnet {sx}", "BoardCover", 40.1 * sx, -38.3 + DF, ZT, ZT + MAG_DEPTH)
box("Lid plate", -HW, 3.2, ZT, HW, YR, ZT + 3, new="Lid")
box("Lid front lip", -29, 4.6, ZT - 4, 29, 6.6, ZT, body="Lid")
box("Lid rear lip", -43.9, YR - WALL - 2.2, ZT - 4, 43.9, YR - WALL - 0.2, ZT, body="Lid")
for sx in (1, -1): magnet_seat(f"Lid top magnet {sx}", "Lid", 34 * sx, 7.7, ZT, ZT + MAG_DEPTH)
# screen frame: holds the Waveshare module 3.5 mm off the board, screwed to the board's two top mounting holes
FY0, FY1 = YFH + WALL + 4.0, BOARD_Y
box("Screen frame ring", -30.75, FY0, MOD_ZC - 19.75, 30.75, FY1, MOD_ZC + 19.75, new="ScreenFrame")
box("Screen frame opening", -24.75, FY0 - 1, MOD_ZC - 13.75, 24.75, FY1 + 1, MOD_ZC + 13.75, "cut", "ScreenFrame")
box("Screen plug relief", 22, FY0 - 1, MOD_ZC - 9, 31, FY1 + 1, MOD_ZC + 7, "cut", "ScreenFrame")     # GUESS: plug position scaled from the drawing
for sx in (1, -1):
    for sz in (1, -1):
        cyl(f"Screen peg {sx}{sz}", (27.75 * sx, FY0, MOD_ZC + 16.25 * sz), 2.3, 2.5, body="ScreenFrame", axis=(0, -1, 0))
    box(f"Screen frame ear {sx}", min(14 * sx, 40 * sx), YFH + WALL, MOD_ZC + 19.75 - 0.01, max(14 * sx, 40 * sx), FY1, BOARD_Z + 90, body="ScreenFrame")
    cyl(f"Holder post relief {sx}", (27.6 * sx, FY1 + 0.1, BOARD_Z + 72.5), 4, 2.4, "cut", "ScreenFrame", axis=(0, -1, 0))
    cyl(f"Holder pin relief {sx}", (35.8 * sx, FY1 + 0.1, BOARD_Z + 72.5), 4, 2.6, "cut", "ScreenFrame", axis=(0, -1, 0))
    cyl(f"Ear pilot {sx}", (36.5 * sx, FY1 + 0.1, BOARD_Z + 86.5), 2.6, 7, "cut", "ScreenFrame", axis=(0, -1, 0))

# ================================================================ bought parts, for the fit check only
REF = ["LoadCell", "TabBoard", "Board", "Battery", "Screen", "Knob", "Disc", "Motor", "Slide", "Cup"]
box("Load cell TAL221", -6, -23.5, 5, 6, 23.5, 11, new="LoadCell")
box("Tab board", 14.2, 5, 1.5, 15.8, 27, 13.5, new="TabBoard")
box("Main board", -40, BOARD_Y, BOARD_Z, 40, BOARD_Y + 1.6, BOARD_Z + 90, new="Board")
if BATTERY: box("18650 holder", -38.5, BOARD_Y + 1.6, BOARD_Z + 62.15, 38.5, BOARD_Y + 19.6, BOARD_Z + 82.85, new="Battery")
box("OLED module", -30.75, YFH + WALL, MOD_ZC - 19.75, 30.75, FY0, MOD_ZC + 19.75, new="Screen")
cyl("Knob shaft", (0, BOARD_Y, KNOB_Z), 6, 15, new="Knob", axis=(0, -1, 0))
cyl("Knob cap", (0, YFH + 0.7, KNOB_Z), 22, 9, body="Knob", axis=(0, -1, 0))
cyl("Disc 86 mm", along(C, N, 0.5), 86, 5, new="Disc", axis=N)
# the existing disc (cad/07_disc.step): 12 pockets cut into the rim, and a hub for the motor shaft
cyl("Disc hub", along(C, N, 5.5), 16, 11, body="Disc", axis=N)
add("sketch.create", plane=dict(origin=list(along(C, N, 0.5)), x_dir=[1, 0, 0], y_dir=list(U)), name="Disc pockets")
for k in range(12):
    t = math.radians(90 + 30 * k); r = (math.cos(t), math.sin(t)); q = (-r[1], r[0])
    add("sketch.line", points=[[r[0] * rr + q[0] * w, r[1] * rr + q[1] * w] for rr, w in ((34.2, -7.5), (46, -7.5), (46, 7.5), (34.2, 7.5))], closed=True)
add("sketch.finish")
extrude("Disc pockets cut", "Disc pockets", 12, "cut", "Disc", direction="symmetric")
add("sketch.create", plane=dict(origin=list(along(C, N, -3)), x_dir=[1, 0, 0], y_dir=list(U)), name="Motor face")
add("sketch.rectangle.center", center=[0, 0], corner=[21.15, 21.15])
add("sketch.finish")
extrude("Motor 17HS08", "Motor face", 21.5, new="Motor")
cyl("Motor shaft", along(C, N, -3), 5, 20, body="Motor", axis=N)          # GUESS: 20 mm shaft; the hub's grub screws sit 14.5 mm up it
cyl("Disc bore", along(C, N, -1), 5.2, 20, "cut", "Disc", axis=N)
# Slide-on adapter for a dose tube: a plate that rides on the head's rails with a short spout under the outlet.
# Sized for the Craiglyn Bean Vault (GUESS from the maker's page: 125 mm tall, 32.5 mm across). Prints plate down.
TUBE_H = 125.0
SPOUT_TIP = PAD_TOP + TUBE_H + 3                                     # 3 mm of air above the tube's rim
box("Slide plate", -(RAIL_HW - 0.3), YFH, ZH - 4.9, RAIL_HW - 0.3, COL_Y - 0.3, ZH - 1.9, new="Slide")
box("Slide finger tab", -15, YFH - 8, ZH - 4.9, 15, YFH, ZH - 1.9, body="Slide")
cyl("Slide spout", (0, 0, SPOUT_TIP), 24.6, ZH - 4.9 - SPOUT_TIP + 0.5, body="Slide")
cyl("Slide bore", (0, 0, SPOUT_TIP - 1), 20.6, ZH - SPOUT_TIP + 2, "cut", "Slide")
cyl("Tube for scale", (0, 0, PAD_TOP), 32.5, TUBE_H, new="Cup")

COLORS = {"#e9e4da": ["Stand", "Head", "Lid", "BoardCover"], "#c9772e": ["Hopper"], "#f2c14e": ["Disc"],
          "#33373d": ["Motor", "Knob"], "#1f7a4d": ["Board", "TabBoard"], "#101418": ["Screen"],
          "#8a8f98": ["Pad"], "#c43c3c": ["LoadCell"], "#5aa9a3": ["Slide"], "#d9a441": ["ScreenFrame", "Hood"]}
for col, bodies in COLORS.items(): add("appearance.assign", bodies=bodies, color=col)
add("appearance.assign", bodies=["Cup"], color="#ffffff", opacity=0.25)
if BATTERY: add("appearance.assign", bodies=["Battery"], color="#2f6fb5")
if "--see-through" in sys.argv: add("appearance.assign", bodies=["Stand", "Head", "Lid", "BoardCover"], color="#e9e4da", opacity=0.3)
EXPLODED = "--exploded" in sys.argv
if EXPLODED:                                   # picture only: parts pulled apart, written to its own file
    mv = lambda bodies, t: add("solid.move", bodies=bodies, translate=list(t))
    mv(["Pad"], (0, 0, 28)); mv(["LoadCell", "TabBoard"], (0, 0, 12))
    mv(["Slide"], (0, -80, 50)); mv(["Head"], (0, 0, 50))
    mv(["Hopper"], (0, 0, 175)); mv(["Motor"], (0, 0, 175)); mv(["Disc"], along((0, 0, 175), N, 28)); mv(["Hood"], along((0, 0, 175), N, 60))
    mv(["Board", "Battery"] if BATTERY else ["Board"], (0, -75, 50)); mv(["ScreenFrame"], (0, -95, 50)); mv(["Screen"], (0, -112, 50)); mv(["Knob"], (0, -125, 50))
    mv(["BoardCover"], (0, -20, 255)); mv(["Lid"], (0, 20, 262))
    add("browser.visibility", visible=False, items=["Cup"])
add("browser.visibility", visible=False, folder="sketches")
add("browser.visibility", visible=False, folder="origin")
add("inspect.interference")

if __name__ == "__main__":
    script = OUT / "src" / "housing.json"
    script.write_text(json.dumps({"commands": cmds}, indent=1))
    res = OUT / "src" / "last-run.json"
    name = "doso-housing-v2" + ("" if BATTERY else "-no-battery") + ("-usb-coupler" if COUPLER else "") + ("-exploded" if EXPLODED else "")
    r = subprocess.run([CLI, "run", str(script), "--save", str(OUT / f"{name}.sc"), "--out", str(OUT / f"{name}.step"),
                        "--quiet", "--results", "--json-out", str(res)], capture_output=True, text=True)
    print("exit", r.returncode); print(r.stderr[-1500:])
    try:
        d = json.loads(res.read_text())
        if isinstance(d, dict) and "error" in d: print("ERROR", json.dumps(d["error"])[:800])
        last = (d if isinstance(d, list) else d.get("results", [{}]))[-1]
        if "interferences" in last:
            print("interferences:", last["count"])
            for i in last["interferences"]: print("  ", i.get("a"), i.get("b"), round(i.get("volume_mm3", 0), 2))
    except Exception as e: print("no result file", e)
