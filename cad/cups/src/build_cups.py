"""
Doso dosing cups: two twisted six-sided cups (about 20 g and 60 g of beans) and the slide-on insert that goes with each.

Run from the repo root:   python3 cad/cups/src/build_cups.py
Needs:                    SolidCraft (solidcraft-cli); without it the script only writes cups.json
Then, for the print files: solidcraft-cli run cad/cups/src/export_stl.json --in cad/cups/doso-cups.sc
                           python3 cad/cups/src/orient_stl.py

A cup is a hexagon at the foot and a bigger hexagon at the rim, turned 60 degrees, joined by straight lines.
Every level in between is again a regular hexagon, so the cup is drawn as a stack of those and lofted.
The walls lean at most 26 degrees, so a cup prints foot down with no support.

The inserts use the housing's own numbers (rails, outlet, pad height) from cad/housing-v2/src/build_housing.py.
"""
import cmath, json, math, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
sys.path.insert(0, str(HERE.parents[1] / "housing-v2" / "src"))
sys.dont_write_bytecode = True
import build_housing as hv2                      # only for its sizes; nothing of the housing is built here
CLI = hv2.CLI

SIDES, TWIST = 6, 60.0                            # degrees of turn from foot to rim
WALL, FLOOR = 2.0, 2.4
RIM_GAP = 8.0                                     # air between the insert's spout and the cup's rim
STEPS = 6                                         # levels drawn between foot and rim
#        name     foot r  rim r  height  x position in the drawing
CUPS = [("Cup20", 24.0,   30.0,  56.0,  -60.0),   # holds 72 ml to the brim: 20 g of beans is 50 to 60 ml
        ("Cup60", 34.0,   40.0,  84.0,   60.0)]   # holds 214 ml to the brim: 60 g of beans is 150 to 190 ml

FIT = sys.argv[sys.argv.index("--fit") + 1] if "--fit" in sys.argv else None      # picture only: one cup inside the housing
if FIT: CUPS = [(n, a, b, h, 0.0) for n, a, b, h, _ in CUPS if n == FIT]

cmds = []
def add(command, **params): cmds.append({"command": command, "params": params})

def ring(r1, r2, s):
    """Corners of the hexagon at level s (0 foot, 1 rim) of the surface between foot radius r1 and rim radius r2."""
    c = (1 - s) * r1 + s * r2 * cmath.exp(1j * math.radians(TWIST))
    return [c * cmath.exp(2j * math.pi * k / SIDES) for k in range(SIDES)]

def stack(name, cx, r1, r2, h, levels):
    names = []
    for i, s in enumerate(levels):
        nm = f"{name} level {i}"
        add("sketch.create", plane="XY", offset=round(s * h, 4), name=nm)
        add("sketch.line", points=[[round(cx + p.real, 4), round(p.imag, 4)] for p in ring(r1, r2, s)], closed=True)
        add("sketch.finish")
        names.append(nm)
    return [{"sketch": n} for n in names]

def capacity_ml(r1, r2, h):
    d = WALL / math.cos(math.pi / SIDES); k = SIDES / 2 * math.sin(2 * math.pi / SIDES); n = 2000; v = 0
    for i in range(n):
        s = FLOOR / h + (1 - FLOOR / h) * (i + .5) / n
        v += k * abs(ring(r1 - d, r2 - d, s)[0]) ** 2 * (h - FLOOR) / n
    return v / 1000

for name, r1, r2, h, cx in CUPS:
    outer = [i / STEPS for i in range(STEPS + 1)]
    add("solid.loft", sections=stack(f"{name} outside", cx, r1, r2, h, outer), operation="new", body_name=name, name=f"{name} outside")
    d = WALL / math.cos(math.pi / SIDES)          # flats move in by WALL
    s0 = FLOOR / h
    inner = [s0 + (1 + 1 / h - s0) * i / STEPS for i in range(STEPS + 1)]     # from the floor to 1 mm above the rim
    add("solid.loft", sections=stack(f"{name} inside", cx, r1 - d, r2 - d, h, inner), operation="cut", targets=[name], name=f"{name} inside")

    # the insert for this cup, in the housing's own coordinates (z up from the table), moved sideways by cx
    tip = hv2.PAD_TOP + h + RIM_GAP
    z0, hw = hv2.ZH - 4.9, hv2.RAIL_HW - 0.3
    sl = name.replace("Cup", "Slide")
    add("solid.box", corner=[cx - hw, hv2.YFH, z0], length=2 * hw, width=hv2.COL_Y - 0.3 - hv2.YFH, height=3, operation="new", body_name=sl, name=f"{sl} plate")
    add("solid.box", corner=[cx - 15, hv2.YFH - 8, z0], length=30, width=8, height=3, operation="join", targets=[sl], name=f"{sl} finger tab")
    add("solid.cylinder", base=[cx, 0, tip], diameter=24.6, height=z0 - tip + 0.5, operation="join", targets=[sl], name=f"{sl} spout")
    add("solid.cylinder", base=[cx, 0, tip - 1], diameter=20.6, height=hv2.ZH - tip + 2, operation="cut", targets=[sl], name=f"{sl} bore")
    add("solid.move", bodies=[name], translate=[0, 0, hv2.PAD_TOP])          # the cup stands on the pad, under its insert

add("appearance.assign", bodies=[c[0] for c in CUPS], color="#c9772e")
add("appearance.assign", bodies=[c[0].replace("Cup", "Slide") for c in CUPS], color="#5aa9a3")
add("browser.visibility", visible=False, folder="sketches")
add("browser.visibility", visible=False, folder="origin")

if FIT:
    add("browser.visibility", visible=False, items=["Slide", "Cup"])              # the housing's own tube and its insert
    add("inspect.interference")

if __name__ == "__main__":
    for name, r1, r2, h, cx in CUPS: print(name, "to the brim:", round(capacity_ml(r1, r2, h), 1), "ml")
    script = HERE / ("fit.json" if FIT else "cups.json")
    script.write_text(json.dumps({"commands": cmds}, indent=1))
    if FIT: sys.exit()         # run it on the housing: solidcraft-cli snapshot fit.json --in cad/housing-v2/doso-housing-v2.sc --out x.png
    if Path(CLI).exists():
        r = subprocess.run([CLI, "run", str(script), "--save", str(OUT / "doso-cups.sc"), "--out", str(OUT / "doso-cups.step"), "--quiet"],
                           capture_output=True, text=True)
        print("exit", r.returncode); print(r.stderr[-1500:])
