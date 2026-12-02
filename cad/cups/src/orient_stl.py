"""
Puts the cup STLs on their print side, in place: centred, standing on z = 0. Run after export_stl.json.
Cups print foot down as drawn. Inserts are turned over: plate down, spout up.
"""
import math, struct
from pathlib import Path
OUT = Path(__file__).resolve().parents[3] / "print" / "cups"
TURN = {"c01_cup_20g": 0, "c02_cup_60g": 0, "c03_slide_cup_20g": 180, "c04_slide_cup_60g": 180}
for name, deg in TURN.items():
    p = OUT / f"{name}.stl"; d = bytearray(p.read_bytes()); n = struct.unpack_from("<I", d, 80)[0]
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    lo, hi = [1e9] * 3, [-1e9] * 3
    for i in range(n):
        o = 84 + i * 50
        for k in range(4):
            x, y, z = struct.unpack_from("<3f", d, o + 12 * k)
            y, z = y * c - z * s, y * s + z * c
            struct.pack_into("<3f", d, o + 12 * k, x, y, z)
            if k:
                for j, v in enumerate((x, y, z)): lo[j] = min(lo[j], v); hi[j] = max(hi[j], v)
    shift = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])
    for i in range(n):
        o = 84 + i * 50
        for k in range(1, 4):
            v = struct.unpack_from("<3f", d, o + 12 * k)
            struct.pack_into("<3f", d, o + 12 * k, *(a - b for a, b in zip(v, shift)))
    p.write_bytes(d)
    print(name, "turned", deg, "size", [round(h - l, 1) for l, h in zip(lo, hi)])
