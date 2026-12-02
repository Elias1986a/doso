# Dosing cups

Two twisted six-sided cups for the housing v2 doser, and the slide-on insert that goes with each. Every file opens in the slicer on its print side, so do not rotate them.

They are written by `cad/cups/src/build_cups.py`, then `export_stl.json` and `orient_stl.py` in the same folder. Change the script, not the STL files.

| File | Part | Size | How it prints | Supports |
| --- | --- | --- | --- | --- |
| `c01_cup_20g` | Cup for about 20 g of beans, 72 ml to the brim | 60 mm across the corners, 56 mm tall | Foot down | None |
| `c02_cup_60g` | Cup for about 60 g of beans, 214 ml to the brim | 80 mm across the corners, 84 mm tall | Foot down | None |
| `c03_slide_cup_20g` | Insert for the 20 g cup, 75 mm spout | | Plate down, spout up | None |
| `c04_slide_cup_60g` | Insert for the 60 g cup, 47 mm spout | | Plate down, spout up | None |

Walls are 2 mm, the floor 2.4 mm. The walls lean 26 degrees at most.

Each insert's spout ends 8 mm above its cup's rim, so the cup slides in under it and beans cannot bounce out.

## Not checked yet

- Nothing here is printed.
- The volumes assume 20 g of beans fills 50 to 60 ml and 60 g fills 150 to 190 ml. A very dark, bulky roast may heap above the rim of the 60 g cup.
