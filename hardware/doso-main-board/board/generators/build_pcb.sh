#!/bin/bash
# Rebuild the Doso main board PCB: placement, board, routing, zone fill, DRC, drawings.
# Needs KiCad 9 (its bundled Python for the pcbnew scripts, kicad-cli for checks and plots).
set -e
cd "$(dirname "$0")"
KICAD_APP="${KICAD_APP:-/Applications/KiCad/KiCad.app/Contents}"
KPY="${KICAD_PYTHON:-$KICAD_APP/Frameworks/Python.framework/Versions/Current/bin/python3}"
KICAD_CLI="${KICAD_CLI:-$KICAD_APP/MacOS/kicad-cli}"
command -v "$KPY" >/dev/null || KPY=python3
command -v "$KICAD_CLI" >/dev/null || KICAD_CLI=kicad-cli
B=../doso-main-board
"$KICAD_CLI" sch export netlist --format kicadsexpr -o $B.net $B.kicad_sch 2>&1 | grep -v Fontconfig | tail -1
"$KPY" gen_place.py 2>&1 | grep -v 'create wxApp' | grep -v '^fixed'
"$KPY" gen_pcb.py 2>&1 | grep -v 'create wxApp' | tail -1
drc_quick() { "$KICAD_CLI" pcb drc --severity-all --format json --units mm -o $B-drc.json $B.kicad_pcb 2>&1 | grep unconnected; }
if [ "$1" != "--no-route" ] && [ -n "$FREEROUTING_JAR" ] && [ -f "$FREEROUTING_JAR" ]; then
  # Freerouting 1.9.0 (github.com/freerouting/freerouting, release v1.9.0, runs on Java 17) routes the board with
  # rip-up and retry, using the net class widths. It does not drop vias to the planes and cannot neck a wide
  # power track down to a fine-pitch pin, so route.py finishes those and stitches the ground pours.
  "$KPY" fill.py 2>&1 | grep -v 'create wxApp' | tail -1
  "$KPY" freeroute.py export 2>&1 | grep -v 'create wxApp' | tail -1
  (cd .. && java -jar "$FREEROUTING_JAR" -de doso-main-board.dsn -do doso-main-board.ses -mp 40 -mt 1 2>&1 | grep -E 'Auto-routing was|optimization was')
  "$KPY" freeroute.py import 2>&1 | grep -v 'create wxApp' | tail -1
  "$KPY" route.py --stage resume 2>&1 | grep -v 'create wxApp'
  "$KPY" route.py --stage planes 2>&1 | grep -v 'create wxApp'
  "$KPY" route.py --stage stitch 2>&1 | grep -v 'create wxApp'
elif [ "$1" != "--no-route" ]; then
  # Without Freerouting: route.py alone. It has no rip-up, so it leaves connections open on this board.
  "$KPY" route.py --stage power 2>&1 | grep -v 'create wxApp'
  "$KPY" fill.py 2>&1 | grep -v 'create wxApp' | tail -1; drc_quick
  "$KPY" route.py --fanout-drc $B-drc.json 2>&1 | grep -v 'create wxApp'
  "$KPY" route.py --stage signals 2>&1 | grep -v 'create wxApp'
  "$KPY" fill.py 2>&1 | grep -v 'create wxApp' | tail -1; drc_quick
  "$KPY" route.py --fanout-drc $B-drc.json 2>&1 | grep -v 'create wxApp'
fi
"$KPY" finalize.py 2>&1 | grep -v 'create wxApp' | tail -1
"$KICAD_CLI" pcb drc --severity-all --schematic-parity --format json --units mm -o $B-drc.json $B.kicad_pcb 2>&1 | grep Found
python3 - <<'PY'
import collections, json
d = json.load(open('../doso-main-board-drc.json'))
for (kind, sev), n in collections.Counter((v['type'], v['severity']) for v in d['violations']).most_common(): print(' ', n, sev, kind)
e = sum(v['severity'] == 'error' for v in d['violations'])
print('DRC:', e, 'errors,', len(d['violations']) - e, 'warnings,', len(d['unconnected_items']), 'unconnected,', len(d.get('schematic_parity', [])), 'schematic parity issues')
PY
