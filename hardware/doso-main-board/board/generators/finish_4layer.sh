#!/bin/bash
# The finishing steps run by hand on the four-layer board after build_pcb.sh left three connections open
# (2026-12-01). Each step is route.py's patch stage on named nets, followed by a tidy-up; run KiCad DRC after
# each one. Kept as a record: after a fresh build_pcb.sh the open nets will differ, so adapt the net names.
set -e
cd "$(dirname "$0")"
KICAD_APP="${KICAD_APP:-/Applications/KiCad/KiCad.app/Contents}"
KPY="${KICAD_PYTHON:-$KICAD_APP/Frameworks/Python.framework/Versions/Current/bin/python3}"
export DOSO_LAYERS=4
step() { "$KPY" route.py --stage patch "$@" 2>&1 | grep -v 'wxApp\|Debug'; "$KPY" finalize.py 2>&1 | grep -v 'wxApp\|Debug'; }
# 1. the nets DRC lists as open: closes VBUS_IN and the module end of CHG_STAT
step --only-drc ../doso-main-board-drc.json
# 2. R7 was walled in by the CHG_ILIM track: lift that track, lay CHG_STAT, lay CHG_ILIM again
step --rip CHG_ILIM --nets CHG_STAT,CHG_ILIM
# 3. sense resistor tracks again at 0.5 mm with a neck at the driver pins
step --rip DRV_BRA,DRV_BRB --rip-locked --nets DRV_BRA,DRV_BRB
# 4. VBUS_IN again from scratch (the first lay was narrow in places and step 1 had doubled parts of it)
step --rip VBUS_IN --rip-locked --nets VBUS_IN
# Tried and dropped: USB pair re-laid on the front layer (--rip USB_DP,USB_DM --rip-locked --nets
# USB_DP,USB_DM --usb-front) left three USB connections open.

# ---- pre-order review, 2026-12-01: screen to 4-wire SPI, part numbers, silkscreen ----------------------
# design.py changed (OLED_MOSI / OLED_SCK renamed from the I2C nets, new net OLED_DC on GPIO47, R34 / R35 not
# fitted, C13 100 nF). The routed board follows without a rebuild:
#   ./build_sch.sh                                  schematic and ERC
#   kicad-cli sch export netlist ... (as in build_pcb.sh), then
"$KPY" eco.py 2>&1 | grep -v 'wxApp\|Debug'        # pad nets, renamed nets, values, DNP flags, silkscreen labels
# 5. the one new net; searched from the module pin, which is the boxed-in end
step --nets OLED_DC --reverse
#   then KiCad DRC (0 errors, 0 unconnected, 6 warnings) and ./export_order.sh for the quote package

# ---- before the quote, 2026-12-01: J2, thermal vias, load cell tab --------------------------------------
# design.py / placement.py changed (J2 1 mm nearer the edge; TAB with J7 and W1 to W4; C24, C27, C28 X7R).
#   ./build_sch.sh, netlist export, then eco.py again: it adds the tab parts, moves J2, redraws the board
#   edge with the tab, enlarges the thermal vias under U2, U4, U5 to 0.3 mm and wires and labels the tab.
"$KPY" eco.py 2>&1 | grep -v 'wxApp\|Debug'
# 6. motor tracks to the moved J2, and SCALE_SPEED, which ran under J2's old pad row
step --rip MOT_A1,MOT_A2,MOT_B1,MOT_B2,SCALE_SPEED --rip-locked --nets MOT_B1,MOT_B2,MOT_A1,MOT_A2,SCALE_SPEED
# 7. the new tracks cut one more island out of the +3V3 pour: fill, link it, tidy
"$KPY" fill.py 2>&1 | grep -v 'wxApp\|Debug'; "$KPY" route.py --stage pour 2>&1 | grep -v 'wxApp\|Debug'; "$KPY" finalize.py 2>&1 | grep -v 'wxApp\|Debug'
#   KiCad DRC: 0 errors, 0 unconnected, 9 warnings (3 silkscreen at the module edge, 6 footprint-differs-from-library)
