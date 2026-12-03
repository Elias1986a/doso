#!/usr/bin/env python3
"""Writes h10_slide_bean_vault.stl directly, as it prints: plate on the bed, spout up.
Same sizes as the "Slide" body in build_housing.py. The hole is one straight wall
from the bed (z = 0) to the spout tip. Usage: rebuild_slide.py OUT.stl
With --blank it writes only the 3 mm plate, no hole and no spout, with a small X
cut 0.4 mm into the top face where the centre of the hole belongs."""
import math, struct, sys

HW, Y0, Y1 = 25.7, -49.7, 44.0      # plate half width, front and rear edge
TAB_HW, TAB_Y = 15.0, 52.0          # finger tab
T, TOP = 3.0, 14.1                  # plate thickness, spout tip
R_IN, R_OUT = 10.3, 12.3            # hole and spout radius, centre at 0, 0
N = 144

OUTLINE = [(-HW, Y0), (HW, Y0), (HW, Y1), (TAB_HW, Y1), (TAB_HW, TAB_Y),
           (-TAB_HW, TAB_Y), (-TAB_HW, Y1), (-HW, Y1)]


X_ARM, X_HW, X_DEEP = 5.0, 0.6, 0.4  # the X on the blank: arm length, half width, depth
_p = [(X_ARM, -X_HW), (X_ARM, X_HW), (X_HW, X_HW), (X_HW, X_ARM), (-X_HW, X_ARM), (-X_HW, X_HW),
      (-X_ARM, X_HW), (-X_ARM, -X_HW), (-X_HW, -X_HW), (-X_HW, -X_ARM), (X_HW, -X_ARM), (X_HW, -X_HW)]
_c = math.sqrt(0.5)
CROSS = [(_c * (x - y), _c * (x + y)) for x, y in _p]     # a plus turned 45 degrees


def hit(a, poly=OUTLINE):
    """Where the ray from the centre at angle a meets the polygon."""
    dx, dy = math.cos(a), math.sin(a)
    best = None
    for i, (x1, y1) in enumerate(poly):
        x2, y2 = poly[(i + 1) % len(poly)]
        ex, ey = x2 - x1, y2 - y1
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        t = (x1 * ey - y1 * ex) / den
        s = (x1 * dy - y1 * dx) / den
        if t > 0 and -1e-9 <= s <= 1 + 1e-9 and (best is None or t < best):
            best = t
    return (best * dx, best * dy)


angles = sorted(set([round(2 * math.pi * i / N, 9) for i in range(N)] +
                    [round(math.atan2(y, x) % (2 * math.pi), 9) for x, y in OUTLINE + (CROSS if "--blank" in sys.argv else [])]))
out = [hit(a) for a in angles]
ring = lambda r: [(r * math.cos(a), r * math.sin(a)) for a in angles]
inner, outer = ring(R_IN), ring(R_OUT)
tris = []


def band(lo, zlo, hi, zhi, flip):
    """Strip of triangles between two loops with the same number of points."""
    n = len(lo)
    for i in range(n):
        j = (i + 1) % n
        a, b = (*lo[i], zlo), (*lo[j], zlo)
        c, d = (*hi[j], zhi), (*hi[i], zhi)
        for t in ((a, b, c), (a, c, d)):
            tris.append(t[::-1] if flip else t)


if "--blank" in sys.argv:
    cross = [hit(a, CROSS) for a in angles]
    mid = [(0.0, 0.0)] * len(angles)
    band(mid, 0, out, 0, False)                   # bed face, solid
    band(out, 0, out, T, False)                   # plate edge
    band(cross, T, out, T, True)                  # plate top, around the X
    band(cross, T - X_DEEP, cross, T, True)       # X walls
    band(mid, T - X_DEEP, cross, T - X_DEEP, True)  # X floor
    tris = [t for t in tris if len(set(t)) == 3]  # the fans from the centre
else:
    band(inner, 0, out, 0, False)       # bed face, with the hole in it
    band(out, 0, out, T, False)         # plate edge
    band(outer, T, out, T, True)        # plate top, around the spout
    band(outer, T, outer, TOP, False)   # spout outside
    band(inner, TOP, outer, TOP, True)  # spout tip
    band(inner, 0, inner, TOP, True)    # hole wall, bed to tip in one piece

with open([a for a in sys.argv[1:] if not a.startswith("--")][0], "wb") as f:
    f.write(b"h10_slide_bean_vault".ljust(80, b" "))
    f.write(struct.pack("<I", len(tris)))
    for a, b, c in tris:
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        L = math.sqrt(sum(x * x for x in n)) or 1
        f.write(struct.pack("<12fH", *(x / L for x in n), *a, *b, *c, 0))
print(len(tris), "triangles")
