#!/bin/bash
# Rebuild the Doso main board library, schematic, ERC report and PDF from design.py.
set -e
cd "$(dirname "$0")"
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
command -v "$KICAD_CLI" >/dev/null || KICAD_CLI=kicad-cli
python3 gen_lib.py
python3 gen_sch.py
cd ..
"$KICAD_CLI" sch erc --format json --severity-all --units mm -o doso-main-board-erc.json doso-main-board.kicad_sch | tail -2
"$KICAD_CLI" sch export pdf -o doso-main-board.pdf doso-main-board.kicad_sch | tail -1
python3 - <<'PY'
import collections, json, sys
d = json.load(open('doso-main-board-erc.json'))
v = [x for s in d['sheets'] for x in s['violations']]
for (kind, sev), n in collections.Counter((x['type'], x['severity']) for x in v).most_common(): print(n, sev, kind)
for x in v: print(' ', x['severity'], '|', x['description'], '|', [i['description'] for i in x['items']])
errors = sum(x['severity'] == 'error' for x in v)
print('ERC:', errors, 'errors,', len(v) - errors, 'warnings')
sys.exit(1 if errors else 0)
PY
