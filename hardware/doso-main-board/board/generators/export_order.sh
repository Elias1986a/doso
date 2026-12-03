#!/bin/bash
# Build the PCBWay quote package for the four-layer board in ../../pcbway-order/: Gerbers and drill files in
# one zip, bill of materials, pick-and-place file, assembly drawings and the schematic. ORDER-PCBWAY.md in
# that folder is written by hand and is not touched. Nothing is uploaded.
set -e
cd "$(dirname "$0")"
KICAD_APP="${KICAD_APP:-/Applications/KiCad/KiCad.app/Contents}"
KPY="${KICAD_PYTHON:-$KICAD_APP/Frameworks/Python.framework/Versions/Current/bin/python3}"
KICAD_CLI="${KICAD_CLI:-$KICAD_APP/MacOS/kicad-cli}"
export DOSO_LAYERS=4
B=../doso-main-board.kicad_pcb; OUT=../../pcbway-order; STEM=doso-main-board-v1.0
mkdir -p $OUT; T=$(mktemp -d)
"$KICAD_CLI" pcb export gerbers -o $T/ --layers "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts" --no-protel-ext $B 2>&1 | grep -v Fontconfig | tail -1
"$KICAD_CLI" pcb export drill -o $T/ --format excellon --excellon-units mm --excellon-separate-th --generate-map --map-format pdf $B 2>&1 | grep -v Fontconfig | tail -1
rm -f $OUT/$STEM-gerbers.zip; (cd $T && zip -q -X $OLDPWD/$OUT/$STEM-gerbers.zip *.gbr *.drl *.gbrjob 2>/dev/null || zip -q -X $OLDPWD/$OUT/$STEM-gerbers.zip *)
"$KPY" export_order.py $OUT $STEM 2>&1 | grep -v 'wxApp\|Debug'
./export_drawings.sh >/dev/null 2>&1
cp ../drawings/placement-front.pdf $OUT/assembly-top.pdf; cp ../drawings/placement-rear.pdf $OUT/assembly-bottom.pdf
cp ../doso-main-board.pdf $OUT/$STEM-schematic.pdf
# sanity check of the zip
python3 - "$OUT/$STEM-gerbers.zip" <<'PY'
import re, sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); names = z.namelist()
cu = [n for n in names if re.search(r'-(F|B|In\d)_Cu\.', n)]
drl = [n for n in names if n.endswith('.drl')]
edge = next(n for n in names if 'Edge_Cuts' in n)
holes = sum(len(re.findall(r'^X-?[\d.]+Y-?[\d.]+', z.read(n).decode(), re.M)) for n in drl)
t = z.read(edge).decode()
pts = re.findall(r'X(-?\d+)Y(-?\d+)D0([12])\*', t)
# every outline segment must start where another ends: count the endpoints, each must appear twice
import collections
ends = collections.Counter(); cur = None
for x, y, d in pts:
    if d == '2': cur = (x, y)
    else: ends[cur] += 1; ends[(x, y)] += 1; cur = (x, y)
open_ends = [p for p, c in ends.items() if c % 2]
print('zip:', len(names), 'files;', 'copper layers:', len(cu), sorted(cu))
print('drill files:', drl, '-', holes, 'holes')
print('outline:', len(ends), 'corner points,', 'closed' if not open_ends else 'OPEN at %d points' % len(open_ends), '(mounting holes are circles, not counted)')
assert len(cu) == 4 and drl and holes > 0 and not open_ends
PY
rm -rf $T
# the whole folder as one file to hand over
rm -f $OUT/doso-main-board-quote.zip
(cd $OUT && zip -q -X doso-main-board-quote.zip ORDER-PCBWAY.md assembly-top.pdf assembly-bottom.pdf $STEM-bom.csv $STEM-cpl.csv $STEM-gerbers.zip $STEM-schematic.pdf)
ls -la $OUT
