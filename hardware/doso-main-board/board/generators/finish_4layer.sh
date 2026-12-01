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
