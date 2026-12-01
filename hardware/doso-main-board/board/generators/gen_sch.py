#!/usr/bin/env python3
"""Generate the KiCad 9 schematic of the Doso main board from design.py (one sheet, label-connected).

Every pin of every part gets a short wire stub and a global label carrying its net name, or a
no-connect flag. Nothing is wired by hand, so the schematic can never drift from design.COMPONENTS.
The script stops if a symbol pin is neither on a net nor listed as no-connect.

Writes ../doso-main-board.kicad_sch, ../doso-main-board.kicad_pro, ../sym-lib-table, ../fp-lib-table.
"""
import json, os, re, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.normpath(os.path.join(HERE, '..'))
SHARE = next((p for p in (os.environ.get('KICAD_SHARE', ''),
                          '/Applications/KiCad/KiCad.app/Contents/SharedSupport', '/usr/share/kicad')
              if p and os.path.isdir(p)), None)
assert SHARE, 'KiCad library folder not found; set KICAD_SHARE'
PROJECT_LIB = 'doso'
GRID = 1.27
STUB = 2.54
CHAR = 1.1            # rough width of one label character at 1.27 mm text
PAPER = {'A2': (594, 420), 'A1': (841, 594), 'A0': (1189, 841)}
MARGIN = 20
GROUP_W = 380         # groups are packed in two columns of this width

_libs = {}
def lib_text(lib):
    if lib not in _libs:
        path = os.path.join(BOARD, 'doso.kicad_sym') if lib == PROJECT_LIB else os.path.join(SHARE, 'symbols', lib + '.kicad_sym')
        _libs[lib] = open(path).read()
    return _libs[lib]

def block(text, name):
    """The balanced s-expression of the top-level symbol called name."""
    start = text.index(f'\n\t(symbol "{name}"') + 2
    depth, j = 0, start
    while True:
        c = text[j]
        if c == '"':
            j += 1
            while text[j] != '"':
                j += 2 if text[j] == '\\' else 1
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return text[start:j + 1]
        j += 1

def children(body):
    """Top-level child s-expressions of a symbol block, as (start, end) spans."""
    spans, depth, j, start = [], 0, 0, None
    while j < len(body):
        c = body[j]
        if c == '"':
            j += 1
            while body[j] != '"':
                j += 2 if body[j] == '\\' else 1
        elif c == '(':
            depth += 1
            if depth == 2: start = j
        elif c == ')':
            if depth == 2: spans.append((start, j + 1))
            depth -= 1
        j += 1
    return spans

PIN = re.compile(r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*\(length ([\d.]+)\)(\s*\(hide yes\))?\s*'
                 r'\(name "([^"]*)".*?\(number "([^"]*)"', re.S)

def load_symbol(spec):
    """Library symbol flattened for embedding (parents merged in), plus its pins."""
    lib, name = spec.split(':')
    text = lib_text(lib)
    body = block(text, name)
    parent = re.search(r'\(extends "([^"]+)"\)', body)
    if parent:
        parent = parent.group(1)
        base = block(text, parent)
        assert '(extends' not in base, 'two-level inheritance is not handled: ' + spec
        # the child's own properties replace the parent's, whole blocks (position and style included)
        mine = [body[i:j] for i, j in children(body) if body[i:j].startswith('(property ')]
        spans = children(base)
        first = next(i for i, j in spans if base[i:j].startswith('(property '))
        after = [base[i:j].replace(f'(symbol "{parent}_', f'(symbol "{name}_') for i, j in spans
                 if i > first and not base[i:j].startswith('(property ')]
        head = base[:first].replace(f'(symbol "{parent}"', f'(symbol "{name}"', 1)
        base = head + '\n\t\t'.join(mine + after) + '\n\t)'
        body = base
    body = body.replace(f'(symbol "{name}"', f'(symbol "{spec}"', 1)
    units = set(re.findall(r'\(symbol "%s_(\d+)_\d+"' % re.escape(name), body))
    assert units <= {'0', '1'}, 'multi-unit symbols are not handled: ' + spec
    pins = [dict(type=m.group(1), x=float(m.group(2)), y=float(m.group(3)), ang=int(m.group(4)), name=m.group(7), num=m.group(8))
            for m in PIN.finditer(body)]
    assert pins, spec
    return body, pins

def footprint_exists(fp):
    lib, name = fp.split(':')
    root = os.path.join(BOARD, 'doso.pretty') if lib == PROJECT_LIB else os.path.join(SHARE, 'footprints', lib + '.pretty')
    return os.path.isfile(os.path.join(root, name + '.kicad_mod'))

def snap(v): return round(round(v / GRID) * GRID, 2)
def esc(s): return str(s).replace('\\', '\\\\').replace('"', '\\"')
def uid(key): return str(uuid.uuid5(uuid.UUID(D.ROOT_UUID), key))
OUT = {0: (1, 0), 180: (-1, 0), 90: (0, -1), 270: (0, 1)}     # label direction on the sheet (y grows down)
def label_len(net): return len(net) * CHAR + 3.5

class Part:
    """One placed symbol: pins grouped by position, and the box it needs around its origin."""
    def __init__(self, comp, pins):
        self.c, self.stubs = comp, []
        nets, nc = comp['nets'], set(comp['nc'])
        nums = {p['num'] for p in pins}
        unknown = (set(nets) | nc) - nums
        assert not unknown, f"{comp['ref']}: design.py names pins the symbol {comp['sym']} does not have: {sorted(unknown)}"
        loose = sorted(p['num'] for p in pins if p['num'] not in nets and p['num'] not in nc and p['type'] != 'no_connect')
        assert not loose, f"{comp['ref']}: pins with neither a net nor a no-connect: {loose}"
        assert not (set(nets) & nc), comp['ref']
        seen = {}
        for p in pins:
            key = (p['x'], p['y'])
            seen.setdefault(key, []).append(p)
        for (x, y), group in seen.items():
            found = {nets[p['num']] for p in group if p['num'] in nets}
            assert len(found) <= 1, f"{comp['ref']}: stacked pins {[p['num'] for p in group]} on different nets {found}"
            self.stubs.append(dict(x=x, y=-y, out=(group[0]['ang'] + 180) % 360, net=found.pop() if found else None,
                                   flag=group[0]['type'] != 'no_connect'))
        xs = [s['x'] for s in self.stubs]; ys = [s['y'] for s in self.stubs]
        self.big = len(self.stubs) > 6
        # reference and value text, relative to the origin: (x, y, justify)
        tops = [s['x'] for s in self.stubs if s['out'] == 90]
        if tops:                      # pins on the top edge: text goes up and to the left of their labels
            self.text = [(min(tops) - 2.5, min(ys) - 5.6, 'right'), (min(tops) - 2.5, min(ys) - 3.2, 'right')]
            if not self.big and not any(s['out'] in (0, 180) for s in self.stubs):     # plain vertical two-pin part
                self.text = [(max(xs) + 3.2, -1.3, 'left'), (max(xs) + 3.2, 1.3, 'left')]
        elif self.big:
            self.text = [(min(xs) + STUB, min(ys) - 9.5, 'left'), (min(xs) + STUB, min(ys) - 7.0, 'left')]
        else:
            self.text = [(0, min(ys) - 6.6, None), (0, min(ys) - 4.3, None)]
        boxes = [(min(xs) - 1.5, min(ys) - 1.5, max(xs) + 1.5, max(ys) + 1.5)]
        for s in self.stubs:
            if s['net'] is None: continue
            dx, dy = OUT[s['out']]
            reach = STUB + label_len(s['net'])
            boxes.append((min(s['x'], s['x'] + dx * reach) - 1.4, min(s['y'], s['y'] + dy * reach) - 1.4,
                          max(s['x'], s['x'] + dx * reach) + 1.4, max(s['y'], s['y'] + dy * reach) + 1.4))
        for (tx, ty, just), string in zip(self.text, (comp['ref'], comp['value'])):
            w = len(string) * CHAR + 1
            left = tx if just == 'left' else tx - w if just == 'right' else tx - w / 2
            boxes.append((left, ty - 1.2, left + w, ty + 1.2))
        self.x0 = min(b[0] for b in boxes); self.y0 = min(b[1] for b in boxes)
        self.x1 = max(b[2] for b in boxes); self.y1 = max(b[3] for b in boxes)
        self.w, self.h = self.x1 - self.x0, self.y1 - self.y0

def pack(parts, width, gap=4.0):
    """Shelf-pack parts left to right; returns their origins and the size used."""
    pos, x, y, row_h, used_w = {}, 0.0, 0.0, 0.0, 0.0
    for p in parts:
        if x > 0 and x + p.w > width:
            x, y, row_h = 0.0, y + row_h + gap, 0.0
        pos[p.c['ref']] = (x - p.x0, y - p.y0)
        x += p.w + gap; row_h = max(row_h, p.h); used_w = max(used_w, x - gap)
    return pos, used_w, y + row_h

def build():
    libsyms, parts, out, warnings = {}, [], [], []
    def use(spec):
        if spec not in libsyms: libsyms[spec] = load_symbol(spec)
        return libsyms[spec]
    for comp in D.COMPONENTS:
        parts.append(Part(comp, use(comp['sym'])[1]))
        if not comp['fp']: warnings.append(f"{comp['ref']}: no footprint yet ({comp['note']})")
        elif not footprint_exists(comp['fp']): warnings.append(f"{comp['ref']}: footprint {comp['fp']} not found")
    groups = []
    for p in parts:
        if p.c['group'] not in groups: groups.append(p.c['group'])
    # lay each group out, then the groups in two columns
    laid = []
    for g in groups:
        members = [p for p in parts if p.c['group'] == g]
        members.sort(key=lambda p: (not p.big,))          # big parts first, otherwise design.py order
        pos, w, h = pack(members, GROUP_W)
        laid.append((g, members, pos, w, h))
    col_y = [MARGIN + 12.0, MARGIN + 12.0]
    origin = {}
    for g, members, pos, w, h in laid:
        col = 0 if col_y[0] <= col_y[1] else 1
        gx, gy = MARGIN + col * (GROUP_W + 25), col_y[col]
        out.append(f'(text "{esc(g)}" (exclude_from_sim no) (at {snap(gx)} {snap(gy)} 0) (effects (font (size 2.5 2.5) (bold yes)) (justify left)) (uuid "{uid("title:" + g)}"))')
        for p in members:
            ox, oy = pos[p.c['ref']]
            origin[p.c['ref']] = (snap(gx + ox + GRID / 2), snap(gy + 7 + oy + GRID / 2))
        col_y[col] = gy + 7 + h + 16
    # power flags and the notes block sit under the shorter column
    def wire(x1, y1, x2, y2, key):
        out.append(f'(wire (pts (xy {x1} {y1}) (xy {x2} {y2})) (stroke (width 0) (type default)) (uuid "{uid(key)}"))')
    def label(net, x, y, direction, key):
        just = 'right' if direction in (180, 270) else 'left'
        out.append(f'(global_label "{esc(net)}" (shape passive) (at {x} {y} {direction}) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid(key)}") '
                   f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes))))')
    hidden = '(effects (font (size 1.27 1.27)) (hide yes))'
    for p in parts:
        c = p.c; sx, sy = origin[c['ref']]
        props = []
        for (tx, ty, just), key, val in zip(p.text, ('Reference', 'Value'), (c['ref'], c['value'])):
            j = f' (justify {just})' if just else ''
            props.append(f'(property "{key}" "{esc(val)}" (at {round(sx + tx, 2)} {round(sy + ty, 2)} 0) (effects (font (size 1.27 1.27)){j}))')
        for key, val in (('Footprint', c['fp']), ('Datasheet', '~'), ('Description', c['desc']), ('MPN', c['mpn']),
                         ('Manufacturer', c['mfr']), ('Note', c['note'])):
            props.append(f'(property "{key}" "{esc(val)}" (at {sx} {sy} 0) {hidden})')
        pins = ' '.join(f'(pin "{esc(q["num"])}" (uuid "{uid(c["ref"] + ":pin:" + q["num"] + ":" + str(i))}"))'
                        for i, q in enumerate(use(c['sym'])[1]))
        out.append(f'(symbol (lib_id "{c["sym"]}") (at {sx} {sy} 0) (unit 1) (exclude_from_sim no) (in_bom {"yes" if c["bom"] else "no"}) '
                   f'(on_board yes) (dnp {"yes" if c.get("dnp") else "no"}) (uuid "{D.sym_uuid(c["ref"])}") {" ".join(props)} {pins} '
                   f'(instances (project "{D.NAME}" (path "/{D.ROOT_UUID}" (reference "{c["ref"]}") (unit 1)))))')
        for i, s in enumerate(p.stubs):
            px, py = round(sx + s['x'], 2), round(sy + s['y'], 2)
            if s['net'] is None:
                if s['flag']: out.append(f'(no_connect (at {px} {py}) (uuid "{uid(c["ref"] + ":nc:" + str(i))}"))')
                continue
            dx, dy = OUT[s['out']]
            ex, ey = round(px + dx * STUB, 2), round(py + dy * STUB, 2)
            wire(px, py, ex, ey, f'{c["ref"]}:wire:{i}')
            label(s['net'], ex, ey, s['out'], f'{c["ref"]}:label:{i}')
    fx, fy = MARGIN, max(col_y) + 4
    out.append(f'(text "Power flags" (exclude_from_sim no) (at {snap(fx)} {snap(fy)} 0) (effects (font (size 2.5 2.5) (bold yes)) (justify left)) (uuid "{uid("title:flags")}"))')
    use('power:PWR_FLAG')
    for i, net in enumerate(D.POWER_FLAGS):
        assert net in D.all_nets(), net
        x, y = snap(fx + 8 + i * 22), snap(fy + 14)
        ref = f'#FLG{i + 1:02d}'
        out.append(f'(symbol (lib_id "power:PWR_FLAG") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid("flag:" + net)}") '
                   f'(property "Reference" "{ref}" (at {x} {round(y - 1.9, 2)} 0) {hidden}) '
                   f'(property "Value" "PWR_FLAG" (at {x} {round(y - 5.08, 2)} 0) (effects (font (size 1.27 1.27)))) '
                   f'(property "Footprint" "" (at {x} {y} 0) {hidden}) (property "Datasheet" "~" (at {x} {y} 0) {hidden}) '
                   f'(pin "1" (uuid "{uid("flagpin:" + net)}")) '
                   f'(instances (project "{D.NAME}" (path "/{D.ROOT_UUID}" (reference "{ref}") (unit 1)))))')
        wire(x, y, x, round(y + STUB, 2), 'flagwire:' + net)
        label(net, x, round(y + STUB, 2), 270, 'flaglabel:' + net)
    ny = fy + 14 + STUB + max(label_len(n) for n in D.POWER_FLAGS) + 10
    lines = ['Risks and open points (full list in design.py: RISKS, OPEN, and the note on each part):'] + ['- ' + r for r in D.RISKS]
    for k, line in enumerate(lines):
        out.append(f'(text "{esc(line)}" (exclude_from_sim no) (at {snap(fx)} {snap(ny + 5 * k)} 0) (effects (font (size 1.8 1.8)) (justify left)) (uuid "{uid("note:%d" % k)}"))')
    need_w = MARGIN * 2 + GROUP_W * 2 + 25
    need_h = ny + 5 * len(lines) + MARGIN
    paper = next((name for name, (w, h) in PAPER.items() if w >= need_w and h >= need_h), None)
    assert paper, f'sheet too small: needs {need_w:.0f} x {need_h:.0f} mm'
    t = D.TITLE
    libtxt = '\n'.join('\t\t' + body for body, _ in libsyms.values())
    sch = (f'(kicad_sch (version 20250114) (generator "eeschema") (generator_version "9.0") (uuid "{D.ROOT_UUID}") (paper "{paper}")\n'
           f'\t(title_block (title "{esc(t["title"])}") (rev "{esc(t["rev"])}") (company "{esc(t["company"])}") (comment 1 "{esc(t["comment"])}"))\n'
           f'\t(lib_symbols\n{libtxt}\n\t)\n' + '\n'.join('\t' + o for o in out) +
           '\n\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n)\n')
    return sch, paper, len(libsyms), warnings

def write_project():
    pro = os.path.join(BOARD, D.NAME + '.kicad_pro')
    if not os.path.exists(pro):       # KiCad rewrites this file with its own settings; never clobber it
        json.dump({'meta': {'filename': D.NAME + '.kicad_pro', 'version': 3}, 'schematic': {'legacy_lib_dir': '', 'legacy_lib_list': []},
                   'sheets': [[D.ROOT_UUID, 'Root']], 'libraries': {'pinned_footprint_libs': [], 'pinned_symbol_libs': []},
                   'text_variables': {}}, open(pro, 'w'), indent=2)
        open(pro, 'a').write('\n')
    # Project tables: the two project libraries plus every stock library the design uses, so that ERC and
    # DRC resolve them on a machine whose global KiCad tables were never set up (kicad-cli, CI).
    syms = sorted({c['sym'].split(':')[0] for c in D.COMPONENTS} | {'power'})
    fps = sorted({c['fp'].split(':')[0] for c in D.COMPONENTS if c['fp']})
    row = '  (lib (name "%s")(type "KiCad")(uri "%s")(options "")(descr "%s"))\n'
    def table(kind, libs, own, var, ext):
        return ('(%s\n  (version 7)\n' % kind + ''.join(
            row % ((l, '${KIPRJMOD}/' + own, 'Doso main board project library') if l == PROJECT_LIB
                   else (l, '${%s}/%s%s' % (var, l, ext), 'KiCad stock library')) for l in libs) + ')\n')
    open(os.path.join(BOARD, 'sym-lib-table'), 'w').write(table('sym_lib_table', syms, 'doso.kicad_sym', 'KICAD9_SYMBOL_DIR', '.kicad_sym'))
    open(os.path.join(BOARD, 'fp-lib-table'), 'w').write(table('fp_lib_table', fps, 'doso.pretty', 'KICAD9_FOOTPRINT_DIR', '.pretty'))

if __name__ == '__main__':
    sch, paper, nsym, warnings = build()
    open(os.path.join(BOARD, D.NAME + '.kicad_sch'), 'w').write(sch)
    write_project()
    print(f'schematic written: {len(D.COMPONENTS)} parts, {len(D.all_nets())} nets, {nsym} library symbols, paper {paper}')
    for w in warnings: print('  note:', w)
