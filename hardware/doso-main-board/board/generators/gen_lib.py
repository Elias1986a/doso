#!/usr/bin/env python3
"""Write the project-local KiCad library for the Doso main board from design.py.

  ../doso.kicad_sym                                  symbols KiCad 9 does not ship
  ../doso.pretty/TI_DLA0010A_VSON-HR-10_3x2mm.kicad_mod   TPS63802 land pattern
  ../doso.pretty/L_Bourns_*.kicad_mod                     the two inductors (design.FOOTPRINT_2PAD)

Pin numbers come from design.PINS (TPS55340, TPS63802) and from the FS8205A datasheet rev 1.2 p. 3.
The footprint comes from design.FOOTPRINT_DLA0010A (TI drawing 4223750/D).
"""
import os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D

BOARD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
NS = uuid.UUID(D.ROOT_UUID)
FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) (hide yes))'
STEP = 2.54

# name: (reference prefix, description, datasheet, footprint, left pins, right pins); pin = (number, name, type)
def _nums(ref, name):
    n = D.PINS[ref][name]
    return n if isinstance(n, list) else [n]

def tps55340():
    def p(name, typ): return [(str(n), name, typ) for n in _nums('U5', name)]
    left = p('VIN', 'power_in') + p('EN', 'input') + p('SYNC', 'input') + p('FREQ', 'passive') + \
           p('SS', 'passive') + p('COMP', 'passive') + p('FB', 'input')
    right = p('SW', 'passive') + p('NC', 'passive') + p('PGND', 'power_in') + p('AGND', 'power_in') + \
            [(D.EP_PIN['U5'], 'EP', 'passive')]
    return ('U', '5 A switch boost, SEPIC or flyback regulator, WQFN-16 (RTE)',
            'https://www.ti.com/lit/ds/symlink/tps55340.pdf', D.KICAD['U5']['footprint'], left, right)

def tps63802():
    def p(name, typ): return [(str(n), name, typ) for n in _nums('U6', name)]
    left = p('VIN', 'power_in') + p('EN', 'input') + p('MODE', 'input') + p('L1', 'passive') + p('L2', 'passive')
    right = p('VOUT', 'power_out') + p('FB', 'input') + p('PG', 'open_collector') + p('AGND', 'power_in') + \
            p('GND', 'power_in')
    return ('U', '2 A buck-boost converter, VSON-HR-10 (DLA)',
            'https://www.ti.com/lit/ds/symlink/tps63802.pdf', D.KICAD['U6']['footprint'], left, right)

def fs8205a():
    left = [('2', 'S1', 'passive'), ('3', 'S1', 'passive'), ('4', 'G1', 'input'), ('5', 'G2', 'input')]
    right = [('1', 'D12', 'passive'), ('8', 'D12', 'passive'), ('6', 'S2', 'passive'), ('7', 'S2', 'passive')]
    return ('Q', 'Dual N-channel MOSFET, common drain, 20 V, TSSOP-8',
            'https://www.ic-fortune.com/upload/Download/FS8205A-DS-12_EN.pdf', D.KICAD['Q1']['footprint'], left, right)

def dmp2021ufdf():
    # Diodes DS37195 rev 4-2 p. 1 (bottom view): 1, 2, 5, 6 and the large pad = D, 3 = G, 4 and the small pad = S.
    # Pads 7 (large, drain) and 8 (small, source) are the numbers KiCad's Diodes_UDFN2020-6_Type-F footprint uses.
    left = [('3', 'G', 'input'), ('4', 'S', 'passive'), ('8', 'S', 'passive')]
    right = [(n, 'D', 'passive') for n in ('1', '2', '5', '6', '7')]
    return ('Q', 'P-channel MOSFET -20 V, 22 mOhm max at VGS -2.5 V, U-DFN2020-6',
            'https://www.diodes.com/assets/Datasheets/DMP2021UFDF.pdf', D.KICAD['PFET']['footprint'], left, right)

SYMBOLS = {'TPS55340RTE': tps55340, 'TPS63802DLA': tps63802, 'FS8205A': fs8205a, 'DMP2021UFDF': dmp2021ufdf}

def symbol(name, spec):
    prefix, desc, sheet, fp, left, right = spec
    rows = max(len(left), len(right))
    half_h = (rows + 1) * STEP / 2
    half_w = 10.16
    top = (rows - 1) * STEP / 2
    out = [f'\t(symbol "{name}"', '\t\t(exclude_from_sim no)', '\t\t(in_bom yes)', '\t\t(on_board yes)',
           f'\t\t(property "Reference" "{prefix}" (at {-half_w} {half_h + 3.81} 0) (effects (font (size 1.27 1.27)) (justify left)))',
           f'\t\t(property "Value" "{name}" (at {-half_w} {half_h + 1.27} 0) (effects (font (size 1.27 1.27)) (justify left)))',
           f'\t\t(property "Footprint" "{fp}" (at 0 0 0) {HIDE})',
           f'\t\t(property "Datasheet" "{sheet}" (at 0 0 0) {HIDE})',
           f'\t\t(property "Description" "{desc}" (at 0 0 0) {HIDE})',
           f'\t\t(symbol "{name}_0_1"',
           f'\t\t\t(rectangle (start {-half_w} {half_h}) (end {half_w} {-half_h}) (stroke (width 0.254) (type default)) (fill (type background)))',
           '\t\t)', f'\t\t(symbol "{name}_1_1"']
    for side, pins in ((-1, left), (1, right)):
        for i, (num, pname, typ) in enumerate(pins):
            x = side * (half_w + STEP); y = round(top - i * STEP, 2); ang = 0 if side < 0 else 180
            out += [f'\t\t\t(pin {typ} line', f'\t\t\t\t(at {x} {y} {ang})', f'\t\t\t\t(length {STEP})',
                    f'\t\t\t\t(name "{pname}" {FONT})', f'\t\t\t\t(number "{num}" {FONT})', '\t\t\t)']
    out += ['\t\t)', '\t\t(embedded_fonts no)', '\t)']
    return '\n'.join(out)

def write_symbols():
    body = '\n'.join(symbol(n, f()) for n, f in SYMBOLS.items())
    text = ('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "doso_gen_lib")\n\t(generator_version "9.0")\n'
            + body + '\n)\n')
    path = os.path.join(BOARD, 'doso.kicad_sym')
    open(path, 'w').write(text)
    return path

def write_dla0010a():
    name = 'TI_DLA0010A_VSON-HR-10_3x2mm'
    pads = D.FOOTPRINT_DLA0010A
    assert sorted(pads) == list(range(1, 11))
    u = lambda key: str(uuid.uuid5(NS, name + ':' + key))
    bx, by = 1.0, 1.5                                   # body 2.0 x 3.0 nominal (TI drawing, p. 35)
    cx = max(abs(p['x']) + p['w'] / 2 for p in pads.values()) + 0.25
    cy = by + 0.25
    txt = lambda t: f'(effects (font (size {t} {t}) (thickness {round(t * 0.15, 3)})))'
    o = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "doso_gen_lib")', '\t(generator_version "9.0")',
         '\t(layer "F.Cu")',
         '\t(descr "TI DLA0010A VSON-HR, 10 pin, 2 x 3 x 1 mm body, 0.5 mm pitch, land pattern from TI drawing 4223750/D (TPS63802 datasheet SLVSEU9D page 36)")',
         '\t(tags "VSON-HR HotRod DLA TPS63802")',
         f'\t(property "Reference" "REF**" (at 0 {-(cy + 1.0)} 0) (layer "F.SilkS") (uuid "{u("ref")}") {txt(1)})',
         f'\t(property "Value" "{name}" (at 0 {cy + 1.0} 0) (layer "F.Fab") (uuid "{u("val")}") {txt(1)})',
         '\t(attr smd)']
    def line(layer, x1, y1, x2, y2, w, key):
        o.append(f'\t(fp_line (start {x1} {y1}) (end {x2} {y2}) (stroke (width {w}) (type solid)) (layer "{layer}") (uuid "{u(key)}"))')
    sy = by + 0.11
    line('F.SilkS', -bx, -sy, bx, -sy, 0.12, 's1'); line('F.SilkS', -bx, sy, bx, sy, 0.12, 's2')
    # pin 1 marker: short bar left of pad 1
    p1 = pads[1]; mx = round(p1['x'] - p1['w'] / 2 - 0.3, 3)
    line('F.SilkS', mx, round(-p1['y'] - 0.2, 3), mx, round(-p1['y'] + 0.2, 3), 0.12, 's3')
    o.append(f'\t(fp_rect (start {-cx} {-cy}) (end {cx} {cy}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd") (uuid "{u("crt")}"))')
    ch = 0.5
    pts = [(-bx + ch, -by), (bx, -by), (bx, by), (-bx, by), (-bx, -by + ch), (-bx + ch, -by)]
    for i in range(len(pts) - 1):
        line('F.Fab', *pts[i], *pts[i + 1], 0.1, f'f{i}')
    o.append(f'\t(fp_text user "${{REFERENCE}}" (at 0 0 90) (layer "F.Fab") (uuid "{u("fabref")}") {txt(0.5)})')
    for n in sorted(pads):
        p = pads[n]
        rr = round(0.05 / min(p['w'], p['h']), 3)       # corners R0.05
        # design.py is y-up (drawing); KiCad is y-down
        o.append(f'\t(pad "{n}" smd roundrect (at {p["x"]} {-p["y"] + 0.0}) (size {p["w"]} {p["h"]}) '
                 f'(layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio {rr}) (uuid "{u("pad%d" % n)}"))')
    o += ['\t(embedded_fonts no)', ')']
    d = os.path.join(BOARD, 'doso.pretty'); os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + '.kicad_mod')
    open(path, 'w').write('\n'.join(o) + '\n')
    return path

def write_two_pad(name, spec):
    """Two-pad inductor footprint from design.FOOTPRINT_2PAD (pads left and right of the centre)."""
    u = lambda key: str(uuid.uuid5(NS, name + ':' + key))
    pad_w = round((spec['span'] - spec['gap']) / 2, 3)
    cx = round(spec['gap'] / 2 + pad_w / 2, 3)
    bx, by = spec['body'][0] / 2, spec['body'][1] / 2
    ex = max(bx, spec['span'] / 2) + 0.25
    ey = max(by, spec['pad_h'] / 2) + 0.25
    txt = lambda t: f'(effects (font (size {t} {t}) (thickness {round(t * 0.15, 3)})))'
    o = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "doso_gen_lib")', '\t(generator_version "9.0")',
         '\t(layer "F.Cu")',
         f'\t(descr "Inductor, {spec["body"][0]} x {spec["body"][1]} x {spec["height"]} mm, land pattern from {spec["src"]}")',
         '\t(tags "inductor power shielded")',
         f'\t(property "Reference" "REF**" (at 0 {-(ey + 1.0)} 0) (layer "F.SilkS") (uuid "{u("ref")}") {txt(1)})',
         f'\t(property "Value" "{name}" (at 0 {ey + 1.0} 0) (layer "F.Fab") (uuid "{u("val")}") {txt(1)})',
         '\t(attr smd)']
    sy = round(max(by, spec['pad_h'] / 2) + 0.11, 3)
    sx = round(spec['gap'] / 2 - 0.3, 3)
    for k, y in enumerate((-sy, sy)):               # silk between the pads only
        o.append(f'\t(fp_line (start {-sx} {y}) (end {sx} {y}) (stroke (width 0.12) (type solid)) (layer "F.SilkS") (uuid "{u("s%d" % k)}"))')
    o.append(f'\t(fp_rect (start {-ex} {-ey}) (end {ex} {ey}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd") (uuid "{u("crt")}"))')
    o.append(f'\t(fp_rect (start {-bx} {-by}) (end {bx} {by}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab") (uuid "{u("fab")}"))')
    o.append(f'\t(fp_text user "${{REFERENCE}}" (at 0 0 0) (layer "F.Fab") (uuid "{u("fabref")}") {txt(1)})')
    for n, x in (('1', -cx), ('2', cx)):
        o.append(f'\t(pad "{n}" smd roundrect (at {x} 0) (size {pad_w} {spec["pad_h"]}) (layers "F.Cu" "F.Mask" "F.Paste") '
                 f'(roundrect_rratio 0.05) (uuid "{u("pad" + n)}"))')
    o += ['\t(embedded_fonts no)', ')']
    d = os.path.join(BOARD, 'doso.pretty'); os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + '.kicad_mod')
    open(path, 'w').write('\n'.join(o) + '\n')
    return path

def write_keystone_1043():
    name = 'BatteryHolder_Keystone_1043_1x18650'
    k = D.FOOTPRINT_KEYSTONE_1043
    u = lambda key: str(uuid.uuid5(NS, name + ':' + key))
    bx, by = k['body'][0] / 2, k['body'][1] / 2
    txt = lambda t: f'(effects (font (size {t} {t}) (thickness {round(t * 0.15, 3)})))'
    o = [f'(footprint "{name}"', '\t(version 20241229)', '\t(generator "doso_gen_lib")', '\t(generator_version "9.0")',
         '\t(layer "F.Cu")',
         '\t(descr "Keystone 1043 through-hole holder for one 18650 cell, 77.1 x 20.7 x 18 mm, from Keystone catalogue M65 page 27; pin 1 = plus by board choice")',
         '\t(tags "battery holder 18650 Keystone 1043")',
         f'\t(property "Reference" "REF**" (at 0 {-(by + 1.3)} 0) (layer "F.SilkS") (uuid "{u("ref")}") {txt(1)})',
         f'\t(property "Value" "{name}" (at 0 {by + 1.3} 0) (layer "F.Fab") (uuid "{u("val")}") {txt(1)})',
         '\t(attr through_hole)']
    for layer, grow, w, key in (('F.Fab', 0, 0.1, 'fab'), ('F.SilkS', 0.12, 0.12, 'silk'), ('F.CrtYd', 0.5, 0.05, 'crt')):
        o.append(f'\t(fp_rect (start {round(-bx - grow, 3)} {round(-by - grow, 3)}) (end {round(bx + grow, 3)} {round(by + grow, 3)}) '
                 f'(stroke (width {w}) (type solid)) (fill no) (layer "{layer}") (uuid "{u(key)}"))')
    # polarity: big plus and minus inside the outline, next to the contacts
    (x1, y1), (x2, y2) = k['pins'][1], k['pins'][2]
    for label, x, key in (('+', x1 + 6, 'plus'), ('-', x2 - 6, 'minus')):
        o.append(f'\t(fp_text user "{label}" (at {x} 0 0) (layer "F.SilkS") (uuid "{u(key)}") (effects (font (size 4 4) (thickness 0.6))))')
    o.append(f'\t(fp_text user "${{REFERENCE}}" (at 0 0 0) (layer "F.Fab") (uuid "{u("fabref")}") {txt(1.5)})')
    for n, (x, y) in k['pins'].items():
        shape = 'rect' if n == 1 else 'circle'
        o.append(f'\t(pad "{n}" thru_hole {shape} (at {x} {-y + 0.0}) (size {k["pin_pad"]} {k["pin_pad"]}) (drill {k["pin_drill"]}) '
                 f'(layers "*.Cu" "*.Mask") (uuid "{u("pad%d" % n)}"))')
    for i, (x, y, d) in enumerate(k['posts']):
        o.append(f'\t(pad "" np_thru_hole circle (at {x} {-y + 0.0}) (size {d} {d}) (drill {d}) (layers "*.Cu" "*.Mask") (uuid "{u("post%d" % i)}"))')
    o += ['\t(embedded_fonts no)', ')']
    d = os.path.join(BOARD, 'doso.pretty'); os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + '.kicad_mod')
    open(path, 'w').write('\n'.join(o) + '\n')
    return path

if __name__ == '__main__':
    print('symbols:  ', write_symbols(), '(%d)' % len(SYMBOLS))
    print('footprint:', write_dla0010a())
    for name, spec in D.FOOTPRINT_2PAD.items(): print('footprint:', write_two_pad(name, spec))
    print('footprint:', write_keystone_1043())
