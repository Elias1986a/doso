#!/usr/bin/env python3
"""Route the Doso main board. Run with KiCad's Python after gen_pcb.py.

A plain grid router: every net is connected pad by pad with an A* search over the four signal layers
(front, In2, In3, rear; 0.05 mm grid, 45 degree moves, through vias). In2 prefers horizontal runs and In3
vertical ones, so the two inner layers do not fight. Copper already on the board is
grown by clearance + half the track width before each search, so whatever the search finds is legal.
GND and +3V3 are not routed as tracks: they live on the inner planes (and GND pours), and their surface
mount pads get a short stub and a via ("fan-out").

  route.py                 signal and power nets, then +3V3 fan-out
  route.py --fanout-drc F  also fan out the GND/+3V3 pads that the DRC report F still lists as unconnected

What cannot be routed is left for the DRC to count; the script prints the tally and never forces a track.
"""
import heapq, json, math, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I
import design as D
import gen_pcb as P

G = 0.05                                  # grid, mm
R = P.RULES
CLR = R['clearance']
SLACK = 0.035                             # rounding allowance of the grid
VIA_R, VIA_DRILL = R['via_dia'] / 2, R['via_drill']
VIA_COST = 60                             # a via costs as much as 3 mm of track
PLANE = {'GND', '+3V3'}                   # zone nets
WIDTHS = {True: (0.5, 0.4, 0.3), False: (0.15,)}   # power nets try wide first
NECK, NECK_W = 1.5, 0.25                  # within NECK mm of a fine-pitch pad a power track may be NECK_W wide
# Routed first, in this order, and locked: the switching loops, the sense resistors, USB and the load cell inputs.
# The driver's logic lines come second: they are short, and the pin plan lets them fan out side by side from
# the module corner to the driver, but only while nothing else has been laid across that corner.
CRITICAL = ['USB_DP', 'USB_DM', 'STEP', 'DIR', 'DRV_UART_TX', 'DRV_UART_RX', 'DRV_DIAG', 'DRV_EN', 'DRV_BRA', 'DRV_BRB', 'MOT_A1', 'MOT_A2', 'MOT_B1', 'MOT_B2', 'BOOST_SW', 'VBOOST_IN', 'BB_L1', 'BB_L2',
            'LC1_P', 'LC1_N', 'LC2_P', 'LC2_N', 'ADC_IN1_P', 'ADC_IN1_N', 'ADC_IN2_P', 'ADC_IN2_N', '+12V', 'VSYS']
NET_WIDTHS = {'USB_DP': (0.2,), 'USB_DM': (0.2,)}

# The TMC2209's motor and sense pins sit side by side at 0.5 mm pitch: these nets leave the pin at NECK_W and
# widen to 0.5 mm once clear of it. The converter loops and supply rails try 0.8 mm first.
for _n in ('DRV_BRA', 'DRV_BRB', 'MOT_A1', 'MOT_A2', 'MOT_B1', 'MOT_B2'): NET_WIDTHS[_n] = (0.5, 0.3)
for _n in ('BB_L1', 'BB_L2', 'BOOST_SW', '+12V', 'VSYS', 'VBUS', 'VBUS_IN', 'VBOOST_IN', 'VBAT'): NET_WIDTHS[_n] = (0.8, 0.5, 0.4, 0.3)
# Pins that every earlier run found walled in by their neighbours' tracks: each gets a stub and a via of its
# own before anything is routed, and its net is later routed to that via.
PRE_VIA = [('VBUS', 'U8', '5'), ('VSYS', 'U6', '10'), ('+3V0A', 'C25', '1'), ('CHG_ILIM', 'U4', '12'),
           ('LS_GATE', 'Q4', '3'), ('CC1', 'J1', 'A5'), ('CC2', 'J1', 'B5')]
FINE = {'U1', 'U2', 'U3', 'U4', 'U5', 'U6', 'U8', 'U9', 'Q1', 'J1'}       # fine-pitch parts whose pins need a way out
# With --usb-front the USB pair is steered to the front layer, which lies directly over the ground plane:
# a step on any other layer costs several times as much, so both lines drop to the front beside their pads.
NET_LAYER_COST = {}
if '--usb-front' in sys.argv:
    for _n in ('USB_DP', 'USB_DM'): NET_LAYER_COST[_n] = {l: 4.0 for l in range(1, len(P.SIGNAL_LAYERS))}
REAR_ONLY = {'USB_DP', 'USB_DM', 'LC1_P', 'LC1_N', 'LC2_P', 'LC2_N', 'ADC_IN1_P', 'ADC_IN1_N', 'ADC_IN2_P', 'ADC_IN2_N'}   # rear layer first: beside their parts, no vias
OX, OY = D.SHEET_ORIGIN
W, H = D.BOARD['w'], D.BOARD['h']
NX, NY = int(round(W / G)) + 1, int(round(H / G)) + 1
LAYER = P.SIGNAL_LAYERS                   # six layers: F, In2, In3, B. Four: F, In2 (mixed with the +3V3 pour), B
NL = len(LAYER); ALL = tuple(range(NL)); REAR = NL - 1
# layer -> cost of a horizontal, vertical step. Six layers: In2 runs across, In3 up and down. Four layers:
# a track on In2 cuts the +3V3 pour, so it costs double and is used only where the outer layers are full.
DIRCOST = {1: (1.0, 1.7), 2: (1.7, 1.0)} if NL == 4 else ({1: (2.0, 2.0)} if NL == 3 else {})
BOARD_PATH = os.path.join(P.BOARD_DIR, D.NAME + '.kicad_pcb')

def cell(xmm, ymm): return int(round((xmm - OX) / G)), int(round((ymm - OY) / G))
def pos(ix, iy): return VECTOR2I(FromMM(OX + ix * G), FromMM(OY + iy * G))

def disk(r_mm):
    r = r_mm / G; n = int(math.ceil(r))
    return [(dy, dx) for dy in range(-n, n + 1) for dx in range(-n, n + 1) if dx * dx + dy * dy <= r * r]
_DISK = {}
def dilate(mask, r_mm):
    """Grow a boolean map by a disk of radius r_mm."""
    key = round(r_mm, 3)
    if key not in _DISK: _DISK[key] = disk(r_mm)
    out = np.zeros_like(mask); h, w = mask.shape[-2:]
    for dy, dx in _DISK[key]:
        ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
        xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
        out[..., yd, xd] |= mask[..., ys, xs]
    return out

class Router:
    def __init__(self, board):
        self.b = board
        self.own = np.zeros((NL, NY, NX), dtype=np.int32)       # 0 free, net code, -1 fixed obstacle
        self.novia = np.zeros((NY, NX), dtype=bool)            # no via centre here
        self.link = np.zeros((NY, NX), dtype=bool)             # front and rear copper are joined here (via or through-hole pad)
        self.vias = []                                         # (ix, iy, net)
        self.codes = {n: board.GetNetcodeFromNetname(n) for n in D.all_nets()}
        self.names = {v: k for k, v in self.codes.items()}
        self.pads = {}                                         # net -> [dict]
        self.stats = dict(routed=0, failed=[], necked=[], vias=0, length=0.0)
        self.lock = False
        self._static(); self._pads(); self._existing()

    # ---- obstacle map ---------------------------------------------------------------------------
    def box(self, layers, x0, y0, x1, y1, value, grow=0.0):
        a, b = cell(x0 - grow, y0 - grow); c, d = cell(x1 + grow, y1 + grow)
        a, b, c, d = max(a, 0), max(b, 0), min(c, NX - 1), min(d, NY - 1)
        if a > c or b > d: return
        for l in layers:
            sub = self.own[l, b:d + 1, a:c + 1]
            if value == -1: sub[...] = -1
            else: sub[(sub != 0) & (sub != value)] = -1; sub[sub == 0] = value
    def brd(self, r):          # design.py rectangle (front view, y up) -> sheet mm
        return OX + r['x0'], OY + H - r['y1'], OX + r['x1'], OY + H - r['y0']
    def _static(self):
        e = R['edge_clearance']
        self.own[:, :, :int(e / G) + 1] = -1; self.own[:, :, NX - int(e / G) - 1:] = -1
        self.own[:, :int(e / G) + 1, :] = -1; self.own[:, NY - int(e / G) - 1:, :] = -1
        n = D.NOTCH
        self.box(ALL, OX + W - n['depth'], OY + H - n['y1'], OX + W, OY + H - n['y0'], -1, e)
        self.box(ALL, *self.brd(D.ANT_KEEPOUT), -1)
        self.box(ALL, *self.brd(D.ANT_FLANK), -1)
        for hx, hy in D.BOARD['holes']:
            self.box(ALL, OX + hx - 3, OY + H - hy - 3, OX + hx + 3, OY + H - hy + 3, -1)
    def _pads(self):
        for f in self.b.GetFootprints():
            ref = f.GetReference()
            for p in f.Pads():
                bb = p.GetBoundingBox()
                x0, y0, x1, y1 = ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom())
                if y1 < OY or y0 > OY + H or x1 < OX or x0 > OX + W: continue      # on the snap-off tab: outside the routing grid
                net = p.GetNetname(); code = p.GetNetCode()
                layers = [i for i, l in enumerate(LAYER) if p.IsOnLayer(l)]
                hole = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
                if hole: layers = list(ALL)
                routable = code > 0 and not net.startswith('unconnected-')
                bare = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH      # no annulus: the hole clearance rule applies
                self.box(layers, x0, y0, x1, y1, code if routable else -1, G / 2 + (R['hole_clearance'] - CLR if bare else 0))
                if hole and routable:
                    a, b = cell(x0, y0); c, d = cell(x1, y1); self.link[max(b, 0):d + 1, max(a, 0):c + 1] = True
                a, b = cell(x0 - 0.35, y0 - 0.35); c, d = cell(x1 + 0.35, y1 + 0.35)
                self.novia[max(b, 0):d + 1, max(a, 0):c + 1] = True
                if routable:
                    self.pads.setdefault(net, []).append(dict(ref=ref, num=p.GetNumber(), layers=layers, hole=hole,
                        box=(x0, y0, x1, y1), c=(ToMM(p.GetPosition().x), ToMM(p.GetPosition().y))))
        # nothing but the module's own pads may put a via under the radio module
        for f in self.b.GetFootprints():
            if f.GetReference() == 'U1':
                xs = [ToMM(p.GetPosition().x) for p in f.Pads()]; ys = [ToMM(p.GetPosition().y) for p in f.Pads()]
                a, b = cell(min(xs), min(ys)); c, d = cell(max(xs), max(ys))
                self.novia[b:d + 1, a:c + 1] = True

    def _existing(self):
        """Tracks and vias already on the board (a second run after the first pass) are obstacles too."""
        for t in self.b.GetTracks():
            net = t.GetNetname()
            if net not in self.codes: continue
            if not (OY <= ToMM(t.GetPosition().y) <= OY + H): continue                # on the snap-off tab
            if t.Type() == pcbnew.PCB_VIA_T:
                ix, iy = cell(ToMM(t.GetPosition().x), ToMM(t.GetPosition().y))
                self.stamp(net, ALL, ix, iy, VIA_R); self.vias.append((ix, iy, net))
                n = int(0.65 / G); self.novia[max(iy - n, 0):iy + n + 1, max(ix - n, 0):ix + n + 1] = True
                k = int(VIA_R / G); self.link[max(iy - k, 0):iy + k + 1, max(ix - k, 0):ix + k + 1] = True
            else:
                if t.GetLayer() not in LAYER: continue
                l = LAYER.index(t.GetLayer())
                a = cell(ToMM(t.GetStart().x), ToMM(t.GetStart().y)); b = cell(ToMM(t.GetEnd().x), ToMM(t.GetEnd().y))
                n = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
                for i in range(n + 1):
                    self.stamp(net, (l,), a[0] + (b[0] - a[0]) * i // n, a[1] + (b[1] - a[1]) * i // n, ToMM(t.GetWidth()) / 2)

    def pad_cells(self, pad, shrink=True):
        x0, y0, x1, y1 = pad['box']
        s = min(0.08, (x1 - x0) * 0.25, (y1 - y0) * 0.25) if shrink else 0
        a, b = cell(x0 + s, y0 + s); c, d = cell(x1 - s, y1 - s)
        if a > c: a = c = (a + c) // 2
        if b > d: b = d = (b + d) // 2
        return a, b, c, d

    # ---- copper -----------------------------------------------------------------------------------
    def add_track(self, net, l, a, b, w):
        t = pcbnew.PCB_TRACK(self.b); t.SetStart(pos(*a)); t.SetEnd(pos(*b)); t.SetLayer(LAYER[l])
        t.SetWidth(FromMM(w)); t.SetNetCode(self.codes[net]); t.SetLocked(self.lock); self.b.Add(t)
        self.stats['length'] += math.hypot(a[0] - b[0], a[1] - b[1]) * G
    def add_via(self, net, ix, iy):
        v = pcbnew.PCB_VIA(self.b); v.SetPosition(pos(ix, iy)); v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        try: v.SetWidth(pcbnew.F_Cu, FromMM(R['via_dia']))        # KiCad 9: width is per layer
        except TypeError: v.SetWidth(FromMM(R['via_dia']))
        v.SetDrill(FromMM(VIA_DRILL)); v.SetNetCode(self.codes[net]); v.SetLocked(self.lock); self.b.Add(v)
        self.vias.append((ix, iy, net)); self.stats['vias'] += 1
        k = int(VIA_R / G); self.link[max(iy - k, 0):iy + k + 1, max(ix - k, 0):ix + k + 1] = True
        self.stamp(net, ALL, ix, iy, VIA_R)
        n = int(0.65 / G); self.novia[max(iy - n, 0):iy + n + 1, max(ix - n, 0):ix + n + 1] = True
    def stamp(self, net, layers, ix, iy, r_mm, tree=None):
        n = int(math.ceil(r_mm / G)); code = self.codes[net]
        y0, y1, x0, x1 = max(iy - n, 0), min(iy + n, NY - 1), max(ix - n, 0), min(ix + n, NX - 1)
        for l in layers:
            sub = self.own[l, y0:y1 + 1, x0:x1 + 1]
            sub[(sub != 0) & (sub != code)] = -1; sub[sub == 0] = code
            if tree is not None: tree[l, y0:y1 + 1, x0:x1 + 1] = 1

    # ---- search -----------------------------------------------------------------------------------
    def search(self, net, sources, tree, width, window, want_via_spot=False, layers=ALL, limit=600000, neck=None, lcost=None):
        """A* from the source cells to any cell of tree (or, for a fan-out, to a legal via spot).
        Returns the path as [(layer, ix, iy)] or None."""
        code = self.codes[net]
        m = int(1.5 / G)
        wx0, wy0, wx1, wy1 = max(window[0] - m, 0), max(window[1] - m, 0), min(window[2] + m, NX - 1), min(window[3] + m, NY - 1)
        sub = self.own[:, wy0:wy1 + 1, wx0:wx1 + 1]
        foreign = (sub != 0) & (sub != code)
        blk = dilate(foreign, CLR + width / 2 + SLACK)
        if neck is not None and neck[0] < width:
            nm = neck[1][wy0:wy1 + 1, wx0:wx1 + 1]
            if nm.any(): blk = np.where(nm[None], dilate(foreign, CLR + neck[0] / 2 + SLACK), blk)
        vblk = dilate(foreign, CLR + VIA_R + SLACK)
        viaok = ~(vblk.any(axis=0) | self.novia[wy0:wy1 + 1, wx0:wx1 + 1])
        # copper just outside the cut-out is invisible here, so the rim of the cut-out is out of bounds
        rim = int(math.ceil((CLR + VIA_R + SLACK) / G)) + 1
        for a in (blk, ):
            a[:, :rim, :] = True; a[:, -rim:, :] = True; a[:, :, :rim] = True; a[:, :, -rim:] = True
        viaok[:rim, :] = False; viaok[-rim:, :] = False; viaok[:, :rim] = False; viaok[:, -rim:] = False
        ww, wh = wx1 - wx0 + 1, wy1 - wy0 + 1
        B = [blk[l].tobytes() for l in ALL]
        V = viaok.tobytes()
        T = [tree[l, wy0:wy1 + 1, wx0:wx1 + 1].tobytes() for l in ALL] if tree is not None else None
        # heuristic anchor: centre of the target cells inside the window
        if tree is not None:
            ys, xs = np.nonzero(tree[:, wy0:wy1 + 1, wx0:wx1 + 1].any(axis=0))
            if len(xs) == 0: return None
            pick = np.linspace(0, len(xs) - 1, min(len(xs), 12)).astype(int)
            anchors = [(int(xs[i]), int(ys[i])) for i in pick]
        else: anchors = []
        def h(x, y):
            best = 0 if not anchors else 1e9
            for ax, ay in anchors:
                dx, dy = abs(x - ax), abs(y - ay)
                d = (dx + dy) + (1.4142 - 2) * min(dx, dy)
                if d < best: best = d
            return best * 1.5          # weighted: a slightly longer track for a much shorter search
        heap, g, parent = [], {}, {}
        for l, ix, iy in sources:
            x, y = ix - wx0, iy - wy0
            if not (0 <= x < ww and 0 <= y < wh) or l not in layers: continue
            i = y * ww + x
            if B[l][i]: continue
            k = (l * wh + y) * ww + x
            g[k] = 0.0; parent[k] = -1; heapq.heappush(heap, (h(x, y), k))
        plane = wh * ww; done = None
        MOVES = []
        for l in ALL:
            hc, vc = DIRCOST.get(l, (1.0, 1.0))
            if lcost: hc, vc = lcost.get(l, 1.0), lcost.get(l, 1.0)
            dc = 1.4142 * (hc + vc) / 2
            MOVES.append(((1, 0, hc), (-1, 0, hc), (0, 1, vc), (0, -1, vc), (1, 1, dc), (1, -1, dc), (-1, 1, dc), (-1, -1, dc)))
        while heap and limit:
            f, k = heapq.heappop(heap)
            l, i = divmod(k, plane); y, x = divmod(i, ww); gk = g[k]
            if f - h(x, y) > gk + 1e-6: continue          # stale entry
            limit -= 1
            if T is not None and T[l][i]: done = k; break
            if want_via_spot and V[i] and gk >= 0.25 / G: done = k; break
            for dx, dy, c in MOVES[l]:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < ww and 0 <= ny < wh): continue
                ni = ny * ww + nx
                if B[l][ni]: continue
                nk = l * plane + ni; ng = gk + c
                if ng < g.get(nk, 1e18):
                    g[nk] = ng; parent[nk] = k; heapq.heappush(heap, (ng + h(nx, ny), nk))
            if len(layers) > 1 and not want_via_spot and V[i]:
                for ol in layers:
                    if ol == l or B[ol][i]: continue
                    nk = ol * plane + i; ng = gk + VIA_COST
                    if ng < g.get(nk, 1e18):
                        g[nk] = ng; parent[nk] = k; heapq.heappush(heap, (ng + h(x, y), nk))
        if done is None: return None
        path = []; k = done
        while k != -1:
            l, i = divmod(k, plane); y, x = divmod(i, ww); path.append((l, x + wx0, y + wy0)); k = parent[k]
        return path[::-1]

    def lay(self, net, path, width, tree=None, neck=None):
        """Turn a cell path into tracks and vias and record the copper. Inside the neck area of a
        fine-pitch pad (neck = (narrow width, mask)) the track is drawn at the narrow width."""
        def wof(c): return neck[0] if neck is not None and neck[0] < width and neck[1][c[2], c[1]] else width
        run = None                                   # (layer, start cell, direction, width)
        def flush(end):
            if run is not None and run[1][1:] != end[1:]: self.add_track(net, run[0], run[1][1:], end[1:], run[3])
        for a, b in zip(path, path[1:]):
            if a[0] != b[0]:
                flush(a); run = None
                self.add_via(net, a[1], a[2])
                if tree is not None: tree[:, a[2], a[1]] = 1
                continue
            d = (b[1] - a[1], b[2] - a[2]); w = min(wof(a), wof(b))
            if run is None or run[2] != d or run[3] != w:
                flush(a); run = (a[0], a, d, w)
        flush(path[-1])
        for c in path: self.stamp(net, (c[0],), c[1], c[2], wof(c) / 2, tree)

    def window_of(self, cells, tree, margin_mm):
        xs = [c[1] for c in cells]; ys = [c[2] for c in cells]
        ty, tx = np.nonzero(tree.any(axis=0))
        m = int(margin_mm / G)
        return (min(min(xs), int(tx.min())) - m, min(min(ys), int(ty.min())) - m, max(max(xs), int(tx.max())) + m, max(max(ys), int(ty.max())) + m)

    def grow(self, net, tree, seeds):
        """Add to tree all copper of the net that is already joined to the seed cells."""
        code = self.codes[net]; own = self.own; link = self.link
        stack = [s for s in seeds if own[s[0], s[2], s[1]] == code and not tree[s[0], s[2], s[1]]]
        for l, x, y in stack: tree[l, y, x] = 1
        while stack:
            l, x, y = stack.pop()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < NX and 0 <= yy < NY and not tree[l, yy, xx] and own[l, yy, xx] == code:
                        tree[l, yy, xx] = 1; stack.append((l, xx, yy))
            if link[y, x]:
                for ol in ALL:
                    if not tree[ol, y, x] and own[ol, y, x] == code:
                        tree[ol, y, x] = 1; stack.append((ol, x, y))

    def route_net(self, net, resume=False):
        pads = self.pads.get(net, [])
        if len(pads) < 2: return
        for n_, ref, num in PRE_VIA:                 # the pin's own via (laid in the planes-first stage) is a start point too
            if n_ != net: continue
            for p in pads:
                if (p['ref'], p['num']) != (ref, num) or p.get('pre'): continue
                p['pre'] = True; a, b, c, d = self.pad_cells(p)
                local = np.zeros((NL, NY, NX), dtype=np.uint8)
                self.grow(net, local, [(l, x, y) for l in p['layers'] for y in range(b, d + 1) for x in range(a, c + 1)])
                for vx, vy, vn in self.vias:
                    if vn == net and local[:, vy, vx].any(): p.setdefault('extra', []).extend((l, vx, vy) for l in ALL)
        power = net in R['power_nets']
        widths = NET_WIDTHS.get(net, WIDTHS[power])
        tree = np.zeros((NL, NY, NX), dtype=np.uint8)
        neck = None
        if power:
            nm = np.zeros((NY, NX), dtype=bool)
            for p in pads:
                if p['ref'] in FINE and not p['hole']:
                    x0, y0, x1, y1 = p['box']; a, b = cell(x0 - NECK, y0 - NECK); c, d = cell(x1 + NECK, y1 + NECK)
                    nm[max(b, 0):d + 1, max(a, 0):c + 1] = True
            if nm.any(): neck = (NECK_W, nm)
        def join(p):
            a, b, c, d = self.pad_cells(p)
            for l in p['layers']: tree[l, b:d + 1, a:c + 1] = 1
            for l, x, y in p.get('extra', []): tree[l, y, x] = 1
            if resume:                   # copper already on the board that hangs on this pad comes along
                self.grow(net, tree, [(l, x, y) for l in p['layers'] for y in range(b, d + 1) for x in range(a, c + 1)])
        todo = list(pads)
        first = min(todo, key=lambda p: sum(math.hypot(p['c'][0] - q['c'][0], p['c'][1] - q['c'][1]) for q in pads))
        todo.remove(first); join(first); done = [first]; retried = set()
        while todo:
            p = min(todo, key=lambda p: min(math.hypot(p['c'][0] - q['c'][0], p['c'][1] - q['c'][1]) for q in done))
            todo.remove(p)
            a, b, c, d = self.pad_cells(p)
            src = [(l, x, y) for l in p['layers'] for y in range(b, d + 1) for x in range(a, c + 1)] + p.get('extra', [])
            if any(tree[l, y, x] for l, x, y in src):              # already joined (stacked pads, or routed earlier)
                join(p); done.append(p); continue
            path = None
            lcost = NET_LAYER_COST.get(net)
            for layers in (((REAR,), ALL) if net in REAR_ONLY and not lcost else (ALL,)):
                for width in widths:
                    tries = ((4.0, 300000), (12.0, 800000), (100.0, 7000000))
                    if width != widths[-1] or layers == (REAR,): tries = tries[:2]   # the board-wide search only as a last resort
                    for margin, limit in tries:
                        path = self.search(net, src, tree, width, self.window_of(src, tree, margin), limit=limit, layers=layers, neck=neck, lcost=lcost)
                        if path: break
                    if path: break
                if path: break
            if path is None and id(p) not in retried and todo:      # try again once the rest of the net is in
                retried.add(id(p)); todo.append(p); p['_far'] = True; continue
            if path is None:
                code = self.codes[net]; free = 0
                for l, x, y in src:
                    near = self.own[l, max(y - 5, 0):y + 6, max(x - 5, 0):x + 6]
                    free += not ((near != 0) & (near != code)).any()
                self.stats['failed'].append(f"{net}: {p['ref']}.{p['num']} ({free} of {len(src)} start cells open)"); continue
            if power and width < 0.5: self.stats['necked'].append((net, p['ref'], width))
            self.lay(net, path, width, tree, neck); join(p); done.append(p); self.stats['routed'] += 1

    def fanout(self, net, pad):
        """Stub and via from a surface-mount pad to the plane of its net."""
        if pad['hole']: return True
        a, b, c, d = self.pad_cells(pad)
        l = pad['layers'][0]
        src = [(l, x, y) for y in range(b, d + 1) for x in range(a, c + 1)]
        for width in (0.4, 0.25, 0.15):
            m = int(3.0 / G)
            path = self.search(net, src, None, width, (a - m, b - m, c + m, d + m), want_via_spot=True, layers=(l,))
            if path:
                self.lay(net, path, width); self.add_via(net, path[-1][1], path[-1][2]); return True
        self.stats['failed'].append(f"{net} fan-out: {pad['ref']}.{pad['num']}"); return False

    def escapes(self, refs, length=0.7, only=None):
        """Give every signal pad of the fine-pitch parts a short straight stub pointing away from the part,
        before anything else is routed, so that a neighbour's track can never wall a pin in."""
        for f in self.b.GetFootprints():
            ref = f.GetReference()
            if ref not in refs: continue
            fc = f.GetBoundingBox(False).GetCenter(); fx, fy = ToMM(fc.x), ToMM(fc.y)
            xs = [ToMM(p.GetPosition().x) for p in f.Pads()]; ys = [ToMM(p.GetPosition().y) for p in f.Pads()]
            fx, fy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            for net, pads in self.pads.items():
                if net in PLANE or (only is not None and net not in only): continue
                for p in pads:
                    if p['ref'] != ref or p['hole']: continue
                    x0, y0, x1, y1 = p['box']; cx, cy = p['c']
                    wide, tall = x1 - x0, y1 - y0
                    if abs(wide - tall) < 0.05: continue                      # square pad: no clear direction
                    if wide > tall: dx, dy, half = (1 if cx > fx else -1), 0, wide / 2
                    else: dx, dy, half = 0, (1 if cy > fy else -1), tall / 2
                    l = p['layers'][0]; code = self.codes[net]
                    a = cell(cx, cy); b = cell(cx + dx * (half + length), cy + dy * (half + length))
                    n = max(abs(b[0] - a[0]), abs(b[1] - a[1])); ok = True; cells = []
                    for i in range(n + 1):
                        ix, iy = a[0] + dx * i * (1 if dx else 0), a[1] + dy * i * (1 if dy else 0)
                        ix, iy = a[0] + (b[0] - a[0]) * i // max(n, 1), a[1] + (b[1] - a[1]) * i // max(n, 1)
                        q = 5 if net not in R['power_nets'] else 6        # clearance + half the stub, in cells
                        near = self.own[l, max(iy - q, 0):iy + q + 1, max(ix - q, 0):ix + q + 1]
                        if ((near != 0) & (near != code)).any(): ok = False; break
                        cells.append((l, ix, iy))
                    if not ok or len(cells) < 3: continue
                    sw = 0.15 if net not in R['power_nets'] else max(0.15, min(0.25, round(min(wide, tall) - 0.001, 2)))
                    self.add_track(net, l, cells[0][1:], cells[-1][1:], sw)
                    for _, ix, iy in cells: self.stamp(net, (l,), ix, iy, sw / 2)
                    p.setdefault('extra', []).append(cells[-1])

    def plane_join(self, net, skip=()):
        """Make every surface-mount pad of a plane net reach its plane: either its copper already hangs on a
        via or through-hole pad of the net, or it gets its own via, or a track to copper that has one."""
        code = self.codes[net]
        tree = np.zeros((NL, NY, NX), dtype=np.uint8)
        ys, xs = np.nonzero(self.link & (self.own == code).any(axis=0))
        self.grow(net, tree, [(l, int(x), int(y)) for x, y in zip(xs, ys) for l in ALL])
        joined = vias = tracks = 0
        for p in self.pads.get(net, []):
            if p['hole'] or p['ref'] in skip: continue
            a, b, c, d = self.pad_cells(p)
            src = [(l, x, y) for l in p['layers'] for y in range(b, d + 1) for x in range(a, c + 1)]
            # does copper already on this pad lead to the plane?
            before = int(tree.sum())
            if any(tree[l, y, x] for l, x, y in src): joined += 1; continue
            local = np.zeros_like(tree); self.grow(net, local, src)
            if (local & tree).any(): tree |= local; joined += 1; continue
            n_fail = len(self.stats['failed'])
            if self.fanout(net, p):
                vx, vy = self.vias[-1][0], self.vias[-1][1]
                self.grow(net, tree, [(l, vx, vy) for l in ALL]); vias += 1; continue
            del self.stats['failed'][n_fail:]
            path = None
            for width in (0.3, 0.15):
                for margin, limit in ((4.0, 300000), (12.0, 800000)):
                    path = self.search(net, src, tree, width, self.window_of(src, tree, margin), limit=limit)
                    if path: break
                if path: break
            if path is None:
                self.stats['failed'].append(f"{net} to plane: {p['ref']}.{p['num']}"); continue
            self.lay(net, path, width, tree); self.grow(net, tree, src); tracks += 1
        print(f'{net}: {joined} pads already on the plane, {vias} given a via, {tracks} tracked to one')

    def pour_links(self, net='+3V3'):
        """Four layers with the mixed In2: tracks on In2 cut the +3V3 pour into islands. Read the filled pour,
        group the net's vias and through-hole pads by the island they stand in, and track every group that is
        not on the largest island to it, on any layer."""
        code = self.codes[net]
        zone = next((z for z in self.b.Zones() if z.GetNetname() == net and z.IsOnLayer(P.P3V3_LAYER)), None)
        if zone is None: return
        polys = zone.GetFilledPolysList(P.P3V3_LAYER); n = polys.OutlineCount()
        pts = [(ix, iy) for ix, iy, nn in self.vias if nn == net]
        pts += [cell(*p['c']) for p in self.pads.get(net, []) if p['hole']]
        groups = {}
        for k, (ix, iy) in enumerate(pts):
            v = pos(ix, iy); isl = next((i for i in range(n) if polys.Contains(v, i)), -1 - k)
            groups.setdefault(isl, []).append((ix, iy))
        if not groups: return
        main = max(groups, key=lambda g: len(groups[g]))
        tree = np.zeros((NL, NY, NX), dtype=np.uint8)
        self.grow(net, tree, [(l, x, y) for x, y in groups[main] for l in ALL])
        linked = already = 0
        mx = sum(x for x, y in groups[main]) / len(groups[main]); my = sum(y for x, y in groups[main]) / len(groups[main])
        for g in sorted((g for g in groups if g != main), key=lambda g: -len(groups[g])):
            src = [(l, x, y) for x, y in groups[g] for l in ALL]
            local = np.zeros_like(tree); self.grow(net, local, src)
            if (local & tree).any(): tree |= local; already += 1; continue
            path = None
            for width in (0.5, 0.3, 0.2):
                for margin, limit in ((4.0, 300000), (15.0, 1500000)):
                    path = self.search(net, src, tree, width, self.window_of(src, tree, margin), limit=limit)
                    if path: break
                if path: break
            if path is None:
                x, y = groups[g][0]
                self.stats['failed'].append(f"{net} island at ({x * G:.1f}, {H - y * G:.1f}) with {len(groups[g])} vias"); continue
            self.lay(net, path, width, tree); tree |= local; self.grow(net, tree, src); linked += 1
        print(f"{net} pour: {n} islands, {len(groups)} groups of vias; {already} already joined by tracks, {linked} linked now")

    def stitch(self, pitch=3.0):
        """GND vias on a grid wherever one fits, tying the front and rear pours to the ground plane."""
        code = self.codes['GND']
        foreign = (self.own != 0) & (self.own != code)
        vb = dilate(foreign, CLR + VIA_R + SLACK)
        ok = ~vb.any(axis=0)
        n = int(pitch / G); placed = 0
        for iy in range(n, NY - n, n):
            for ix in range(n, NX - n, n):
                if ok[iy, ix] and not self.novia[iy, ix]:
                    self.add_via('GND', ix, iy); placed += 1
        return placed

    def reserve(self, refs, length=1.3, long_refs=('U1', 'U2'), long_length=2.3):
        """Keep the exit lane in front of every signal and power pin of the fine-pitch parts free of other
        nets' tracks and vias for the stages run by this script. Nothing is drawn: the lane is only marked as
        belonging to the pin's net, so that plane vias and power tracks laid first cannot wall a pin in.
        Freerouting later sees the lanes as plain free space."""
        lanes = 0
        for f in self.b.GetFootprints():
            ref = f.GetReference()
            if ref not in refs: continue
            xs = [ToMM(p.GetPosition().x) for p in f.Pads()]; ys = [ToMM(p.GetPosition().y) for p in f.Pads()]
            fx, fy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            for net, pads in self.pads.items():
                if net in PLANE: continue
                code = self.codes[net]
                for p in pads:
                    if p['ref'] != ref or p['hole']: continue
                    x0, y0, x1, y1 = p['box']; cx, cy = p['c']
                    wide, tall = x1 - x0, y1 - y0
                    if abs(wide - tall) < 0.05: continue
                    if wide > tall: dx, dy, half = (1 if cx > fx else -1), 0, wide / 2
                    else: dx, dy, half = 0, (1 if cy > fy else -1), tall / 2
                    l = p['layers'][0]
                    a = cell(cx + dx * half, cy + dy * half); n = int((long_length if ref in long_refs else length) / G)
                    for i in range(n + 1):
                        ix, iy = a[0] + dx * i, a[1] + dy * i
                        if not (7 <= ix < NX - 7 and 7 <= iy < NY - 7): break
                        sub = self.own[l, iy - 2:iy + 3, ix - 2:ix + 3]
                        if ((sub != 0) & (sub != code)).any(): break
                        sub[sub == 0] = code
                        self.novia[iy - 6:iy + 7, ix - 6:ix + 7] = True
                    lanes += 1
        return lanes

    def module_ground(self):
        """GND vias between the nine ground pads under the radio module (the datasheet's thermal-pad vias)."""
        eps = [p for p in self.pads.get('GND', []) if p['ref'] == 'U1' and p['num'] == '61']
        if len(eps) != 9: return
        xs = sorted({round(p['c'][0], 3) for p in eps}); ys = sorted({round(p['c'][1], 3) for p in eps})
        for x in ((xs[0] + xs[1]) / 2, (xs[1] + xs[2]) / 2):
            for y in ((ys[0] + ys[1]) / 2, (ys[1] + ys[2]) / 2):
                self.add_via('GND', *cell(x, y))

def main():
    t0 = time.time()
    board = pcbnew.LoadBoard(BOARD_PATH)
    if '--rip' in sys.argv:                      # take out the unlocked copper of these nets so they can be laid again
        rip = set(sys.argv[sys.argv.index('--rip') + 1].split(','))
        gone = [t for t in board.GetTracks() if t.GetNetname() in rip and (not t.IsLocked() or '--rip-locked' in sys.argv)]
        for t in gone: board.Delete(t)
        print('ripped up', len(gone), 'tracks and vias of', ', '.join(sorted(rip)))
    r = Router(board)
    drc = sys.argv[sys.argv.index('--fanout-drc') + 1] if '--fanout-drc' in sys.argv else None
    stage = sys.argv[sys.argv.index('--stage') + 1] if '--stage' in sys.argv else 'all'
    def span(n):
        xs = [p['c'][0] for p in r.pads[n]]; ys = [p['c'][1] for p in r.pads[n]]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))
    routable = [n for n in r.pads if n not in PLANE]
    first = [n for n in CRITICAL if n in routable] + sorted((n for n in routable if n in R['power_nets'] and n not in CRITICAL), key=span)
    rest = sorted((n for n in routable if n not in first), key=span)
    if drc is not None:
        d = json.load(open(drc)); wanted = set()
        for u in d['unconnected_items']:
            for it in u['items']:
                m = re.search(r'[Pp]ad (\S+) \[(GND|\+3V3)\] of (\S+)', it['description'])
                if m: wanted.add((m.group(2), m.group(3), m.group(1)))
        for net, ref, num in sorted(wanted):
            for p in r.pads.get(net, []):
                if p['ref'] == ref and p['num'] == num: r.fanout(net, p)
    else:
        if stage in ('all', 'power'):
            r.lock = True                         # power and critical nets are not to be ripped up by anything later
            if not r.vias: r.module_ground()
            r.reserve(FINE)
            # stubs only for the nets routed here; the signal stage (own router) adds its own, Freerouting needs none
            r.escapes({'U1', 'U2', 'U3', 'U4', 'U5', 'U6', 'U8', 'U9', 'Q1', 'J1'}, only=set(first) if stage == 'power' else None)
            for n in first: r.route_net(n)
            for p in r.pads.get('+3V3', []): r.fanout('+3V3', p)
            r.lock = False
        if stage == 'patch':
            # Last gaps on a routed board: the same search as 'resume', but a via may now stand right beside a
            # pad (0.25 mm from its edge; copper clearance to other nets still holds) and under the radio
            # module, which the earlier stages keep free so that pins are not walled in by vias.
            r.novia[:] = False
            q = int(0.25 / G)
            for pads in r.pads.values():
                for p in pads:
                    a, b, c, d = r.pad_cells(p, shrink=False)
                    r.novia[max(b - q, 0):d + q + 1, max(a - q, 0):c + q + 1] = True
            n = int(0.65 / G)
            for ix, iy, _ in r.vias: r.novia[max(iy - n, 0):iy + n + 1, max(ix - n, 0):ix + n + 1] = True
        if stage in ('resume', 'patch'):         # finish what another router left open, joining existing copper
            if stage == 'resume': r.escapes({'U2', 'U4', 'U5', 'U6'}, length=0.5, only=set(R['power_nets']))
            todo = first + rest
            if '--only-drc' in sys.argv:         # only the nets KiCad's DRC still lists as unconnected
                d = json.load(open(sys.argv[sys.argv.index('--only-drc') + 1]))
                open_nets = {m for u in d['unconnected_items'] for it in u['items'] for m in re.findall(r'\[([^\]]+)\]', it['description'])}
                todo = [n for n in todo if n in open_nets]
                print('open nets after Freerouting:', ', '.join(todo) or 'none')
                for n in todo:                   # last resort for a short power stub
                    if n in R['power_nets']: NET_WIDTHS[n] = tuple(NET_WIDTHS.get(n, WIDTHS[True])) + (0.2,)
            if '--nets' in sys.argv:             # these nets, in this order
                todo = sys.argv[sys.argv.index('--nets') + 1].split(',')
            if '--reverse' in sys.argv:          # search from the other end (a boxed-in pad is the better start)
                for n in todo: r.pads[n].reverse()
            for n in todo: r.route_net(n, resume=True)
        if stage == 'planes-first':
            # before anything is routed: a via beside every ground and 3.3 V pad, so the inner planes carry
            # those nets and nothing depends on the rear pour. The module's own ground pads are joined later.
            r.lock = True
            r.module_ground()
            print('pin exit lanes reserved:', r.reserve(FINE))
            got = sum(r.fanout(net, p) for net, ref, num in PRE_VIA for p in r.pads.get(net, []) if (p['ref'], p['num']) == (ref, num))
            print('pins given their own via first:', got, 'of', len(PRE_VIA))
            done = 0
            for net in ('GND', '+3V3'):
                for p in r.pads.get(net, []):
                    if p['hole'] or p['ref'] == 'U1': continue
                    done += r.fanout(net, p)
            print('plane vias placed before routing:', done)
            r.lock = False
        if stage == 'planes':
            r.plane_join('+3V3'); r.plane_join('GND')
        if stage == 'pour':
            r.pour_links()
        if stage == 'stitch':
            print('GND stitching vias:', r.stitch())
        if stage in ('all', 'signals'):
            if stage == 'signals': r.escapes({'U1', 'U2', 'U3', 'U4', 'U5', 'U6', 'U8', 'U9', 'Q1', 'J1'}, only=set(rest))
            for n in rest: r.route_net(n)
    pcbnew.SaveBoard(BOARD_PATH, board)
    s = r.stats
    print(f"routed {s['routed']} connections, {s['vias']} vias, {s['length']:.0f} mm of track, {len(s['failed'])} failed, in {time.time() - t0:.0f} s")
    if s['necked']:
        worst = {}
        for net, ref, w in s['necked']: worst[net] = min(w, worst.get(net, 9))
        print('power nets narrower than 0.5 mm somewhere:', ', '.join(f'{n} {w}' for n, w in sorted(worst.items())))
    for f in s['failed']: print('  not routed:', f)

if __name__ == '__main__':
    main()
