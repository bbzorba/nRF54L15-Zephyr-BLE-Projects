#!/usr/bin/env python3
"""Independent review check of nRF54L15_DK_sensor_shield.fzz (2026-12-20 review).

Written separately from gen_fritzing.py / check_fritzing.py and imports neither: it trusts only the
.fzz (the .fz sketch, the embedded .fzp/.svg parts) and the Fritzing core breadboard files.
Connectivity is rebuilt purely from geometry (the <connects> records in the .fz are ignored):

* PCB: pad centres/radii from the part SVGs (+ ancestor transforms) at the instance positions,
  traces from the wire geometry; a trace joins every pad and every same-layer trace it overlaps
  (anywhere, not only at its ends), THT pads join both layers. The resulting copper islands are
  compared with the expected netlist below (written from the firmware pin map, not from the
  generator). Also: min copper clearance between islands, dangling trace ends, copper inside the
  board, copper vs. mounting holes, P1 pad positions vs. the DK pin map, vias.
* Breadboard: part pins / wire ends on breadboard holes (strips and rails from the core fzp buses),
  wire-to-pin and wire-to-wire ends by coincidence.
* Schematic: wire ends on connector terminal points, wire-to-wire ends by coincidence.

Exit code 1 on any error.
"""
import math
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
FZZ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'nRF54L15_DK_sensor_shield.fzz')
CORE = '/mnt/d/Softwares/fritzing.0.9.3b.64.pc/fritzing-parts'
PX = 90.0                 # Fritzing scene px per inch
MM = PX / 25.4
CLEAR_MIN = 0.3           # mm, required copper clearance (task: >= 0.3 mm)
EDGE_MIN = 0.5            # mm, copper to board edge
HOLE_KEEP = 3.3           # mm, copper to mounting-hole centre
errors, info = [], []

# --------------------------------------------------------------------------------------------
# Expected netlist (instance title, connector name). DK header pins by Nordic header/pin:
# P1 pin n = P1.(n-3), pins 1/20 VDD:IO, 2/19 GND (Nordic nRF54L15 DK UG, connector interface).
# --------------------------------------------------------------------------------------------
DKP1 = lambda port: ('DK1', 'P1.%02d' % port)
EXPECT = {
    'SCL': [DKP1(11), ('TSL2591', 'SCL'), ('ADS1115', 'SCL')],
    'SDA': [DKP1(12), ('TSL2591', 'SDA'), ('ADS1115', 'SDA')],
    'S1/P1.13': [DKP1(13), ('S1', 'AOUT'), ('R1', 'AOUT')],
    'A0/S2': [('ADS1115', 'AIN0'), ('S2', 'AOUT'), ('R2', 'AOUT')],
    'A1/S3': [('ADS1115', 'AIN1'), ('S3', 'AOUT'), ('R3', 'AOUT')],
    'A2/S4': [('ADS1115', 'AIN2'), ('S4', 'AOUT'), ('R4', 'AOUT')],
    'A3/S5': [('ADS1115', 'AIN3'), ('S5', 'AOUT'), ('R5', 'AOUT')],
    'MQ_AO': [('MQ2', 'AO'), ('R7', 'AO')],
    'P1.06 node': [DKP1(6), ('R7', 'P1.06'), ('R8', 'P1.06'), ('R6', 'AOUT'), ('C1', 'P1.06')],
    'VDD 3V3': [('J7', 'VDD'), ('TSL2591', 'VIN'), ('ADS1115', 'VDD')] + [('S%d' % k, 'VCC') for k in range(1, 6)],
    '5V': [('J8', '5V'), ('MQ2', 'VCC5')],
    'GND': [('J7', 'GND'), ('TSL2591', 'GND'), ('ADS1115', 'GND'), ('ADS1115', 'ADDR'), ('J8', 'GND'), ('MQ2', 'GND'),
            ('R8', 'GND'), ('C1', 'GND')] + [('S%d' % k, 'GND') for k in range(1, 6)] + [('R%d' % k, 'GND') for k in range(1, 7)],
}
# off-board ends (flying leads / DK pins that may be hybrid in PCB view)
# DK P6 (Nordic nRF54L15 DK HW UG fig. "External VDDM supply" + nPM1304 EK UG): pin 1 GND (right), pin 2 VDD (middle,
# VDD_nRF), pin 3 PMIC buck output (left, normally jumpered to pin 2). The shield socket bridges pin 3 to pin 2.
EXPECT_OFFBOARD = {'VDD 3V3': [('DK1', 'VDD'), ('DK1', 'P6 pin 3')], '5V': [('DK1', 'P5V0')]}
NO_CONNECT = [('TSL2591', '3.3V'), ('TSL2591', 'INT'), ('ADS1115', 'ALERT'), ('MQ2', 'DO'),
              ('DK1', 'P31 pin 2'), ('DK1', 'P31 pin 3'), ('DK1', 'P31 pin 4'), ('DK1', 'P6 pin 1')]
# nets that must never be joined (5 V must not reach any nRF pin or 3.3 V part)
FORBIDDEN_PAIRS = [('5V', n) for n in EXPECT if n not in ('5V',)] + [('MQ_AO', n) for n in EXPECT if n not in ('MQ_AO',)]


# --------------------------------------------------------------------------------------------
# SVG helpers
# --------------------------------------------------------------------------------------------
def tf_parse(s):
    m = [1, 0, 0, 1, 0, 0]
    for name, args in re.findall(r'(\w+)\s*\(([^)]*)\)', s or ''):
        a = [float(v) for v in re.split(r'[\s,]+', args.strip()) if v]
        if name == 'matrix':
            t = a
        elif name == 'translate':
            t = [1, 0, 0, 1, a[0], a[1] if len(a) > 1 else 0]
        elif name == 'scale':
            t = [a[0], 0, 0, a[1] if len(a) > 1 else a[0], 0, 0]
        elif name == 'rotate':
            r = math.radians(a[0])
            c, s_ = math.cos(r), math.sin(r)
            t = [c, s_, -s_, c, 0, 0]
            if len(a) == 3:
                t = mul(mul([1, 0, 0, 1, a[1], a[2]], t), [1, 0, 0, 1, -a[1], -a[2]])
        else:
            raise ValueError(name)
        m = mul(m, t)
    return m


def mul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def app(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def to_in(v, px_dpi=90.0):
    m = re.match(r'([\d.]+)\s*(in|mm|px|cm)?', v)
    n, u = float(m.group(1)), m.group(2) or 'px'
    return n / {'in': 1, 'mm': 25.4, 'cm': 2.54, 'px': px_dpi}[u]


class SvgDoc:
    def __init__(self, data, px_dpi=90.0):
        self.root = ET.fromstring(data)
        r = self.root
        self.w_in, self.h_in = to_in(r.get('width'), px_dpi), to_in(r.get('height'), px_dpi)
        vb = [float(v) for v in re.split(r'[\s,]+', r.get('viewBox').strip())] if r.get('viewBox') else \
            [0, 0, float(re.match(r'[\d.]+', r.get('width')).group(0)), float(re.match(r'[\d.]+', r.get('height')).group(0))]
        self.sx, self.sy = self.w_in / vb[2], self.h_in / vb[3]     # inch per svg unit
        self.vb = vb
        self.el = {}
        self._walk(r, [1, 0, 0, 1, 0, 0], [])

    def _walk(self, e, m, layers):
        m2 = mul(m, tf_parse(e.get('transform'))) if e.get('transform') else m
        lid = e.get('id')
        lay = layers + ([lid] if lid else [])
        if lid:
            self.el.setdefault(lid, []).append((e, m2, lay))
        for c in e:
            self._walk(c, m2, lay)

    def has(self, i):
        return i in self.el

    def geom(self, i, layer=None):
        """(cx_in, cy_in, radius_in) of element id i (first match inside layer if given)."""
        cands = self.el.get(i, [])
        if layer:
            cands = [c for c in cands if layer in c[2]] or cands
        e, m, _ = cands[0]
        tag = e.tag.split('}')[-1]
        if tag == 'g':   # group (e.g. breadboard holes): use its first circle/rect child
            for c in e.iter():
                if c is not e and c.tag.split('}')[-1] in ('circle', 'rect'):
                    m = mul(m, tf_parse(c.get('transform'))) if c.get('transform') else m
                    e, tag = c, c.tag.split('}')[-1]
                    break
        g = lambda a, d=0.0: float(e.get(a, d))
        if tag == 'circle':
            cx, cy = app(m, g('cx'), g('cy'))
            r = g('r') + g('stroke-width') / 2
            rr = r * math.hypot(m[0], m[1])
        elif tag == 'rect':
            x, y, w, h = g('x'), g('y'), g('width'), g('height')
            cx, cy = app(m, x + w / 2, y + h / 2)
            rr = min(w, h) / 2 * math.hypot(m[0], m[1])
        elif tag == 'line':
            x1, y1 = app(m, g('x1'), g('y1'))
            x2, y2 = app(m, g('x2'), g('y2'))
            cx, cy, rr = (x1 + x2) / 2, (y1 + y2) / 2, 0.0
        elif tag == 'ellipse':
            cx, cy = app(m, g('cx'), g('cy'))
            rr = min(g('rx'), g('ry'))
        elif tag in ('polygon', 'polyline') or (tag == 'path' and not re.search(r'[a-zA-Z]', re.sub(r'^[Mm]', '', (e.get('d') or '').strip()).replace('L', '').replace('Z', '').replace('z', ''))):
            nums = [float(v) for v in re.findall(r'-?[\d.]+(?:e-?\d+)?', e.get('points') or e.get('d'))]
            ps = [app(m, nums[k], nums[k + 1]) for k in range(0, len(nums) - 1, 2)]
            xs, ys = [p[0] for p in ps], [p[1] for p in ps]
            cx, cy, rr = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(max(xs) - min(xs), max(ys) - min(ys)) / 2
        else:
            raise ValueError('unsupported element %s for %s' % (tag, i))
        return (cx - self.vb[0]) * self.sx, (cy - self.vb[1]) * self.sy, rr * self.sx

    def end_point(self, i):
        """Schematic pin end: terminal rect/line point (inch)."""
        return self.geom(i)[:2]


# --------------------------------------------------------------------------------------------
z = zipfile.ZipFile(FZZ)
F = {n: z.read(n) for n in z.namelist()}
fz = ET.fromstring(F[[n for n in F if n.endswith('.fz')][0]])


class Inst:
    pass


insts, wires = [], []
for e in fz.iter('instance'):
    mid = e.get('moduleIdRef')
    t = e.find('title').text
    views = {}
    for v in e.find('views'):
        g = v.find('geometry')
        if g is None:
            continue
        views[v.tag] = {'layer': v.get('layer'), 'g': {k: float(val) for k, val in g.attrib.items() if re.match(r'^-?[\d.e-]+$', val)},
                        'extras': v.find('wireExtras'), 'transform': g.find('transform')}
        if views[v.tag]['transform'] is not None:
            errors.append('%s: instance transform present (not handled)' % t)
    o = Inst()
    o.mid, o.title, o.views, o.e = mid, t, views, e
    (wires if mid == 'WireModuleID' else insts).append(o)

parts = {}
for o in insts:
    key = 'part.%s.fzp' % o.mid
    if key not in F:
        continue
    r = ET.fromstring(F[key])
    o.svg = {}
    for v in r.find('views'):
        lay = v.find('layers')
        if lay is None or lay.get('image') is None:
            continue
        d, fn = lay.get('image').split('/', 1)
        o.svg[v.tag] = SvgDoc(F['svg.%s.%s' % (d, fn)])
    o.conn = {}
    for c in r.iter('connector'):
        d = {'name': c.get('name')}
        for v in c.find('views'):
            ps = v.findall('p')
            d[v.tag] = [(p.get('layer'), p.get('svgId'), p.get('terminalId'), p.get('hybrid') == 'yes') for p in ps]
        o.conn[c.get('id')] = d
    o.buses = [[m.get('connectorId') for m in b.iter('nodeMember')] for b in r.iter('bus')]
    parts[o.title] = o

holes = [o for o in insts if o.mid == 'HoleModuleID']
vias = [o for o in insts if o.mid == 'ViaModuleID']


def scene_pt(o, view, cid, terminal=False):
    """scene px of connector centre (or schematic terminal)."""
    lay, sid, tid, hyb = o.conn[cid][view][0]
    s = o.svg[view]
    el = tid if (terminal and tid and s.has(tid)) else sid
    x, y, r = s.geom(el, lay)
    g = o.views[view]['g']
    return g['x'] + x * PX, g['y'] + y * PX, r * PX


class UF:
    def __init__(self):
        self.p = {}

    def f(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def u(self, a, b):
        self.p[self.f(a)] = self.f(b)


def segdist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def seg_seg(a, b, c, d):
    def ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = ccw(c, d, a), ccw(c, d, b), ccw(a, b, c), ccw(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(segdist(a, c, d), segdist(b, c, d), segdist(c, a, b), segdist(d, a, b))


def name_of(key):
    t, cid = key
    return (t, parts[t].conn[cid]['name'])


def compare(view, groups, skip_hybrid_offboard):
    """groups: list of sets of (title, cid). Check against EXPECT."""
    where = {}
    for gi, g in enumerate(groups):
        for k in g:
            where[name_of(k)] = gi
    ok = 0
    for net, members in EXPECT.items():
        mem = list(members)
        for m in EXPECT_OFFBOARD.get(net, []):
            if not skip_hybrid_offboard or m in where:    # PCB: only DK pins that have copper (not hybrid)
                mem.append(m)
        gs = {where.get(m) for m in mem}
        if None in gs:
            errors.append('%s: net %s: not connected: %s' % (view, net, [m for m in mem if where.get(m) is None]))
        elif len(gs) != 1:
            errors.append('%s: net %s split into %d islands' % (view, net, len(gs)))
        else:
            ok += 1
    # shorts: an island holding members of two expected nets
    net_of = {}
    for net, members in EXPECT.items():
        for m in members + EXPECT_OFFBOARD.get(net, []):
            net_of[m] = net
    for g in groups:
        nets = {net_of.get(name_of(k)) for k in g} - {None}
        if len(nets) > 1:
            errors.append('%s: SHORT between %s' % (view, sorted(nets)))
        for k in g:
            nm = name_of(k)
            if nm in NO_CONNECT and len(g) > 1:
                errors.append('%s: %s should be unconnected' % (view, nm))
            if nm[0] == 'DK1' and nm not in net_of and len(g) > 1 and not nm[1] in ('GND', 'VDD:IO'):
                others = [name_of(q) for q in g if q[0] != 'DK1']
                if others:
                    errors.append('%s: DK pin %s unexpectedly connected to %s' % (view, nm[1], others))
    info.append('%s: %d/%d nets complete%s' % (view, ok, len(EXPECT), ' (DK P5V0 on a PCB pad)' if ('DK1', 'P5V0') in where and skip_hybrid_offboard else ''))


# ============================================================================================
# PCB
# ============================================================================================
def pcb():
    pads = []   # (key, x_mm, y_mm, r_mm)
    for o in insts:
        if 'pcbView' not in o.views or not hasattr(o, 'conn'):
            continue
        for cid, d in o.conn.items():
            if 'pcbView' not in d:
                continue
            if all(p[3] for p in d['pcbView']):
                continue   # hybrid: no copper
            x, y, r = scene_pt(o, 'pcbView', cid)
            pads.append(((o.title, cid), x / MM, y / MM, r / MM))
    traces = []
    for w in wires:
        v = w.views.get('pcbView')
        if not v or not v['layer'].endswith('trace'):
            continue
        g = v['g']
        a = ((g['x'] + g['x1']) / MM, (g['y'] + g['y1']) / MM)
        b = ((g['x'] + g['x2']) / MM, (g['y'] + g['y2']) / MM)
        wmm = float(v['extras'].get('mils')) * 0.0254
        traces.append({'a': a, 'b': b, 'w': wmm, 'layer': 'top' if v['layer'] == 'copper1trace' else 'bot', 'title': w.title})
    for vv in vias:
        errors.append('PCB: via present (%s) - check' % vv.title)
    uf = UF()
    items = []    # (id, kind, layerset, geometry)
    for i, (k, x, y, r) in enumerate(pads):
        items.append(('P%d' % i, 'pad', {'top', 'bot'}, (x, y, r), k))
    for i, t in enumerate(traces):
        items.append(('T%d' % i, 'trace', {t['layer']}, t, None))
    # DK buses (GND pins of the headers are joined on the DK)
    dk = parts['DK1']
    for b in dk.buses:
        ids = [it[0] for it in items if it[4] and it[4][0] == 'DK1' and it[4][1] in b]
        for a_, b_ in zip(ids, ids[1:]):
            uf.u(a_, b_)

    def dist(i1, i2):
        g1, g2 = i1[3], i2[3]
        if i1[1] == 'pad' and i2[1] == 'pad':
            return math.hypot(g1[0] - g2[0], g1[1] - g2[1]) - g1[2] - g2[2]
        if i1[1] == 'pad':
            i1, i2 = i2, i1
            g1, g2 = g2, g1
        if i2[1] == 'pad':
            return segdist(g2[:2], g1['a'], g1['b']) - g1['w'] / 2 - g2[2]
        return seg_seg(g1['a'], g1['b'], g2['a'], g2['b']) - g1['w'] / 2 - g2['w'] / 2
    pairs = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a_, b_ = items[i], items[j]
            if not (a_[2] & b_[2]):
                continue
            d = dist(a_, b_)
            pairs.append((d, a_, b_))
            if d <= 1e-6:
                uf.u(a_[0], b_[0])
    # trace ends must land on a pad centre or on another trace (no dangling ends)
    for i, t in enumerate(traces):
        for end in (t['a'], t['b']):
            on = False
            for k, x, y, r in pads:
                if math.hypot(end[0] - x, end[1] - y) <= r:
                    on = True
            for j, t2 in enumerate(traces):
                if j != i and t2['layer'] == t['layer'] and segdist(end, t2['a'], t2['b']) < 0.01:
                    on = True
            if not on:
                errors.append('PCB: dangling trace end %s (%s) at (%.2f, %.2f)' % (t['title'], t['layer'], end[0], end[1]))
    groups = defaultdict(set)
    for it in items:
        if it[1] == 'pad':
            groups[uf.f(it[0])].add(it[4])
    compare('PCB', list(groups.values()), skip_hybrid_offboard=True)
    # clearance between different islands
    mind = (1e9, None, None)
    for d, a_, b_ in pairs:
        if uf.f(a_[0]) != uf.f(b_[0]) and d < mind[0]:
            mind = (d, a_, b_)
    desc = lambda it: ('pad %s.%s' % (it[4][0], parts[it[4][0]].conn[it[4][1]]['name'])) if it[1] == 'pad' else 'trace %s' % it[3]['title']
    info.append('PCB: min clearance between different nets %.3f mm (%s <-> %s)' % (mind[0], desc(mind[1]), desc(mind[2])))
    if mind[0] < CLEAR_MIN:
        errors.append('PCB: clearance %.3f mm < %.2f mm' % (mind[0], CLEAR_MIN))
    # board, holes
    board = [o for o in insts if o.mid.startswith('TwoLayerRectanglePCB')][0]
    bw = float([p.get('value') for p in board.e.iter('property') if p.get('name') == 'width'][0])
    bh = float([p.get('value') for p in board.e.iter('property') if p.get('name') == 'height'][0])
    bx, by = board.views['pcbView']['g']['x'] / MM, board.views['pcbView']['g']['y'] / MM
    info.append('PCB: board %.1f x %.1f mm at (%.2f, %.2f)' % (bw, bh, bx, by))
    mine, minh = 1e9, (1e9, None)
    hole_c = []
    for h in holes:
        size = [p.get('value') for p in h.e.iter('property') if p.get('name') == 'hole size'][0]
        dmm = float(size.split('mm')[0])
        g = h.views['pcbView']['g']
        # core hole svg (Fritzing hole.cpp): hole + 2 * ring + OffsetPixels (2 px at 90 dpi) margin on each side
        ring = float(size.split(',')[1].replace('mm', ''))
        off = dmm / 2 + ring + 2 / MM
        hole_c.append((g['x'] / MM + off, g['y'] / MM + off, dmm))
    info.append('PCB: holes at %s' % ', '.join('(%.1f, %.1f) d%.1f' % c for c in hole_c))
    for it in items:
        if it[1] == 'pad':
            x, y, r = it[3]
            pts = [((x, y), r)]
        else:
            t = it[3]
            pts = [(t['a'], t['w'] / 2), (t['b'], t['w'] / 2)]
            e = min(min(p[0] - bx, bx + bw - p[0], p[1] - by, by + bh - p[1]) for p in (t['a'], t['b'])) - t['w'] / 2
            mine = min(mine, e)
        for (px_, py_), r in pts:
            mine = min(mine, min(px_ - bx, bx + bw - px_, py_ - by, by + bh - py_) - r)
        for hx, hy, hd in hole_c:
            if it[1] == 'pad':
                d = math.hypot(x - hx, y - hy) - r
            else:
                d = segdist((hx, hy), t['a'], t['b']) - t['w'] / 2
            if d < minh[0]:
                minh = (d, desc(it))
    info.append('PCB: min copper-to-board-edge %.2f mm; min copper-to-hole-centre %.2f mm (%s)' % (mine, minh[0], minh[1]))
    if mine < EDGE_MIN:
        errors.append('PCB: copper %.2f mm from the board edge' % mine)
    if minh[0] < HOLE_KEEP:
        errors.append('PCB: copper %.2f mm from a hole centre (< %.1f)' % (minh[0], HOLE_KEEP))
    info.append('PCB: %d pads, %d trace segments (%d top, %d bottom), %d vias' % (
        len(pads), len(traces), sum(t['layer'] == 'top' for t in traces), sum(t['layer'] == 'bot' for t in traces), len(vias)))
    return pads, traces


# ============================================================================================
# Breadboard
# ============================================================================================
def breadboard():
    bb = [o for o in insts if o.mid == 'Breadboard-RSR03MB102-ModuleID'][0]
    bsvg = SvgDoc(open(os.path.join(CORE, 'svg/core/breadboard/breadboard2.svg'), 'rb').read(), px_dpi=72.0)   # Illustrator px
    bfzp = ET.fromstring(open(os.path.join(CORE, 'core/breadboard2.fzp'), 'rb').read())
    bconn = {}
    for c in bfzp.iter('connector'):
        sid = [p.get('svgId') for p in c.iter('p')][0]
        bconn[c.get('id')] = sid
    g = bb.views['breadboardView']['g']
    pts = {}   # node -> scene pt
    for cid, sid in bconn.items():
        try:
            x, y, r = bsvg.geom(sid)
        except (ValueError, IndexError):
            continue
        pts[('BB', cid)] = (g['x'] + x * PX, g['y'] + y * PX)
    uf = UF()
    for b in bfzp.iter('bus'):
        m = [('BB', n.get('connectorId')) for n in b.iter('nodeMember')]
        for a_, b_ in zip(m, m[1:]):
            uf.u(a_, b_)
    partpts = {}
    for o in insts:
        if not hasattr(o, 'conn') or 'breadboardView' not in o.views or o is bb:
            continue
        for cid, d in o.conn.items():
            if 'breadboardView' in d:
                x, y, r = scene_pt(o, 'breadboardView', cid)
                partpts[(o.title, cid)] = (x, y)
        for b in o.buses:
            for a_, b_ in zip(b, b[1:]):
                uf.u((o.title, a_), (o.title, b_))
    tol = 1.5   # px
    hole_index = defaultdict(list)
    for k, p in pts.items():
        hole_index[(round(p[0] / 9), round(p[1] / 9))].append((k, p))

    def near_hole(p):
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for k, q in hole_index[(round(p[0] / 9) + dx, round(p[1] / 9) + dy)]:
                    if math.hypot(p[0] - q[0], p[1] - q[1]) < tol:
                        out.append(k)
        return out
    for k, p in partpts.items():
        for h in near_hole(p):
            uf.u(k, h)
    ends = []
    for w in wires:
        v = w.views.get('breadboardView')
        if not v:
            continue
        gw = v['g']
        a = (gw['x'] + gw['x1'], gw['y'] + gw['y1'])
        b = (gw['x'] + gw['x2'], gw['y'] + gw['y2'])
        wid = ('W', w.title, id(w))
        ends += [(a, wid), (b, wid)]
        uf.u((wid, 0), (wid, 1)) if False else None
        uf.u(wid, wid)
    for p, wid in ends:
        hit = near_hole(p)
        for h in hit:
            uf.u(wid, h)
        for k, q in partpts.items():
            if math.hypot(p[0] - q[0], p[1] - q[1]) < tol:
                uf.u(wid, k)
                hit.append(k)
        for p2, wid2 in ends:
            if wid2 != wid and math.hypot(p[0] - p2[0], p[1] - p2[1]) < tol:
                uf.u(wid, wid2)
                hit.append(wid2)
        if not hit:
            errors.append('breadboard: dangling wire end %s at (%.1f, %.1f)' % (wid[1], p[0], p[1]))
    groups = defaultdict(set)
    for k in partpts:
        groups[uf.f(k)].add(k)
    compare('breadboard', list(groups.values()), skip_hybrid_offboard=False)


# ============================================================================================
# Schematic
# ============================================================================================
def schematic():
    uf = UF()
    term = {}
    for o in insts:
        if not hasattr(o, 'conn') or 'schematicView' not in o.views:
            continue
        for cid, d in o.conn.items():
            if 'schematicView' in d:
                x, y, r = scene_pt(o, 'schematicView', cid, terminal=True)
                term[(o.title, cid)] = (x, y)
        for b in o.buses:
            for a_, b_ in zip(b, b[1:]):
                uf.u((o.title, a_), (o.title, b_))
    segs = []
    for w in wires:
        v = w.views.get('schematicView')
        if not v or v['layer'] != 'schematicTrace':
            continue
        gw = v['g']
        a = (gw['x'] + gw['x1'], gw['y'] + gw['y1'])
        b = (gw['x'] + gw['x2'], gw['y'] + gw['y2'])
        segs.append((a, b, ('W', id(w))))
    tol = 1.0
    for a, b, wid in segs:
        for p in (a, b):
            hit = False
            for k, q in term.items():
                if math.hypot(p[0] - q[0], p[1] - q[1]) < tol:
                    uf.u(wid, k)
                    hit = True
            for a2, b2, wid2 in segs:
                if wid2 != wid and (math.hypot(p[0] - a2[0], p[1] - a2[1]) < tol or math.hypot(p[0] - b2[0], p[1] - b2[1]) < tol):
                    uf.u(wid, wid2)
                    hit = True
                elif wid2 != wid and segdist(p, a2, b2) < tol:
                    uf.u(wid, wid2)    # T-junction onto the middle of another wire
                    hit = True
            if not hit:
                errors.append('schematic: dangling wire end at (%.1f, %.1f)' % p)
    # a terminal lying on the middle of a foreign wire would be an unintended connection
    for k, q in term.items():
        for a, b, wid in segs:
            if segdist(q, a, b) < tol and math.hypot(q[0] - a[0], q[1] - a[1]) >= tol and math.hypot(q[0] - b[0], q[1] - b[1]) >= tol:
                uf.u(wid, k)
    groups = defaultdict(set)
    for k in term:
        groups[uf.f(k)].add(k)
    compare('schematic', list(groups.values()), skip_hybrid_offboard=False)


def dk_pin_map(pads):
    """P1 pad positions: pin n at x = x1 + 2.54*((n-1)//2), odd row lower; names from Nordic."""
    dk = parts['DK1']
    p = {dk.conn[k[1]]['name'] + '#' + k[1]: (x, y) for k, x, y, r in pads if k[0] == 'DK1'}
    byname = {}
    for k, x, y, r in pads:
        if k[0] == 'DK1':
            byname.setdefault(dk.conn[k[1]]['name'], []).append((x, y))
    for port, n in ((6, 9), (11, 14), (12, 15), (13, 16)):
        x, y = byname['P1.%02d' % port][0]
        col, odd = (n - 1) // 2, n % 2
        info.append('PCB: P1.%02d pad at (%.3f, %.3f) mm = header pin %d (column %d, %s row)' % (port, x, y, n, col + 1, 'lower/odd' if odd else 'upper/even'))
    if 'P5V0' in byname:
        info.append('PCB: P5V0 pad at (%.3f, %.3f) mm' % byname['P5V0'][0])
    # P6 socket: Nordic order left to right = pin 3 (PMIC), pin 2 (VDD), pin 1 (GND), 2.54 mm pitch, one row.
    # Expected position from the Nordic UG drawing (measured independently, +-0.15 mm): VDD at DK (28.37, 2.91).
    if all(k in byname for k in ('VDD', 'P6 pin 1', 'P6 pin 3')):
        (x3, y3), (x2, y2), (x1, y1) = byname['P6 pin 3'][0], byname['VDD'][0], byname['P6 pin 1'][0]
        info.append('PCB: P6 pads pin 3 (%.2f, %.2f), pin 2 VDD (%.2f, %.2f), pin 1 (%.2f, %.2f) mm' % (x3, y3, x2, y2, x1, y1))
        if not (abs(x2 - x3 - 2.54) < 0.02 and abs(x1 - x2 - 2.54) < 0.02 and abs(y1 - y2) < 0.02 and abs(y3 - y2) < 0.02):
            errors.append('PCB: P6 pads are not a 2.54 mm row with VDD in the middle')
        if math.hypot(x2 - 28.37, y2 - 2.91) > 0.2:
            errors.append('PCB: P6 VDD pad %.2f/%.2f mm off the Nordic drawing position (28.37, 2.91)' % (x2, y2))
    else:
        errors.append('PCB: P6 VDD socket pads missing')


def silk_vs_pads(pads):
    """Approximate silkscreen text boxes (OCRA: 0.62 em per char, cap height 0.72 em) against exposed pads."""
    small, hits = [], []
    for o in insts:
        if 'pcbView' not in o.views or not hasattr(o, 'svg') or 'pcbView' not in o.svg:
            continue
        sv = o.svg['pcbView']
        g = o.views['pcbView']['g']
        for lid, lst in sv.el.items():
            pass
        for e in sv.root.iter():
            if e.tag.split('}')[-1] != 'text':
                continue
            txt = ''.join(e.itertext()).strip()
            size = float(e.get('font-size', 1)) * sv.sx * 25.4
            x = float(e.get('x')) * sv.sx * 25.4 + g['x'] / MM
            y = float(e.get('y')) * sv.sy * 25.4 + g['y'] / MM
            if e.get('transform'):
                continue
            w = len(txt) * 0.62 * size
            anc = e.get('text-anchor', 'start')
            x0 = x - (w if anc == 'end' else w / 2 if anc == 'middle' else 0)
            box = (x0, y - 0.72 * size, x0 + w, y)
            if size < 0.99 and o.title != 'ADS1115':
                small.append('%s "%s" %.1f' % (o.title, txt, size))
            for k, px_, py_, r in pads:
                dx = max(box[0] - px_, 0, px_ - box[2])
                dy = max(box[1] - py_, 0, py_ - box[3])
                if math.hypot(dx, dy) < r + 0.1:
                    hits.append('%s "%s" over pad %s.%s' % (o.title, txt, k[0], parts[k[0]].conn[k[1]]['name']))
    info.append('silkscreen: %d text items below 1.0 mm font size (notes only): %s' % (len(small), '; '.join(small)))
    for h in hits:
        errors.append('silkscreen text on a pad: ' + h)


pads, traces = pcb()
silk_vs_pads(pads)
dk_pin_map(pads)
breadboard()
schematic()
for line in info:
    print(line)
for e in errors:
    print('ERROR:', e)
print('review_check: %s (%d errors)' % ('PASS' if not errors else 'FAIL', len(errors)))
sys.exit(1 if errors else 0)
