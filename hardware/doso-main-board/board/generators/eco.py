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

import placement
VEC = pcbnew.VECTOR2I
# ---- parts new in design.py, and parts whose placement changed -------------------------------------
have = {f.GetReference() for f in board.GetFootprints()}
for c in D.COMPONENTS:
    if c['ref'] in have: continue
    x, y, rot, side = placement.PLACE[c['ref']]
    f = P.load_fp(c['fp']); f.SetReference(c['ref']); f.SetValue(c['value']); board.Add(f); f.SetPosition(P.mm(x, y))
    if side == 'B': f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    if rot: f.Rotate(f.GetPosition(), pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    f.SetPath(pcbnew.KIID_PATH('/' + D.sym_uuid(c['ref']))); f.SetSheetname('/'); f.SetSheetfile(D.NAME + '.kicad_sch')
    if not c['bom']: f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
    f.Reference().SetLayer(pcbnew.B_Fab if side == 'B' else pcbnew.F_Fab); f.Value().SetVisible(False)
    f.Reference().SetTextSize(VEC(FromMM(0.6), FromMM(0.6))); f.Reference().SetTextThickness(FromMM(0.09))
    for it in f.GraphicalItems():
        if it.Type() == pcbnew.PCB_TEXT_T and it.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab): it.SetVisible(False)
    print('added', c['ref'], 'at', (x, y))
for f in board.GetFootprints():
    x, y, rot, side = placement.PLACE[f.GetReference()]
    want = P.mm(x, y); now = f.GetPosition()
    if abs(want.x - now.x) > 1000 or abs(want.y - now.y) > 1000:
        print('moved', f.GetReference(), 'by (%.2f, %.2f) mm' % (ToMM(want.x - now.x), -ToMM(want.y - now.y))); f.SetPosition(want)

# ---- board edge with the snap-off tab, and the copper-free strips at its bridges --------------------
for d in list(board.GetDrawings()):
    if d.GetLayer() == pcbnew.Edge_Cuts: board.Delete(d)
P.draw_edges(board)
for z in list(board.Zones()):
    if z.GetIsRuleArea() and z.GetZoneName().startswith('TAB_BRIDGE'): board.Delete(z)
P.bridge_keepouts(board)
OX0, OY0 = D.SHEET_ORIGIN; HH = D.BOARD['h']; WW = D.BOARD['w']
for y0, y1 in P._bridges():
    for t in list(board.GetTracks()):
        px, py = ToMM(t.GetPosition().x) - OX0, HH - (ToMM(t.GetPosition().y) - OY0)
        if y0 - 1.4 < py < y1 + 1.4 and WW - 1.9 < px < D.TAB['x0'] + 1.0:
            print('removed', t.GetNetname(), 'via' if t.Type() == pcbnew.PCB_VIA_T else 'track', 'at the tab bridge (%.1f, %.1f)' % (px, py)); board.Delete(t)

# ---- thermal vias under U2, U4, U5: 0.3 mm drill in a 0.6 mm pad, so the board's smallest hole is 0.3 mm ----
n = 0
for f in board.GetFootprints():
    if f.GetReference() not in ('U2', 'U4', 'U5'): continue
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and ToMM(p.GetDrillSize().x) < 0.3:
            p.SetDrillSize(VEC(FromMM(0.3), FromMM(0.3)))
            try: p.SetSize(pcbnew.F_Cu, VEC(FromMM(0.6), FromMM(0.6)))
            except TypeError: p.SetSize(VEC(FromMM(0.6), FromMM(0.6)))
            n += 1
if n: print('thermal vias enlarged to 0.3 mm drill:', n)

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
    if d.Type() == pcbnew.PCB_TEXT_T and d.GetLayer() in (pcbnew.B_SilkS, pcbnew.F_SilkS): board.Delete(d)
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
# ---- snap-off tab: tracks from each solder hole to its header pin, and labels on both faces ---------
tab = {f.GetReference(): f for f in board.GetFootprints() if f.GetReference() in ('J7', 'W1', 'W2', 'W3', 'W4')}
def uv(p):                       # pad position in tab coordinates (u down the edge, v outwards)
    x, y = ToMM(p.GetPosition().x) - OX, H - (ToMM(p.GetPosition().y) - OY); return round(D.TAB['y1'] - y, 3), round(x - D.TAB['x0'], 3)
for t in [t for t in board.GetTracks() if t.GetNetname().startswith('TAB_')]: board.Delete(t)      # drawn afresh each run
pins = sorted((uv(p), p.GetNetname()) for p in tab['J7'].Pads())                    # by u
holes = {next(iter(tab[w].Pads())).GetNetname(): uv(next(iter(tab[w].Pads()))) for w in ('W1', 'W2', 'W3', 'W4')}
print('tab: J7 pins (u, v)', [(n, p) for p, n in pins], 'holes', holes)
assert [holes[n][0] for _, n in pins] == sorted(holes[n][0] for _, n in pins), 'tab holes and header pins are not in the same order'
assert all(0.8 < u < 21.2 and 0.8 < v < 11.2 for (u, v), _ in pins) and pins[0][1] == 'TAB_EP', 'J7 is not where the tab layout expects it'
def seg(a, b, name):
    t = pcbnew.PCB_TRACK(board); t.SetStart(P.mm(*D.tab_xy(*a))); t.SetEnd(P.mm(*D.tab_xy(*b))); t.SetLayer(pcbnew.B_Cu); t.SetWidth(FromMM(0.4)); t.SetNet(net(name)); board.Add(t)
for i, ((pu, pv), name) in enumerate(pins):              # hole i drops to its own lane between the holes and the header, runs along, drops to its pin
    hu, hv = holes[name]; lane = pv + 1.4 + 0.75 * i
    seg((hu, hv), (hu, lane), name); seg((hu, lane), (pu, lane), name); seg((pu, lane), (pu, pv), name)
print('tab: 4 solder holes wired to J7')
for w, lab in (('W1', 'E+'), ('W2', 'A+'), ('W3', 'A-'), ('W4', 'E-')):
    u, v = uv(next(iter(tab[w].Pads())))
    for layer in (pcbnew.B_SilkS, pcbnew.F_SilkS): P.add_text(board, lab, *D.tab_xy(u, v + 1.8), layer, 0.8, 0.12, rot=90)
for layer in (pcbnew.B_SilkS, pcbnew.F_SilkS): P.add_text(board, 'CELL 1', *D.tab_xy(4.4, 2.4), layer, 0.8, 0.12, rot=90)
pcbnew.SaveBoard(path, board)
print('saved')
