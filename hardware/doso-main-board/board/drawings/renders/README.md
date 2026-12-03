# Picture renders of the Doso main board v1.0

Four 2400 x 1800 pictures of the board with 3D parts, for finding the plugs:

| File | View |
|---|---|
| `rear-angled.png` | Rear (battery, USB-C, motor, load cell, screen and spare USB plugs), tilted 35 degrees and turned 20 degrees, perspective |
| `front-angled.png` | Front (knob side), same angle |
| `rear-flat.png`, `front-flat.png` | Straight on, no perspective |

**The black solder mask is for the picture only. The quoted order is green.** Nothing in the board
source, the Gerbers or the order files was changed: the pictures come from a temporary copy of
`../../doso-main-board.kicad_pcb`.

## How they were made

KiCad 9.0.9, `kicad-cli pcb render`, raytraced.

1. In the copy, a board stackup was added with the mask colour `#0B0B0DE8` (black) and white silkscreen.
2. Every part got a 3D model (list below).
3. `--quality high` always adds a floor, which shows as a white sheet behind the front views. So the
   renders use `--quality user` with a private KiCad settings folder (`KICAD_CONFIG_HOME`) whose
   `3d_viewer.json` has `"engine": 1` (raytracing), `"raytrace_backfloor": false` and
   post-processing, shadows and reflections on.
4. Rendered with a transparent background, then placed centred on a 2400 x 1800 canvas of `#111214`
   (kicad-cli cannot set a background colour, and it wrote 2384 x 1768 for a 2400 x 1800 request).

```bash
export KICAD_CONFIG_HOME=<private settings folder>
C="kicad-cli pcb render --quality user --background transparent -w 2400 -h 1800"
$C --perspective --side bottom --rotate "-35,0,20" --zoom 0.85 --pan "0,1,0" -o rear-angled.png  render.kicad_pcb
$C --perspective --side top    --rotate "-35,0,20" --zoom 0.85 --pan "0,1,0" -o front-angled.png render.kicad_pcb
$C --side bottom --zoom 0.9 -o rear-flat.png  render.kicad_pcb
$C --side top    --zoom 0.9 -o front-flat.png render.kicad_pcb
```

## 3D models

Drawn by hand as simple shapes (`models/*.wrl`, VRML, for pictures only, not a mechanical reference):

| Part | Model | Note |
|---|---|---|
| BT1 holder, Keystone 1043 | `BatteryHolder_Keystone_1043_standin.wrl` | Plain tray, 77.1 x 20.7 mm, 15 mm high |
| BT1 cell | `Cell_18650_standin.wrl` | Cylinder 18.5 x 65 mm, + end at pad 1 |
| U1, ESP32-S3-MINI-1 | `ESP32-S3-MINI-1_standin.wrl` | 15.4 x 20.5 x 2.4 mm, shield can and antenna end |
| SW1, Bourns PEC11R-4215F | `RotaryEncoder_Bourns_PEC11R-4215F_standin.wrl` | Shaft tip drawn 21.5 mm above the board (15 mm above the body), not checked against the drawing |
| J5, Molex PicoBlade 53047-0710 | `Molex_PicoBlade_53047-0710_standin.wrl` | Open box with 7 pins |

KiCad's own model of a near-identical package, used because the exact one is not shipped:

| Part | Model used |
|---|---|
| F1, 1812 fuse | `C_1812_4532Metric` (so it looks like a capacitor) |
| Q2, Q4, UDFN2020-6 | `DFN-6-1EP_2x2mm_P0.65mm_EP1x1.6mm` |
| U2, VQFN-28 5x5 | `QFN-28-1EP_5x5mm_P0.5mm_EP3.35x3.35mm` |
| U4, U5, VQFN-16 3x3 | `QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm` |
| U6, VSON-HR-10 3x2 | `DFN-10-1EP_2x3mm_P0.5mm_EP0.64x2.4mm` |
| L1, Bourns SRP4020TA | `L_Coilcraft_XAL4020-XXX` |
| L2, Bourns SRP1038A | `L_Bourns_SRP1050WA`, height scaled to 3.8 mm |

All other parts use the KiCad model already named in the board file. The test pads TP1 to TP4 and
the wire pads W1 to W4 are bare pads and have no model.
