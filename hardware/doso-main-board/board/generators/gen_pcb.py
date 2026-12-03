#!/usr/bin/env python3
"""Build the Doso main board PCB from design.py and placement.py: parts, nets, outline, holes, keep-outs,
stackup, design rules and copper zones. No tracks: routing is route.py's job. Run with KiCad's Python.

Board coordinates in design.py are millimetres seen from the FRONT, origin bottom-left, y up. KiCad looks
at the front copper too, so x carries over unchanged and y is flipped.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from pcbnew import VECTOR2I, FromMM, ToMM
import design as D
import placement

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.normpath(os.path.join(HERE, '..'))
SHARE = next(p for p in (os.environ.get('KICAD_SHARE', ''), '/Applications/KiCad/KiCad.app/Contents/SharedSupport',
                         '/usr/share/kicad') if p and os.path.isdir(p))
OX, OY = D.SHEET_ORIGIN
W, H = D.BOARD['w'], D.BOARD['h']

# Design rules. PCBWay standard capabilities, https://www.pcbway.com/capabilities.html (read 2026-12-01):
# minimum trace 0.1 mm, minimum spacing 0.1 mm, drills 0.15 to 6.0 mm (below 0.2 mm costs extra), minimum
# annular ring 0.15 mm, via hole to hole 11 mil (0.28 mm), inner-layer hole to copper 7 mil (0.18 mm) as read
# for four layers (the six-layer figure was not read separately; 0.25 mm is used here). The rules below stay
# clear of every one of those limits. Through vias only: no blind or buried vias.
RULES = dict(track=0.15, clearance=0.15, min_track=0.127, min_clearance=0.127,
             via_dia=0.6, via_drill=0.3, min_via_dia=0.5, min_drill=0.2, min_annular=0.15,
             hole_clearance=0.25, hole_to_hole=0.3, edge_clearance=0.3,
             power_track=0.5, power_nets=['VBUS', 'VBUS_IN', 'VBAT', 'BAT_P', 'BAT_N', 'VSYS', 'VBOOST_IN',
                                          'BOOST_SW', '+12V', '+3V3', '+3V0A', 'BB_L1', 'BB_L2', 'PROT_D',
                                          'MOT_A1', 'MOT_A2', 'MOT_B1', 'MOT_B2', 'DRV_BRA', 'DRV_BRB'],
             # the TMC2209's motor and sense pins are neighbours at 0.5 mm pitch. route.py runs these nets at
             # 0.5 mm with a 0.25 mm neck at the pin; 0.3 mm is the class width for whatever Freerouting finishes
             neck_track=0.3, neck_nets=['MOT_A1', 'MOT_A2', 'MOT_B1', 'MOT_B2', 'DRV_BRA', 'DRV_BRB'])
# Stackups (design.BOARD['layers']), 1.6 mm, PCBWay standard:
#   6: front signal / In1 ground plane / In2 signal (mostly horizontal) / In3 signal (mostly vertical) /
#      In4 power plane (+3V3) / rear signal and parts
#   4: front signal / In1 ground plane / In2 / rear signal and parts. With BOARD['mixed_in2'] In2 carries
#      ordinary tracks and +3V3 is poured into what is left; without it In2 is a plain +3V3 plane.
MIXED = D.BOARD['layers'] == 4 and D.BOARD.get('mixed_in2', False)
if D.BOARD['layers'] == 6:
    LAYERS = [(pcbnew.F_Cu, 'F.Cu', pcbnew.LT_SIGNAL), (pcbnew.In1_Cu, 'In1.Cu', pcbnew.LT_POWER),
              (pcbnew.In2_Cu, 'In2.Cu', pcbnew.LT_SIGNAL), (pcbnew.In3_Cu, 'In3.Cu', pcbnew.LT_SIGNAL),
              (pcbnew.In4_Cu, 'In4.Cu', pcbnew.LT_POWER), (pcbnew.B_Cu, 'B.Cu', pcbnew.LT_SIGNAL)]
    P3V3_LAYER = pcbnew.In4_Cu
    SIGNAL_LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.B_Cu]
else:
    LAYERS = [(pcbnew.F_Cu, 'F.Cu', pcbnew.LT_SIGNAL), (pcbnew.In1_Cu, 'In1.Cu', pcbnew.LT_POWER),
              (pcbnew.In2_Cu, 'In2.Cu', pcbnew.LT_SIGNAL if MIXED else pcbnew.LT_POWER), (pcbnew.B_Cu, 'B.Cu', pcbnew.LT_SIGNAL)]
    P3V3_LAYER = pcbnew.In2_Cu
    SIGNAL_LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu] if MIXED else [pcbnew.F_Cu, pcbnew.B_Cu]

def mm(x, y): return VECTOR2I(FromMM(OX + x), FromMM(OY + H - y))

def unconnected_names():
    """KiCad's own net names for deliberately unconnected pins, read from the schematic netlist
    (build_pcb.sh exports it). Giving the pads these names keeps the board in step with the schematic."""
    import re
    path = os.path.join(BOARD_DIR, D.NAME + '.net')
    names = {}
    if os.path.exists(path):
        text = open(path).read()
        for m in re.finditer(r'\(net \(code "\d+"\) \(name "(unconnected-[^"]*)"\)(.*?)(?=\n\s*\(net \(code|\Z)', text, re.S):
            for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2)):
                names[(ref, pin)] = m.group(1)
    return names

def load_fp(spec):
    lib, name = spec.split(':')
    path = os.path.join(BOARD_DIR, 'doso.pretty') if lib == 'doso' else os.path.join(SHARE, 'footprints', lib + '.pretty')
    f = pcbnew.FootprintLoad(path, name)
    if f is None: raise RuntimeError('footprint not found ' + spec)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    return f

def _bridges():
    """The two bridges as y ranges on the board's right edge, lower one first."""
    t = D.TAB; return sorted((t['y1'] - u1, t['y1'] - u0) for u0, u1 in t['bridges'])

def outline():
    """Board edge as one closed polygon: the 80 x 90 board with its cable notch, and the snap-off tab on the
    right-hand edge above the notch, joined through two bridges."""
    n = D.NOTCH; d = n['depth']; t = D.TAB; (a0, a1), (b0, b1) = _bridges()
    return [(0, 0), (W, 0), (W, n['y0']), (W - d, n['y0']), (W - d, n['y1']), (W, n['y1']),
            (W, a0), (t['x0'], a0), (t['x0'], t['y0']), (t['x1'], t['y0']), (t['x1'], t['y1']), (t['x0'], t['y1']),
            (t['x0'], b1), (W, b1), (W, H), (0, H)]

def draw_edges(board):
    """Everything on Edge.Cuts: outline, the slot between the bridges, mouse-bite holes, tie and mounting holes."""
    t = D.TAB; (a0, a1), (b0, b1) = _bridges()
    pts = outline()
    for i in range(len(pts)): add_line(board, pts[i], pts[(i + 1) % len(pts)], pcbnew.Edge_Cuts)
    slot = [(W, a1), (t['x0'], a1), (t['x0'], b0), (W, b0)]
    for i in range(4): add_line(board, slot[i], slot[(i + 1) % 4], pcbnew.Edge_Cuts)
    for y0, y1 in _bridges():
        k = int((y1 - y0 - t['bite_d']) / t['bite_pitch']); y = (y0 + y1) / 2 - k * t['bite_pitch'] / 2
        for i in range(k + 1): add_circle(board, (W, y + i * t['bite_pitch']), t['bite_d'] / 2, pcbnew.Edge_Cuts)
    for u, v in t['tie_holes']: add_circle(board, D.tab_xy(u, v), t['tie_d'] / 2, pcbnew.Edge_Cuts)
    for hx, hy in D.BOARD['holes']: add_circle(board, (hx, hy), D.BOARD['hole_d'] / 2, pcbnew.Edge_Cuts)

def bridge_keepouts(board):
    """No copper where the tab breaks off: 1.5 mm into the board at each bridge, on every layer."""
    t = D.TAB
    for i, (y0, y1) in enumerate(_bridges()):
        keepout(board, [(W - 1.5, y0 - 1), (t['x0'] + 0.6, y0 - 1), (t['x0'] + 0.6, y1 + 1), (W - 1.5, y1 + 1)], [l for l, _, _ in LAYERS], f'TAB_BRIDGE_{i + 1}')

def add_line(board, a, b, layer, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(mm(*a)); s.SetEnd(mm(*b)); s.SetLayer(layer); s.SetWidth(FromMM(w)); board.Add(s)

def add_circle(board, c, r, layer, w=0.1):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetCenter(mm(*c)); s.SetEnd(mm(c[0] + r, c[1])); s.SetLayer(layer); s.SetWidth(FromMM(w)); board.Add(s)

def add_text(board, txt, x, y, layer, size=1.0, thick=0.15, rot=0):
    t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(mm(x, y)); t.SetLayer(layer)
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(thick))
    if layer in (pcbnew.B_SilkS, pcbnew.B_Fab): t.SetMirrored(True)
    if rot: t.SetTextAngleDegrees(rot)
    board.Add(t)

def rect(r): return [(r['x0'], r['y0']), (r['x1'], r['y0']), (r['x1'], r['y1']), (r['x0'], r['y1'])]

def add_zone(board, net, layer, pts, name, prio=0):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNetCode(net.GetNetCode()); z.SetZoneName(name)
    ol = z.Outline(); ol.NewOutline()
    for p in pts: ol.Append(mm(*p).x, mm(*p).y)
    z.SetLocalClearance(FromMM(0.2)); z.SetMinThickness(FromMM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)   # SMD pads solid, through-hole pads on thermals
    z.SetThermalReliefGap(FromMM(0.2)); z.SetThermalReliefSpokeWidth(FromMM(0.3))
    z.SetAssignedPriority(prio); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z); return z

def keepout(board, pts, layers, name, tracks=True, vias=True, pour=True, footprints=False):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName(name)
    ls = pcbnew.LSET(); [ls.AddLayer(l) for l in layers]; z.SetLayerSet(ls)
    z.SetDoNotAllowCopperPour(pour); z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(footprints)
    ol = z.Outline(); ol.NewOutline()
    for p in pts: ol.Append(mm(*p).x, mm(*p).y)
    board.Add(z)

def build(out_path):
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(len(LAYERS))
    for layer, name, kind in LAYERS:
        board.SetLayerName(layer, name); board.SetLayerType(layer, kind)
    ds = board.GetDesignSettings(); R = RULES
    ds.SetBoardThickness(FromMM(D.BOARD['thickness']))
    ds.SetAuxOrigin(mm(0, 0))
    ds.m_TrackMinWidth = FromMM(R['min_track']); ds.m_MinClearance = FromMM(R['min_clearance'])
    ds.m_ViasMinSize = FromMM(R['min_via_dia']); ds.m_MinThroughDrill = FromMM(R['min_drill'])
    ds.m_ViasMinAnnularWidth = FromMM(R['min_annular'])
    ds.m_CopperEdgeClearance = FromMM(R['edge_clearance']); ds.m_HoleClearance = FromMM(R['hole_clearance'])
    ds.m_HoleToHoleMin = FromMM(R['hole_to_hole'])
    ds.m_MinResolvedSpokes = 1          # a through-hole ground pin squeezed between tracks may keep a single thermal spoke
    ns = ds.m_NetSettings
    dnc = ns.GetDefaultNetclass()
    dnc.SetClearance(FromMM(R['clearance'])); dnc.SetTrackWidth(FromMM(R['track']))
    dnc.SetViaDiameter(FromMM(R['via_dia'])); dnc.SetViaDrill(FromMM(R['via_drill']))
    pnc = pcbnew.NETCLASS('Power')
    pnc.SetClearance(FromMM(R['clearance'])); pnc.SetTrackWidth(FromMM(R['power_track']))
    pnc.SetViaDiameter(FromMM(R['via_dia'])); pnc.SetViaDrill(FromMM(R['via_drill']))
    ns.SetNetclass('Power', pnc)
    mnc = pcbnew.NETCLASS('Motor')
    mnc.SetClearance(FromMM(R['clearance'])); mnc.SetTrackWidth(FromMM(R['neck_track']))
    mnc.SetViaDiameter(FromMM(R['via_dia'])); mnc.SetViaDrill(FromMM(R['via_drill']))
    ns.SetNetclass('Motor', mnc)
    for n in R['power_nets']: ns.SetNetclassPatternAssignment(n, 'Motor' if n in R['neck_nets'] else 'Power')

    nets = {}
    for n in D.all_nets():
        ni = pcbnew.NETINFO_ITEM(board, n); board.Add(ni); nets[n] = ni

    nc_names = unconnected_names()
    for c in D.COMPONENTS:
        if not c['fp']: raise RuntimeError(c['ref'] + ': no footprint')
        x, y, rot, side = placement.PLACE[c['ref']]
        f = load_fp(c['fp']); f.SetReference(c['ref']); f.SetValue(c['value'])
        board.Add(f); f.SetPosition(mm(x, y))
        if side == 'B': f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        if rot: f.Rotate(f.GetPosition(), pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
        seen = set()
        for pad in f.Pads():
            num = pad.GetNumber()
            if num in c['nets']: pad.SetNet(nets[c['nets'][num]]); seen.add(num)
            elif (c['ref'], num) in nc_names:
                nm = nc_names[(c['ref'], num)]
                if nm not in nets:
                    ni = pcbnew.NETINFO_ITEM(board, nm); board.Add(ni); nets[nm] = ni
                pad.SetNet(nets[nm])
            if (c['ref'] in ('U2', 'U4', 'U5') or (c['ref'] == 'J1' and num == 'S1')) and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)      # thermal vias and the USB shell: solid into the planes
        missing = set(c['nets']) - seen
        if missing: raise RuntimeError(f"{c['ref']}: footprint {c['fp']} has no pads {sorted(missing)}")
        f.SetPath(pcbnew.KIID_PATH('/' + D.sym_uuid(c['ref'])))
        f.SetSheetname('/'); f.SetSheetfile(D.NAME + '.kicad_sch')
        if not c['bom']: f.SetExcludedFromBOM(True); f.SetExcludedFromPosFiles(True)
        back = f.GetLayer() == pcbnew.B_Cu
        small = len(f.Pads()) <= 3
        f.Reference().SetLayer(pcbnew.B_Fab if back else pcbnew.F_Fab)       # designators on the assembly drawing only
        size = 0.6 if small else 1.0
        f.Reference().SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); f.Reference().SetTextThickness(FromMM(size * 0.15))
        f.Reference().SetPosition(f.GetBoundingBox(False).GetCenter())
        f.Value().SetVisible(False)
        for it in f.GraphicalItems():
            if it.Type() == pcbnew.PCB_TEXT_T and it.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab): it.SetVisible(False)

    draw_edges(board)

    copper = [l for l, _, _ in LAYERS]
    bridge_keepouts(board)
    keepout(board, rect(D.ANT_KEEPOUT), copper, 'ANTENNA_KEEPOUT')
    # room for the M3 screw heads and standoffs: no copper within 3 mm of each hole centre, both faces
    for i, (hx, hy) in enumerate(D.BOARD['holes']):
        keepout(board, [(hx - 3, hy - 3), (hx + 3, hy - 3), (hx + 3, hy + 3), (hx - 3, hy + 3)], [pcbnew.F_Cu, pcbnew.B_Cu], f'M3_HEAD_{i + 1}')
    # the OLED module sits in front of this area: nothing may be placed on the front face here
    keepout(board, rect(D.OLED_AREA), [pcbnew.F_Cu], 'OLED_MODULE', tracks=False, vias=False, pour=False, footprints=True)
    o = D.OLED_AREA
    for a, b in zip(rect(o), rect(o)[1:] + rect(o)[:1]): add_line(board, a, b, pcbnew.Dwgs_User, 0.15)
    add_text(board, 'OLED module 61.5 x 39.5 (in front of the board)', (o['x0'] + o['x1']) / 2, o['y1'] - 3, pcbnew.Dwgs_User, 1.5, 0.2)

    whole = [(0, 0), (W, 0), (W, H), (0, H)]
    add_zone(board, nets['GND'], pcbnew.In1_Cu, whole, 'GND plane')
    add_zone(board, nets['+3V3'], P3V3_LAYER, whole, '3V3 plane')
    add_zone(board, nets['GND'], pcbnew.F_Cu, whole, 'GND front')
    add_zone(board, nets['GND'], pcbnew.B_Cu, whole, 'GND rear')

    # silkscreen on the rear (component side): board name and a label above each connector, each moved to
    # the nearest spot where it covers no pad and no other part's outline
    add_text(board, 'DOSO main board v1', 40, H - 3.7, pcbnew.B_SilkS, 1.2, 0.18)
    labels = {'J1': 'USB', 'J6': 'USB2', 'J2': 'MOTOR', 'J3': 'CELL 1', 'J4': 'CELL 2', 'J5': 'OLED'}
    boxes = {}
    for f in board.GetFootprints():
        if f.GetLayer() != pcbnew.B_Cu: continue
        cy = f.GetCourtyard(pcbnew.B_CrtYd)
        bb = cy.BBox() if cy.OutlineCount() and f.GetReference() != 'U1' else f.GetBoundingBox(False)
        boxes[f.GetReference()] = (ToMM(bb.GetLeft()) - OX, H - (ToMM(bb.GetBottom()) - OY), ToMM(bb.GetRight()) - OX, H - (ToMM(bb.GetTop()) - OY))
    def clear(x0, y0, x1, y1):
        return x0 > 0.8 and x1 < W - 0.8 and y0 > 0.8 and y1 < H - 0.8 and not any(
            x0 < b[2] and b[0] < x1 and y0 < b[3] and b[1] < y1 for b in boxes.values())
    for ref, lab in labels.items():
        b = boxes[ref]; w, h = len(lab) * 0.95 + 0.4, 1.5
        cx0, cy0 = (b[0] + b[2]) / 2, b[3] + 1.0
        best = None
        for dy in [i * 0.25 for i in range(0, 40)]:
            for dx in [i * 0.5 for i in range(-16, 17)]:
                x, y = cx0 + dx, cy0 + dy
                if clear(x - w / 2, y - h / 2, x + w / 2, y + h / 2):
                    d = abs(dx) + dy * 1.5
                    if best is None or d < best[0]: best = (d, x, y)
        if best:
            add_text(board, lab, best[1], best[2], pcbnew.B_SilkS, 1.0, 0.15)
            boxes['label:' + ref] = (best[1] - w / 2, best[2] - h / 2, best[1] + w / 2, best[2] + h / 2)
    pcbnew.SaveBoard(out_path, board)
    return board

if __name__ == '__main__':
    out = os.path.join(BOARD_DIR, D.NAME + '.kicad_pcb')
    b = build(out)
    print('saved', out, '-', len(b.GetFootprints()), 'footprints,', b.GetNetCount() - 1, 'nets')
