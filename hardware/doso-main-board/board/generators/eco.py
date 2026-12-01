#!/usr/bin/env python3
"""Bring the ROUTED board in line with design.py without re-running the build (which would drop the routing).
Run with KiCad's Python after build_sch.sh and a fresh netlist export.

  - pad nets: every pad gets the net design.py gives it; a net that was only renamed takes its tracks along
  - values and the do-not-populate flag
  - silkscreen: connector labels, battery polarity, board name and revision; labels are put where they
    cover no pad
Prints what it changed. New nets are left unrouted: route them with route.py --stage patch --nets ...
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbnew import FromMM, ToMM
import design as D
import gen_pcb as P

path = os.path.join(P.BOARD_DIR, D.NAME + '.kicad_pcb')
board = pcbnew.LoadBoard(path)
comps = {c['ref']: c for c in D.COMPONENTS}
nc = P.unconnected_names()
def net(name):
    n = board.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(board, name); board.Add(n)
    return n

moved = {}                      # old net -> set of new nets its pads went to
for f in board.GetFootprints():
    ref = f.GetReference(); c = comps[ref]
    if f.GetValue() != c['value']: print('value', ref, f.GetValue(), '->', c['value']); f.SetValue(c['value'])
    if f.IsDNP() != bool(c.get('dnp')): print('do not populate:', ref, bool(c.get('dnp'))); f.SetDNP(bool(c.get('dnp')))
    for pad in f.Pads():
        want = c['nets'].get(pad.GetNumber()) or nc.get((ref, pad.GetNumber()))
        if want is None or pad.GetNetname() == want: continue
        moved.setdefault(pad.GetNetname(), set()).add(want)
        print('pad', ref, pad.GetNumber(), pad.GetNetname(), '->', want)
        old = pad.GetNetname(); bb = pad.GetBoundingBox()
        pad.SetNet(net(want))
        if not old.startswith('unconnected-'):      # copper of the old net that ends on this pad would now short
            for t in list(board.GetTracks()):
                if t.GetNetname() != old: continue
                ends = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
                if any(bb.Contains(e) for e in ends): moved.setdefault('_touch', set()).add((old, ref, pad.GetNumber()))
live = {p.GetNetname() for f in board.GetFootprints() for p in f.Pads()}
for old, new in moved.items():
    if old == '_touch' or old in live or len(new) != 1: continue      # a pure rename: no pad is left on the old net
    new = next(iter(new)); n = 0
    for t in board.GetTracks():
        if t.GetNetname() == old: t.SetNet(net(new)); n += 1
    print('net renamed', old, '->', new, 'with', n, 'tracks and vias')
for old, ref, num in sorted(moved.get('_touch', ())):
    if old in live:                                                    # the old net lives on elsewhere: cut it off this pad
        pad = next(p for f in board.GetFootprints() if f.GetReference() == ref for p in f.Pads() if p.GetNumber() == num)
        bb = pad.GetBoundingBox()
        for t in list(board.GetTracks()):
            if t.GetNetname() == old and t.Type() != pcbnew.PCB_VIA_T and (bb.Contains(t.GetStart()) or bb.Contains(t.GetEnd())):
                print('removed', old, 'track ending on', ref, num); board.Delete(t)

# ---- silkscreen ------------------------------------------------------------------------------------
OX, OY = D.SHEET_ORIGIN; H = D.BOARD['h']; W = D.BOARD['w']
for d in list(board.GetDrawings()):
    if d.Type() == pcbnew.PCB_TEXT_T and d.GetLayer() == pcbnew.B_SilkS: board.Delete(d)
pads = []
for f in board.GetFootprints():
    for p in f.Pads():
        if p.IsOnLayer(pcbnew.B_Cu) or p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            bb = p.GetBoundingBox(); m = 0.25
            pads.append((ToMM(bb.GetLeft()) - OX - m, H - (ToMM(bb.GetBottom()) - OY) - m, ToMM(bb.GetRight()) - OX + m, H - (ToMM(bb.GetTop()) - OY) + m))
boxes = {}
for f in board.GetFootprints():
    if f.GetLayer() != pcbnew.B_Cu or f.GetReference() == 'BT1': continue
    cy = f.GetCourtyard(pcbnew.B_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() and f.GetReference() != 'U1' else f.GetBoundingBox(False)
    boxes[f.GetReference()] = (ToMM(bb.GetLeft()) - OX, H - (ToMM(bb.GetBottom()) - OY), ToMM(bb.GetRight()) - OX, H - (ToMM(bb.GetTop()) - OY))
placed = []
_bt = next(f for f in board.GetFootprints() if f.GetReference() == 'BT1').GetCourtyard(pcbnew.B_CrtYd).BBox()
_b = (ToMM(_bt.GetLeft()) - OX, H - (ToMM(_bt.GetBottom()) - OY), ToMM(_bt.GetRight()) - OX, H - (ToMM(_bt.GetTop()) - OY))
for _e in ((_b[0] - 1, _b[1] - 1, _b[2] + 1, _b[1] + 1), (_b[0] - 1, _b[3] - 1, _b[2] + 1, _b[3] + 1)): placed.append(_e)   # the holder's long outline edges
def free(x0, y0, x1, y1, parts=True):
    hit = lambda b: x0 < b[2] and b[0] < x1 and y0 < b[3] and b[1] < y1
    return x0 > 0.8 and x1 < W - 0.8 and y0 > 0.8 and y1 < H - 0.8 and not any(hit(b) for b in pads + placed) \
        and not (parts and any(hit(b) for b in boxes.values()))
def label(txt, x, y, size=1.0, parts=True, reach=10.0):
    """Text centred as near (x, y) as it fits without covering a pad (or, with parts, a part)."""
    w, h = len(txt) * size * 0.95 + 0.4, size * 1.5; best = None
    steps = int(reach / 0.25)
    for iy in range(-steps, steps + 1):
        for ix in range(-steps, steps + 1):
            cx, cy = x + ix * 0.25, y + iy * 0.25
            if free(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, parts):
                d = abs(ix) + abs(iy) * 1.5
                if best is None or d < best[0]: best = (d, cx, cy)
    if best is None: print('no room for label', txt); return
    P.add_text(board, txt, best[1], best[2], pcbnew.B_SilkS, size, size * 0.15)
    placed.append((best[1] - w / 2, best[2] - h / 2, best[1] + w / 2, best[2] + h / 2))
    print('label %-14s at (%.1f, %.1f)' % (txt, best[1], best[2]))
def above(ref): b = boxes[ref]; return (b[0] + b[2]) / 2, b[3] + 1.0
label('DOSO MAIN v1.0', 40, H - 3.7, 1.2, parts=False)
label('4 LAYER 2026-12', 40, H - 5.8, 0.8, parts=False)
for ref, txt in (('J1', 'USB'), ('J6', 'USB 2'), ('J2', 'MOTOR'), ('J3', 'CELL 1'), ('J4', 'CELL 2'), ('J5', 'SCREEN')):
    label(txt, *above(ref))
# battery holder: under its body (visible on the bare board), plus at pin 1
bt = next(f for f in board.GetFootprints() if f.GetReference() == 'BT1')
pp = {p.GetNumber(): (ToMM(p.GetPosition().x) - OX, H - (ToMM(p.GetPosition().y) - OY)) for p in bt.Pads() if p.GetNumber() in ('1', '2')}
label('BATT 18650', 40, pp['1'][1] + 4, 1.2, parts=False)
# the holder footprint carries its own + and - marks at the pins
# J2's own silkscreen outline runs over the knob's mounting lug (a mask opening): drop the outline, keep the label
for f in board.GetFootprints():
    if f.GetReference() == 'J2':
        for it in list(f.GraphicalItems()):
            if it.GetLayer() == pcbnew.B_SilkS and it.Type() == pcbnew.PCB_SHAPE_T and it.GetShape() == pcbnew.SHAPE_T_RECT:
                f.Remove(it); print('J2 silkscreen rectangle removed')
pcbnew.SaveBoard(path, board)
print('saved')
