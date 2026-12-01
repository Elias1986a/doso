#!/usr/bin/env python3
"""Write the PCBWay bill of materials and pick-and-place file from design.py and the routed board.
Run with KiCad's Python: export_order.py <output folder> <file name stem>"""
import collections, csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import design as D
import gen_pcb as P

out, stem = sys.argv[1], sys.argv[2]
board = pcbnew.LoadBoard(os.path.join(P.BOARD_DIR, D.NAME + '.kicad_pcb'))
fps = {f.GetReference(): f for f in board.GetFootprints()}
OX, OY = D.SHEET_ORIGIN; H = D.BOARD['h']
def tht(f): return bool(f.GetAttributes() & pcbnew.FP_THROUGH_HOLE)     # not the pads: thermal vias are plated holes too
def key(ref):
    i = next(k for k, ch in enumerate(ref) if ch.isdigit()); return ref[:i], int(ref[i:])
fitted = [c for c in D.COMPONENTS if c['bom'] and not c.get('dnp')]

groups = collections.OrderedDict()
for c in sorted(fitted, key=lambda c: key(c['ref'])):
    groups.setdefault((c['mfr'], c['mpn'], c['desc'], c['fp']), []).append(c)
with open(os.path.join(out, stem + '-bom.csv'), 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['Item', 'Designator', 'Qty', 'Manufacturer', 'Mfg Part #', 'Description / Value', 'Package / Footprint', 'Type', 'US source'])
    n = 0
    for (mfr, mpn, desc, fp), cs in groups.items():
        n += 1
        notes = ' '.join(c['note'] for c in cs)
        src = 'Mouser, in stock 2026-12-01' if 'Mouser stock 2026-12-01' in notes else ('stock NOT confirmed' if 'NOT confirmed' in notes else 'see design.py PARTS (stock snapshot 2026-12-01)')
        w.writerow([n, ' '.join(c['ref'] for c in cs), len(cs), mfr, mpn, desc + (' (' + cs[0]['value'] + ')' if cs[0]['value'] not in desc and cs[0]['value'] != mpn else ''),
                    fp.split(':')[1], 'THT' if tht(fps[cs[0]['ref']]) else 'SMD', src])
    for e in D.EXTERNAL:
        if e['how'] != 'bom': continue
        n += 1
        w.writerow([n, '(not on the board) ' + e['item'], e['qty'], e['mfr'], e['mpn'], e['desc'] + '. ' + e['note'], 'loose part', 'off-board', 'Mouser'])
rows = 0
with open(os.path.join(out, stem + '-cpl.csv'), 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation', 'Value', 'Package'])
    for c in sorted(fitted, key=lambda c: key(c['ref'])):
        f = fps[c['ref']]
        bb = pcbnew.BOX2I()
        pads = list(f.Pads()); bb = pads[0].GetBoundingBox()
        for p in pads[1:]: bb.Merge(p.GetBoundingBox())
        ctr = bb.GetCenter()                       # middle of the pads: what the placement machine wants
        w.writerow([c['ref'], '%.3f' % (pcbnew.ToMM(ctr.x) - OX), '%.3f' % (H - (pcbnew.ToMM(ctr.y) - OY)),
                    'Bottom' if f.GetLayer() == pcbnew.B_Cu else 'Top', '%g' % (f.GetOrientationDegrees() % 360), c['value'], c['fp'].split(':')[1]])
        rows += 1
print('bom lines:', n, '- placements:', rows, '- not fitted:', ', '.join(sorted(c['ref'] for c in D.COMPONENTS if c.get('dnp'))),
      '- no part:', ', '.join(sorted(c['ref'] for c in D.COMPONENTS if not c['bom'])))
