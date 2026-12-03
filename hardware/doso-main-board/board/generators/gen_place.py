#!/usr/bin/env python3
"""Work out where every part of the Doso main board goes and freeze it in placement.py.

Run with KiCad's own Python (it needs pcbnew). Big parts come from design.FIXED. Every other part is
dropped into its block's rectangle (design.CLUSTERS) at the free spot closest to the pads it connects
to, trying 0 and 90 degrees. Courtyards never overlap; if a block is full the script says so and stops.

Coordinates here and in placement.py: millimetres, seen from the front, origin bottom-left, y up.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import design as D

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.normpath(os.path.join(HERE, '..'))
SHARE = next(p for p in (os.environ.get('KICAD_SHARE', ''), '/Applications/KiCad/KiCad.app/Contents/SharedSupport',
                         '/usr/share/kicad') if p and os.path.isdir(p))
GAP = 0.45           # extra space between two courtyards: room for a track, or a plane via beside a pad
# Routing room kept free around the fine-pitch chips (mm beyond their courtyard): their pins must be able
# to fan out. Without it the charger's battery pins ended up walled in by its own decoupling.
MOAT = {'U4': 2.0, 'U5': 2.0, 'U6': 0.7, 'U2': 2.6, 'U3': 1.2, 'U8': 0.8, 'U9': 0.9, 'Q1': 0.9, 'Q2': 0.8, 'Q4': 0.9,
        # the radio module, per side (left, bottom, right, top): nothing on the antenna side, the full band where
        # its busy pin rows are, less below it where the USB parts need the space
        'U1': (0.0, 1.6, 2.6, 2.6)}
STEP = 0.25          # search grid
EDGE = 0.6           # courtyard to board edge
W, H = D.BOARD['w'], D.BOARD['h']
COMMON = {'GND', '+3V3'}      # nets too widespread to pull a part anywhere
VIA_PARTS = {'U2', 'U4', 'U5'}  # their only holes are the thermal vias inside their own courtyard

SCRATCH = pcbnew.BOARD()
_SHAPES = {}

def load(spec):
    lib, name = spec.split(':')
    path = os.path.join(BOARD_DIR, 'doso.pretty') if lib == 'doso' else os.path.join(SHARE, 'footprints', lib + '.pretty')
    fp = pcbnew.FootprintLoad(path, name)
    assert fp is not None, spec
    return fp

def shape(comp, rot, side):
    """Courtyard box and pads of the part placed at the origin: x right, y up, as seen from the front."""
    key = (comp['fp'], comp['ref'] == 'U1', rot, side)
    if key not in _SHAPES: _SHAPES[key] = _shape(comp, rot, side)
    return _SHAPES[key]

def _shape(comp, rot, side):
    fp = load(comp['fp'])
    SCRATCH.Add(fp)                           # a footprint must belong to a board before it can be flipped
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    if side == 'B': fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    if rot: fp.Rotate(fp.GetPosition(), pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    mm = pcbnew.ToMM
    def box(bb): return (mm(bb.GetLeft()), -mm(bb.GetBottom()), mm(bb.GetRight()), -mm(bb.GetTop()))
    fab = pcbnew.B_Fab if side == 'B' else pcbnew.F_Fab
    body = None
    for g in fp.GraphicalItems():
        if g.GetLayer() == fab and g.Type() == pcbnew.PCB_SHAPE_T:
            b = box(g.GetBoundingBox())
            body = b if body is None else (min(body[0], b[0]), min(body[1], b[1]), max(body[2], b[2]), max(body[3], b[3]))
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if side == 'B' else pcbnew.F_CrtYd)
    court = box(cy.BBox()) if cy.OutlineCount() else body
    if comp['ref'] == 'U1': court = body          # the module's courtyard includes its antenna keep-out
    pads = [(p.GetNumber(), mm(p.GetPosition().x), -mm(p.GetPosition().y),
             mm(p.GetSize().x) / 2 + 0.4, p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)) for p in fp.Pads()]
    return court, body, pads

def moved(box, x, y, grow=0.0): return (box[0] + x - grow, box[1] + y - grow, box[2] + x + grow, box[3] + y + grow)
def overlap(a, b): return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

def main():
    comps = {c['ref']: c for c in D.COMPONENTS}
    place, rear, front, through, padpos = {}, [], [], [], {}
    # things no rear part may sit on
    for hx, hy in D.BOARD['holes']: through.append((hx - 3.4, hy - 3.4, hx + 3.4, hy + 3.4))
    k = D.ANT_KEEPOUT; rear.append((k['x0'], k['y0'], k['x1'], k['y1']))
    fl = D.ANT_FLANK; rear.append((fl['x0'], fl['y0'], fl['x1'], fl['y1']))
    n = D.NOTCH; through.append((W - n['depth'] - EDGE, n['y0'] - EDGE, W, n['y1'] + EDGE))

    def commit(ref, x, y, rot, side):
        court, body, pads = shape(comps[ref], rot, side)
        place[ref] = (round(x, 3), round(y, 3), rot, side)
        m = MOAT.get(ref, 0.0); box = moved(court, x, y)
        if isinstance(m, tuple): box = (box[0] - m[0], box[1] - m[1], box[2] + m[2], box[3] + m[3])
        else: box = (box[0] - m, box[1] - m, box[2] + m, box[3] + m)
        (rear if side == 'B' else front).append(box)
        for num, px, py, r, hole in pads:
            padpos[(ref, num)] = (x + px, y + py)
            if hole and ref not in VIA_PARTS: through.append((x + px - r, y + py - r, x + px + r, y + py + r))
        return moved(court, x, y)

    for ref, f in D.FIXED.items():
        court, body, pads = shape(comps[ref], f['rot'], f['side'])
        ax, ay = f['at']
        anchor = f.get('anchor', 'court')
        if anchor == 'court': ox, oy = (court[0] + court[2]) / 2, (court[1] + court[3]) / 2
        elif anchor == 'body': ox, oy = (body[0] + body[2]) / 2, (body[1] + body[3]) / 2
        else:                                   # a point given in footprint coordinates
            fx, fy = anchor
            if f['side'] == 'B': fx = -fx
            a = math.radians(f['rot']); fy = -fy                       # footprint y is down, ours is up
            ox, oy = fx * math.cos(a) - fy * math.sin(a), fx * math.sin(a) + fy * math.cos(a)
        box = commit(ref, ax - ox, ay - oy, f['rot'], f['side'])
        print(f'fixed {ref:4s} courtyard x {box[0]:6.2f}..{box[2]:6.2f}  y {box[1]:6.2f}..{box[3]:6.2f}')
    # fixed parts must not collide either
    fixed_rear = [(r, moved(shape(comps[r], *place[r][2:])[0], *place[r][:2])) for r in D.FIXED if place[r][3] == 'B']
    for i, (ra, a) in enumerate(fixed_rear):
        for rb, b in fixed_rear[i + 1:]:
            if overlap(a, b): print('  WARNING fixed parts overlap:', ra, rb)
    holes = [(r, n, xy) for (r, n), xy in padpos.items() if r in D.FIXED and place[r][3] == 'F' or r in ('BT1',)]
    for ra, a in fixed_rear:              # a fixed rear part must not sit on another part's through-hole pins
        for rb, n, (hx, hy) in holes:
            if ra != rb and a[0] - 1.2 < hx < a[2] + 1.2 and a[1] - 1.2 < hy < a[3] + 1.2:
                print(f'  WARNING fixed part {ra} sits on through-hole pin {rb}.{n}'); bad_fixed = True

    def nets_of(ref): return comps[ref]['nets']
    import gen_pcb as _P
    WIDE = set(_P.RULES['power_nets'])
    def targets(ref):
        """Pads already on the board that share a net with this part. Small-signal nets pull hardest (a
        feedback divider belongs at its chip's FB pin, not somewhere along the 12 V rail), then power nets,
        then the plane nets."""
        for kind in ('signal', 'power', 'plane'):
            pts = []
            for pin, net in nets_of(ref).items():
                k = 'plane' if net in COMMON else 'power' if net in WIDE else 'signal'
                if k != kind: continue
                for (r2, n2), xy in padpos.items():
                    if r2 != ref and comps[r2]['nets'].get(n2) == net: pts.append(xy)
            if pts: return pts
        return []

    failed = []
    for name, rect, groups in D.CLUSTERS:
        todo = [c['ref'] for c in D.COMPONENTS if c['group'] in groups and c['ref'] not in place and c['fp']]
        # parts tied to something already placed go first, so decoupling lands next to its chip
        pending = list(todo)
        while pending:
            def area(r):
                c = shape(comps[r], 0, 'B')[0]; return (c[2] - c[0]) * (c[3] - c[1])
            # anything tied to a placed part first; among those the big ones (output caps, sense resistors) first
            scored = [(len(targets(r)) == 0, -round(area(r)), pending.index(r), r) for r in pending]
            ref = min(scored)[3]; pending.remove(ref)
            pts = targets(ref)
            if pts:
                # aim at the nearest connected pad of the block's own chips, else the centroid
                tx = sum(p[0] for p in pts) / len(pts); ty = sum(p[1] for p in pts) / len(pts)
                near = min(pts, key=lambda p: (p[0] - tx) ** 2 + (p[1] - ty) ** 2)
                tx, ty = near
            else:
                tx, ty = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            best = None
            for rot in (0, 90):
                court, body, pads = shape(comps[ref], rot, 'B')
                x = rect[0]
                while x <= rect[2]:
                    y = rect[1]
                    while y <= rect[3]:
                        box = moved(court, x, y, GAP)
                        if (box[0] >= max(rect[0], EDGE) and box[2] <= min(rect[2], W - EDGE) and box[1] >= max(rect[1], EDGE)
                                and box[3] <= min(rect[3], H - EDGE) and not any(overlap(box, o) for o in rear)
                                and not any(overlap(box, o) for o in through)):
                            d = (x - tx) ** 2 + (y - ty) ** 2
                            if best is None or d < best[0]: best = (d, x, y, rot)
                        y += STEP
                    x += STEP
            if best is None:                 # block full: anywhere free on the board, and say so
                for rot in (0, 90):
                    court, body, pads = shape(comps[ref], rot, 'B')
                    x = EDGE
                    while x <= W - EDGE:
                        y = EDGE
                        while y <= H - EDGE:
                            box = moved(court, x, y, GAP)
                            if (box[0] >= EDGE and box[2] <= W - EDGE and box[1] >= EDGE and box[3] <= H - EDGE
                                    and not any(overlap(box, o) for o in rear) and not any(overlap(box, o) for o in through)):
                                d = (x - tx) ** 2 + (y - ty) ** 2
                                if best is None or d < best[0]: best = (d, x, y, rot)
                            y += STEP * 2
                        x += STEP * 2
                if best is not None: print(f'  note: {ref} did not fit in block {name!r}; placed {math.sqrt(best[0]):.1f} mm from its target')
            if best is None:
                failed.append((name, ref)); continue
            commit(ref, best[1], best[2], best[3], 'B')
    if failed:
        print('NO ROOM for:', failed); sys.exit(1)
    lines = ['"""Generated by gen_place.py from design.FIXED and design.CLUSTERS. Do not edit by hand.',
             'ref: (x, y, rotation, side); x, y = footprint origin in mm, front view, origin bottom-left, y up."""',
             'PLACE = {']
    for c in D.COMPONENTS:
        if c['ref'] in place: lines.append(f"    {c['ref']!r}: {place[c['ref']]!r},")
    lines.append('}')
    open(os.path.join(HERE, 'placement.py'), 'w').write('\n'.join(lines) + '\n')
    used = sum((b[2] - b[0]) * (b[3] - b[1]) for b in rear[2:])
    print(f'placed {len(place)} parts; rear courtyards cover {used:.0f} of {W * H:.0f} mm2 ({100 * used / (W * H):.0f} percent)')

if __name__ == '__main__':
    main()
