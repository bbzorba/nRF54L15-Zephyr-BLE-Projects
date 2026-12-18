#!/usr/bin/env python3
"""Validate nRF54L15_DK_sensor_shield.fzz without Fritzing.

* unzip + parse every XML file (fz, fzp, svg); reject scripts / external references in SVGs
* rebuild connectivity per view (wires, part buses, breadboard strips/rails) and check every net of
  the shield netlist in breadboard, schematic and PCB view (PCB: traces only; hybrid connectors,
  i.e. the off-board DK VDD pin, are skipped like Fritzing does); no two nets may be shorted
* every wire end is attached (no dangling ends) in all views
* geometric DRC of the PCB: copper clearance between different nets per layer (>= 0.254 mm),
  trace widths (signals >= 0.3 mm, VDD/GND >= 0.6 mm), trace ends on their pads, all copper inside
  the board (with keepout), vias (core ViaModuleID) as copper on both layers with traces on both,
  shield THT pads and vias away from the DK male pins under the shield
"""
import math
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fzlib import Svg, parse_transform, _mat_mul, _apply, IDENT  # noqa: E402
import gen_fritzing as G  # noqa: E402  (geometry constants only)

FZZ = sys.argv[1] if len(sys.argv) > 1 else G.FZZ
KEEPOUT_MM = 0.254
PXMM = 90.0 / 25.4
BB_FZP = os.path.join(G.FRITZING_CORE, 'core/breadboard2.fzp')
errors, notes = [], []
err = errors.append

# expected nets: (instance title, connector NAME); DK pins by connector id
NETS = {
    'VDD': [('DK1', '#connector60'), ('J7', 'VDD'), ('TSL2591', 'VIN'), ('ADS1115', 'VDD')] + [('S%d' % k, 'VCC') for k in range(1, 7)],
    'GND': [('DK1', '#connector38'), ('J7', 'GND'), ('TSL2591', 'GND'), ('ADS1115', 'GND'), ('ADS1115', 'ADDR')] + [('S%d' % k, 'GND') for k in range(1, 7)]
           + [('R%d' % k, 'GND') for k in range(1, 7)]
           + [('J8', 'GND'), ('U2', 'GND'), ('U3', 'GND')] + [('C%d' % k, '-') for k in range(1, 5)],
    'SCL (P1.11)': [('DK1', '#connector33'), ('TSL2591', 'SCL'), ('ADS1115', 'SCL')],
    'SDA (P1.12)': [('DK1', '#connector34'), ('TSL2591', 'SDA'), ('ADS1115', 'SDA')],
    'P1.13 / S1': [('DK1', '#connector35'), ('S1', 'AOUT'), ('R1', 'AOUT')],
    'P1.06 / S6': [('DK1', '#connector28'), ('S6', 'AOUT'), ('R6', 'AOUT')],
    'A0 / S2': [('ADS1115', 'AIN0'), ('S2', 'AOUT'), ('R2', 'AOUT')],
    'A1 / S3': [('ADS1115', 'AIN1'), ('S3', 'AOUT'), ('R3', 'AOUT')],
    'A2 / S4': [('ADS1115', 'AIN2'), ('S4', 'AOUT'), ('R4', 'AOUT')],
    'A3 / S5': [('ADS1115', 'AIN3'), ('S5', 'AOUT'), ('R5', 'AOUT')],
    # v4 Wi-Fi: 5 V -> LD1117V33 -> ESP3V3 (own net, never joined to VDD), UART on DK P2.06 / P2.08 / P2.10
    '5V': [('J8', '5V'), ('C1', '+'), ('U2', 'IN')],
    'ESP3V3': [('U2', 'OUT'), ('C2', '+'), ('C3', '+'), ('C4', '+'), ('R8', '3V3'), ('U3', '3V3')],
    'ESP RST (P2.06)': [('DK1', '#connector48'), ('U3', 'RST')],
    'ESP RXD (P2.08)': [('DK1', '#connector50'), ('U3', 'RXD')],
    'ESP TXD (to R7)': [('U3', 'TXD'), ('R7', 'ESP_TXD')],
    'nRF RX (P2.10)': [('DK1', '#connector52'), ('R7', 'nRF_RX')],
    'ESP EN (R8)': [('U3', 'EN'), ('R8', 'EN')],
}
POWER_NETS = ('VDD', 'GND', '5V', 'ESP3V3')
DK_EXPECT = {'connector60': 'VDD', 'connector38': 'GND', 'connector33': 'P1.11', 'connector34': 'P1.12',
             'connector35': 'P1.13', 'connector28': 'P1.06', 'connector48': 'P2.06', 'connector50': 'P2.08',
             'connector52': 'P2.10'}

z = zipfile.ZipFile(FZZ)
files = {n: z.read(n) for n in z.namelist()}
print('fzz entries:', len(files))
for n, data in files.items():
    try:
        ET.fromstring(data)
    except ET.ParseError as e:
        err('XML parse error in %s: %s' % (n, e))
    if n.endswith('.svg'):
        t = data.decode('utf-8', 'replace')
        if re.search(r'<script|xlink:href\s*=\s*["\'](?!#)|\bhref\s*=\s*["\'](?!#)|@import|url\(\s*["\']?(http|//)|<foreignObject', t, re.I):
            err('suspicious content in %s' % n)
fz_name = [n for n in files if n.endswith('.fz')][0]
root = ET.fromstring(files[fz_name])

fzps = {}
for n, data in files.items():
    if n.startswith('part.') and n.endswith('.fzp'):
        r = ET.fromstring(data)
        fzps[r.get('moduleId')] = (n, r)


def part_info(r):
    conns = {}
    for c in r.iter('connector'):
        d = {'name': c.get('name')}
        for v in c.find('views'):
            d[v.tag] = [(p.get('layer'), p.get('svgId'), p.get('terminalId'), p.get('hybrid') == 'yes') for p in v.findall('p')]
        conns[c.get('id')] = d
    buses = [[m.get('connectorId') for m in b.findall('nodeMember')] for b in r.iter('bus')]
    imgs = {}
    for v in r.find('views'):
        lay = v.find('layers')
        if lay is not None:
            imgs[v.tag] = lay.get('image')
    return conns, buses, imgs


inst = {}
for i in root.find('instances'):
    d = {'module': i.get('moduleIdRef'), 'title': (i.findtext('title') or ''), 'views': {}}
    for v in i.find('views') or []:
        g = v.find('geometry')
        d['views'][v.tag] = {'layer': v.get('layer'), 'geom': g.attrib if g is not None else {},
                             'conns': [(c.get('connectorId'), c.get('layer'),
                                        [(k.get('modelIndex'), k.get('connectorId'), k.get('layer')) for k in c.iter('connect')])
                                       for c in v.iter('connector')]}
        we = v.find('wireExtras')
        if we is not None:
            d['views'][v.tag]['extras'] = we.attrib
    inst[i.get('modelIndex')] = d
by_title = {d['title']: k for k, d in inst.items()}
missing = [t for t in ['DK1', 'TSL2591', 'ADS1115', 'J7', 'J8', 'U2', 'U3', 'R7', 'R8'] + ['S%d' % k for k in range(1, 7)]
           + ['R%d' % k for k in range(1, 7)] + ['C%d' % k for k in range(1, 5)] if t not in by_title]
if missing:
    err('missing instances: %s' % missing)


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


bb_buses = [[m.get('connectorId') for m in b.findall('nodeMember')] for b in ET.parse(BB_FZP).getroot().iter('bus')]


def build(view):
    uf = UF()
    for mi, d in inst.items():
        v = d['views'].get(view)
        if not v:
            continue
        if d['module'] == 'WireModuleID':
            uf.u((mi, 'connector0'), (mi, 'connector1'))
        for cid, layer, cons in v['conns']:
            for (omi, ocid, ol) in cons:
                if omi not in inst:
                    err('%s: dangling connect to modelIndex %s' % (view, omi))
                    continue
                back = [c for c in inst[omi]['views'].get(view, {}).get('conns', []) if c[0] == ocid]
                if not any(mi == x[0] and cid == x[1] for c in back for x in c[2]):
                    err('%s: connect %s.%s -> %s.%s not mirrored' % (view, d['title'], cid, inst[omi]['title'], ocid))
                uf.u((mi, cid), (omi, ocid))
        if d['module'] in fzps:
            for bus in part_info(fzps[d['module']][1])[1]:
                for m in bus[1:]:
                    uf.u((mi, bus[0]), (mi, m))
        if view == 'breadboardView' and d['module'].startswith('Breadboard'):
            for bus in bb_buses:
                for m in bus[1:]:
                    uf.u((mi, bus[0]), (mi, m))
    return uf


def member_cid(title, name):
    mi = by_title[title]
    if name.startswith('#'):
        return mi, name[1:]
    conns = part_info(fzps[inst[mi]['module']][1])[0]
    c = [k for k, d in conns.items() if d['name'] == name]
    if len(c) != 1:
        err('%s: connector named %s found %d times' % (title, name, len(c)))
    return mi, c[0]


dk_conns = part_info(fzps[inst[by_title['DK1']]['module']][1])[0]
for cid, nm in DK_EXPECT.items():
    if dk_conns[cid]['name'] != nm:
        err('DK1 %s is %s, expected %s' % (cid, dk_conns[cid]['name'], nm))


def is_hybrid(mi, cid, view):
    mod = inst[mi]['module']
    if mod not in fzps:
        return False
    c = part_info(fzps[mod][1])[0].get(cid)
    return bool(c and c.get(view) and all(p[3] for p in c[view]))


results = {}
for view in ('breadboardView', 'schematicView', 'pcbView'):
    uf = build(view)
    ok = 0
    groups = {}
    for net, members in NETS.items():
        live = [member_cid(t, n) for t, n in members]
        live = [m for m in live if not is_hybrid(m[0], m[1], view)]
        roots = {uf.f(m) for m in live}
        if len(roots) == 1:
            ok += 1
        else:
            err('%s: net %s is split into %d groups (unrouted)' % (view, net, len(roots)))
        for r in roots:
            groups.setdefault(r, set()).add(net)
    for r, s in groups.items():
        if len(s) > 1:
            err('%s: short between %s' % (view, sorted(s)))
    # dangling wire ends
    dangling = 0
    for mi, d in inst.items():
        v = d['views'].get(view)
        if d['module'] != 'WireModuleID' or not v:
            continue
        have = {c[0] for c in v['conns'] if c[2]}
        for k in ('connector0', 'connector1'):
            if k not in have:
                dangling += 1
                err('%s: wire %s (%s) end %s is not connected' % (view, mi, d['title'], k))
    results[view] = '%d/%d nets complete, %d dangling wire ends' % (ok, len(NETS), dangling)
for v, r in results.items():
    print('%-15s %s' % (v, r))

# ---------- PCB geometric DRC (mm) ----------
uf = build('pcbView')
shapes = []
vias = [mi for mi, d in inst.items() if d['module'] == 'ViaModuleID']
for mi, d in inst.items():
    if 'via' in d['module'].lower() and d['module'] != 'ViaModuleID':
        err('unknown via module %s' % d['module'])


def pcb_svg_for(mi):
    img = part_info(fzps[inst[mi]['module']][1])[2]['pcbView']
    view, fname = img.split('/', 1)
    return Svg(files['svg.%s.%s' % (view, fname)].decode('utf-8'))


pads_tht = []   # (title, cid, centre) for keep-out check
for mi, d in inst.items():
    if d['module'] not in fzps or 'pcbView' not in d['views']:
        continue
    s = pcb_svg_for(mi)
    g = d['views']['pcbView']['geom']
    ox, oy = float(g['x']) / PXMM, float(g['y']) / PXMM
    k = s.sx * 25.4
    conns = part_info(fzps[d['module']][1])[0]
    svgid2cid = {}
    for cid, cd in conns.items():
        for layer, sid, tid, hyb in cd.get('pcbView', []):
            if not hyb:
                svgid2cid[sid] = cid

    def walk(el, m, layers):
        m2 = _mat_mul(m, parse_transform(el.get('transform')))
        lid = el.get('id')
        lay2 = layers | ({lid} if lid in ('copper0', 'copper1') else set())
        tag = el.tag.split('}')[-1]
        if lay2 and tag in ('circle', 'rect', 'ellipse', 'path'):
            cid = svgid2cid.get(lid)
            net = uf.f((mi, cid)) if cid else ('iso', mi, lid or id(el))
            if tag == 'circle':
                cx, cy = _apply(m2, float(el.get('cx', 0)), float(el.get('cy', 0)))
                r = float(el.get('r')) + float(el.get('stroke-width', 0)) / 2
                c = (ox + (cx - s.vb[0]) * k, oy + (cy - s.vb[1]) * k)
                for L in lay2:
                    shapes.append({'kind': 'c', 'layer': L, 'net': net, 'c': c, 'r': r * k, 'who': '%s.%s' % (d['title'], cid or lid)})
                if len(lay2) == 2 and float(el.get('stroke-width', 0)) > 0:
                    pads_tht.append((d['title'], cid, c))
            else:
                x0, y0, x1, y1 = s.bbox(lid) if lid else (0, 0, 0, 0)
                for L in lay2:
                    shapes.append({'kind': 'r', 'layer': L, 'net': net,
                                   'rect': (ox + x0 * k, oy + y0 * k, ox + x1 * k, oy + y1 * k), 'who': '%s.%s' % (d['title'], cid or lid)})
        for ch in el:
            walk(ch, m2, lay2)
    walk(s.root, IDENT, set())

# vias: a ring on both copper layers; geometry like the Hole (2 px margin at 90 dpi)
for mi in vias:
    d = inst[mi]
    el = [i for i in root.find('instances') if i.get('modelIndex') == mi][0]
    props = {p.get('name'): p.get('value') for p in el.findall('property')}
    hole, ring = (float(x.replace('mm', '')) for x in props['hole size'].split(','))
    g = d['views']['pcbView']['geom']
    off = hole / 2 + ring + 25.4 * 2 / 90.0
    c = (float(g['x']) / PXMM + off, float(g['y']) / PXMM + off)
    net = uf.f((mi, 'connector0'))
    for L in ('copper0', 'copper1'):
        shapes.append({'kind': 'c', 'layer': L, 'net': net, 'c': c, 'r': hole / 2 + ring, 'who': '%s.connector0' % d['title']})
    pads_tht.append((d['title'], 'connector0', c))
    layers = {cl for cid, cl, cons in d['views']['pcbView']['conns'] if cons}
    if layers != {'copper0', 'copper1'}:
        err('%s has traces only on %s' % (d['title'], sorted(layers)))
    notes.append('%s at (%.2f, %.2f) mm, hole %.1f mm, ring %.1f mm' % (d['title'], c[0], c[1], hole, ring))

traces = []
for mi, d in inst.items():
    v = d['views'].get('pcbView')
    if d['module'] != 'WireModuleID' or not v:
        continue
    g = v['geom']
    if int(g.get('wireFlags', 0)) & 4 == 0:
        continue
    x, y = float(g['x']), float(g['y'])
    p0 = ((x + float(g['x1'])) / PXMM, (y + float(g['y1'])) / PXMM)
    p1 = ((x + float(g['x2'])) / PXMM, (y + float(g['y2'])) / PXMM)
    w = float(v['extras']['mils']) * 0.0254
    layer = 'copper1' if v['layer'] == 'copper1trace' else 'copper0'
    net = uf.f((mi, 'connector0'))
    traces.append({'mi': mi, 'p0': p0, 'p1': p1, 'w': w, 'layer': layer, 'net': net, 'conns': v['conns']})
    shapes.append({'kind': 's', 'layer': layer, 'net': net, 'a': p0, 'b': p1, 'r': w / 2, 'who': 'trace %s %s' % (mi, d['title'])})


def d_pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def seg_inter(a, b, c, d):
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def d_seg_seg(a, b, c, d):
    if seg_inter(a, b, c, d):
        return 0.0
    return min(d_pt_seg(a, c, d), d_pt_seg(b, c, d), d_pt_seg(c, a, b), d_pt_seg(d, a, b))


def d_pt_rect(p, r):
    return math.hypot(max(r[0] - p[0], 0, p[0] - r[2]), max(r[1] - p[1], 0, p[1] - r[3]))


def d_seg_rect(a, b, r):
    corners = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    if d_pt_rect(a, r) == 0 or d_pt_rect(b, r) == 0:
        return 0.0
    m = min(d_pt_rect(a, r), d_pt_rect(b, r))
    for i in range(4):
        m = min(m, d_seg_seg(a, b, corners[i], corners[(i + 1) % 4]))
    return m


def gap(s, t):
    if s['kind'] == 'c' and t['kind'] == 'c':
        return math.dist(s['c'], t['c']) - s['r'] - t['r']
    if s['kind'] == 's' and t['kind'] == 's':
        return d_seg_seg(s['a'], s['b'], t['a'], t['b']) - s['r'] - t['r']
    if s['kind'] == 'c' and t['kind'] == 's':
        return d_pt_seg(s['c'], t['a'], t['b']) - s['r'] - t['r']
    if s['kind'] == 'r' and t['kind'] == 'r':
        r, q = s['rect'], t['rect']
        return math.hypot(max(q[0] - r[2], r[0] - q[2], 0), max(q[1] - r[3], r[1] - q[3], 0))
    if s['kind'] == 'r' and t['kind'] == 'c':
        return d_pt_rect(t['c'], s['rect']) - t['r']
    if s['kind'] == 'r' and t['kind'] == 's':
        return d_seg_rect(t['a'], t['b'], s['rect']) - t['r']
    return gap(t, s)


viol = []
min_gap = 1e9
for i in range(len(shapes)):
    for j in range(i + 1, len(shapes)):
        s, t = shapes[i], shapes[j]
        if s['layer'] != t['layer'] or s['net'] == t['net']:
            continue
        if s['kind'] != 's' and t['kind'] != 's' and s['who'].split('.')[0] == t['who'].split('.')[0]:
            continue
        gp = gap(s, t)
        if s['kind'] == 's' or t['kind'] == 's':
            min_gap = min(min_gap, gp)
        if gp < KEEPOUT_MM - 1e-6:
            viol.append((round(gp, 3), s['layer'], s['who'], t['who']))
for v in sorted(viol):
    err('DRC clearance %.3f mm < %.3f on %s: %s <-> %s' % (v[0], KEEPOUT_MM, v[1], v[2], v[3]))
print('PCB: %d copper shapes, %d trace segments (%d top, %d bottom), %d vias, min trace clearance to other nets = %.3f mm'
      % (len(shapes), len(traces), sum(t['layer'] == 'copper1' for t in traces), sum(t['layer'] == 'copper0' for t in traces),
         len(vias), min_gap))

for net, members in NETS.items():
    mi, cid = member_cid(*[m for m in members if not is_hybrid(*member_cid(*m), 'pcbView')][0])
    root_ = uf.f((mi, cid))
    ws = [t['w'] for t in traces if t['net'] == root_]
    need = 0.6 if net in POWER_NETS else 0.3
    if not ws:
        err('no traces on net %s' % net)
    elif min(ws) + 1e-4 < need:
        err('trace width %.3f mm < %.2f mm on %s' % (min(ws), need, net))

pad_center = {}
for s in shapes:
    if s['kind'] == 'c':
        pad_center[s['who']] = s['c']
title_of = {mi: d['title'] for mi, d in inst.items()}
tr_by_mi = {t['mi']: t for t in traces}
for t in traces:
    for key, pt in (('connector0', t['p0']), ('connector1', t['p1'])):
        cons = [c for c in t['conns'] if c[0] == key]
        if not cons or not cons[0][2]:
            err('trace %s %s is unconnected' % (t['mi'], key))
            continue
        for (omi, ocid, ol) in cons[0][2]:
            if omi in tr_by_mi:
                o = tr_by_mi[omi]
                q = o['p0'] if ocid == 'connector0' else o['p1']
            else:
                q = pad_center.get('%s.%s' % (title_of[omi], ocid))
            if q is None or math.dist(pt, q) > 0.01:
                err('trace %s %s end %s not on %s.%s (%s)' % (t['mi'], key, pt, title_of[omi], ocid, q))

board = None
for mi, d in inst.items():
    if d['module'] == 'TwoLayerRectanglePCBModuleID':
        g = d['views']['pcbView']['geom']
        el = [i for i in root.find('instances') if i.get('modelIndex') == mi][0]
        props = {p.get('name'): p.get('value') for p in el.findall('property')}
        bx, by = float(g['x']) / PXMM, float(g['y']) / PXMM
        bw, bh = float(props['width']), float(props['height'])
        board = (bx, by, bw, bh)
        for s in shapes:
            if s['kind'] == 'c':
                x0, y0, x1, y1 = s['c'][0] - s['r'], s['c'][1] - s['r'], s['c'][0] + s['r'], s['c'][1] + s['r']
            elif s['kind'] == 'r':
                x0, y0, x1, y1 = s['rect']
            else:
                x0, x1 = min(s['a'][0], s['b'][0]) - s['r'], max(s['a'][0], s['b'][0]) + s['r']
                y0, y1 = min(s['a'][1], s['b'][1]) - s['r'], max(s['a'][1], s['b'][1]) + s['r']
            if x0 < bx + KEEPOUT_MM or y0 < by + KEEPOUT_MM or x1 > bx + bw - KEEPOUT_MM or y1 > by + bh - KEEPOUT_MM:
                err('copper outside/too close to board edge: %s' % s['who'])
        print('board %.1f x %.1f mm at DK (%.2f, %.2f) .. (%.2f, %.2f); DK is %.1f x %.1f mm'
              % (bw, bh, bx, by, bx + bw, by + bh, G.DK_W, G.DK_H))
        if bx < 0 or by < 0 or bx + bw > G.DK_W or by + bh > G.DK_H:
            err('shield outline is not inside the DK footprint')

# P1 socket pads and the P0/P2 pass-through pads at the DK header positions
for hdr in ('P0', 'P1', 'P2'):
    for n in range(1, 21):
        want = G.hdr_pin_xy(hdr, n)
        got = pad_center.get('DK1.%s' % G.dk_cid(hdr, n))
        if got is None or math.dist(want, got) > 0.005:
            err('%s pad %d at %s, expected %s' % (hdr, n, got, want))
# P0/P2 pass-through pads carry no shield traces
for t in traces:
    for (omi, ocid, ol) in [x for c in t['conns'] for x in c[2]]:
        if title_of.get(omi) == 'DK1' and int(ocid[9:]) < 60 and not (20 <= int(ocid[9:]) < 40) and int(ocid[9:]) not in (48, 50, 52):
            err('trace %s ends on P0/P2 pad %s' % (t['mi'], ocid))

# shield THT pads must stay away from the DK male pins under the shield (P0, P2, P30..P32)
dk_pins_under = [G.hdr_pin_xy(h, n) for h in ('P0', 'P2') for n in range(1, 21)]
dk_pins_under += [(x, cy + dy) for cy in G.P5V0_HDR.values() for x in G.P5V0_X for dy in (-1.27, 1.27)]
dk_pins_under += [(x, G.VDD_PIN[1]) for x in G.P6_X] + list(G.P5_PINS)
if board:
    dk_pins_under = [p for p in dk_pins_under if board[0] - 2 < p[0] < board[0] + board[2] + 2 and board[1] - 2 < p[1] < board[1] + board[3] + 2]
min_pin = 1e9
for title, cid, c in pads_tht:
    if title == 'DK1':
        continue
    for p in dk_pins_under:
        dd = math.dist(c, p)
        min_pin = min(min_pin, dd)
        if dd < 2.5:
            err('THT pad %s.%s at (%.2f, %.2f) is %.2f mm from a DK male pin at (%.2f, %.2f)' % (title, cid, c[0], c[1], dd, p[0], p[1]))
print('shield THT pads: %d; closest DK male pin under the shield: %.2f mm (limit 2.5 mm)' % (len(pads_tht), min_pin))

# mounting holes: positions/diameter as the DK, copper keep-out around them
holes = []
for mi, d in inst.items():
    if d['module'] == 'HoleModuleID':
        el = [i for i in root.find('instances') if i.get('modelIndex') == mi][0]
        props = {p.get('name'): p.get('value') for p in el.findall('property')}
        dia = float(props['hole size'].split(',')[0].replace('mm', ''))
        g = d['views']['pcbView']['geom']
        off = dia / 2 + 25.4 * 2 / 90.0
        holes.append((float(g['x']) / PXMM + off, float(g['y']) / PXMM + off, dia))
want = sorted(G.MOUNT_HOLES)
got = sorted((round(x, 3), round(y, 3)) for x, y, _ in holes)
if len(got) != len(want) or any(math.dist(a, b) > 0.01 for a, b in zip(got, want)):
    err('mounting holes %s, expected %s' % (got, want))
if any(abs(dd - G.HOLE_D) > 1e-6 for _, _, dd in holes):
    err('mounting hole diameter is not %.1f mm' % G.HOLE_D)
min_hole = 1e9
for s_ in shapes:
    for hx, hy, _ in holes:
        if s_['kind'] == 'c':
            dd = math.dist(s_['c'], (hx, hy)) - s_['r']
        elif s_['kind'] == 's':
            dd = d_pt_seg((hx, hy), s_['a'], s_['b']) - s_['r']
        else:
            dd = d_pt_rect((hx, hy), s_['rect'])
        min_hole = min(min_hole, dd)
        if dd < G.HOLE_KEEPOUT:
            err('copper %s is %.2f mm from mounting hole (%.1f, %.1f), keep-out %.1f' % (s_['who'], dd, hx, hy, G.HOLE_KEEPOUT))
print('mounting holes: %d x %.1f mm at %s; closest copper %.2f mm from a hole centre (keep-out %.1f mm)'
      % (len(holes), G.HOLE_D, got, min_hole, G.HOLE_KEEPOUT))

# ESP-01S antenna: no copper of any net on either layer inside the keep-out (module antenna end + margin)
kx0, ky0, kx1, ky1 = G.ANT_KEEPOUT
ant_min = 1e9
for s_ in shapes:
    if s_['kind'] == 'c':
        dd = d_pt_rect(s_['c'], (kx0, ky0, kx1, ky1)) - s_['r']
    elif s_['kind'] == 's':
        dd = d_seg_rect(s_['a'], s_['b'], (kx0, ky0, kx1, ky1)) - s_['r']
    else:
        dd = gap(s_, {'kind': 'r', 'rect': (kx0, ky0, kx1, ky1)})
    ant_min = min(ant_min, dd)
    if dd < 0:
        err('copper %s inside the ESP-01S antenna keep-out' % s_['who'])
print('ESP-01S antenna keep-out (%.1f..%.1f, %.1f..%.1f mm): copper free, nearest copper %.2f mm away'
      % (kx0, kx1, ky0, ky1, ant_min))
# ESP3V3 / 5V must never touch VDD (separate supplies): net groups are compared above (short check); also assert here
roots = {n: {uf.f(member_cid(t, nm)) for t, nm in NETS[n] if not is_hybrid(*member_cid(t, nm), 'pcbView')} for n in ('VDD', '5V', 'ESP3V3', 'GND')}
for a_ in roots:
    for b_ in roots:
        if a_ < b_ and roots[a_] & roots[b_]:
            err('PCB: %s and %s are connected' % (a_, b_))
print('supplies VDD / 5V / ESP3V3 / GND are four separate copper nets in the PCB view')

for n in notes:
    print('note:', n)
if errors:
    print('\nFAILED (%d):' % len(errors))
    for e in errors[:80]:
        print(' -', e)
    sys.exit(1)
print('\nALL CHECKS PASSED')
