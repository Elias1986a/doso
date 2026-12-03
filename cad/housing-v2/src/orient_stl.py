"""
Turns the housing STLs to their print side, in place, so each one opens in the slicer lying the right way.
Run after export_stl.json:   python3 cad/housing-v2/src/orient_stl.py
Angle = turn about the x axis in degrees; then the part is dropped onto z = 0.
"""
import math, struct
from pathlib import Path
OUT = Path(__file__).resolve().parents[3] / "print" / "housing-v2"
TURN = {"h01_stand": 0, "h03_head": 0, "h04_hopper": 0,      # print as they sit in the machine
        "h02_pad": 180, "h06_board_cover": 180, "h07_lid": 180,   # top face down
        "h05_hood": 225,                                     # top face down, pegs up
        "h08_screen_frame": 270,
        "h10_slide_bean_vault": 180}                         # plate down, spout up                             # board side down, pegs up
ALT = {"alt/h01_stand_usb_coupler": 0, "alt/h03_head_no_battery": 0, "alt/h06_board_cover_no_battery": 180,
       "alt/h10_slide_bean_vault_no_battery": 180}          # alternatives; turned only when run with --alt
import sys
if "--alt" in sys.argv: TURN = ALT
for name, deg in TURN.items():
    p = OUT / f"{name}.stl"
    if not p.exists(): continue; d = bytearray(p.read_bytes()); n = struct.unpack_from("<I", d, 80)[0]
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    zmin = 1e9
    for i in range(n):
        o = 84 + i * 50
        for k in range(4):
            x, y, z = struct.unpack_from("<3f", d, o + 12 * k)
            y, z = y * c - z * s, y * s + z * c
            struct.pack_into("<3f", d, o + 12 * k, x, y, z)
            if k: zmin = min(zmin, z)
    for i in range(n):
        o = 84 + i * 50
        for k in range(1, 4):
            x, y, z = struct.unpack_from("<3f", d, o + 12 * k)
            struct.pack_into("<3f", d, o + 12 * k, x, y, z - zmin)
    p.write_bytes(d)
    print(name, "turned", deg)
