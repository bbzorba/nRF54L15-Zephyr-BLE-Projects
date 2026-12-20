#!/usr/bin/env python3
"""Independent check of the files that get manufactured: the Fritzing Gerbers + Excellon drill file.

Extracts the copper netlist from gerbers/*.gtl/*.gbl (flashes + traces, geometric overlap) and the plated
holes, maps every THT pad of the sketch (positions from check_fritzing.py) onto it, and compares with the
expected nets in check_fritzing.NETS. Also reports minimum copper clearance and annular ring.
Usage: tools/check_gerbers.py [gerber_dir]   (default: hw_design/gerbers)
The DK's own GND pins (P1 pin 2 and P1 pin 19) are one net on the DK (ground plane), so GND copper that
reaches the DK through either pin counts as one net; this is reported as a note.
"""
import contextlib, glob, io, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
GDIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'gerbers')
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, 'check_fritzing.py')).read().replace('sys.exit(1)', 'pass')
g = {'__name__': 'check_fritzing_lib', '__file__': os.path.join(HERE, 'check_fritzing.py')}
_argv, sys.argv = sys.argv, ['check_fritzing.py']
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(src, 'check_fritzing.py', 'exec'), g)
sys.argv = _argv
pads, NETS, member_cid = g['pads_tht'], g['NETS'], g['member_cid']
dk = g['part_info'](g['fzps'][g['inst'][g['by_title']['DK1']]['module']][1])[0]
BOARD_H = 63.5
errors = []


def one(pat):
    f = glob.glob(os.path.join(GDIR, pat))
    if len(f) != 1:
        sys.exit('expected one %s in %s, found %d' % (pat, GDIR, len(f)))
    return f[0]


def parse_gerber(fn):
    txt = open(fn).read()
    if '%MOIN*%' not in txt or '%FSLAX23Y23*%' not in txt:
        sys.exit('%s: unexpected units/format' % fn)
    ap, cur, x, y, fl, sg = {}, None, 0.0, 0.0, [], []
    for tok in re.split(r'\*', re.sub(r'[%\s]', '', txt)):
        m = re.match(r'ADD(\d+)C,([\d.]+)', tok)
        if m:
            ap[int(m.group(1))] = float(m.group(2)) * 25.4
            continue
        m = re.match(r'(?:G54)?D(\d+)$', tok)
        if m and int(m.group(1)) >= 10:
            cur = int(m.group(1))
            continue
        m = re.match(r'(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])$', tok)
        if m:
            nx = int(m.group(1)) * 0.0254 if m.group(1) else x
            ny = int(m.group(2)) * 0.0254 if m.group(2) else y
            if m.group(3) == '3':
                fl.append(((nx, ny), ap[cur] / 2))
            elif m.group(3) == '1':
                sg.append(((x, y), (nx, ny), ap[cur] / 2))
            x, y = nx, ny
    return fl, sg


def d_ps(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def d_ss(a, b, c, d):
    def ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
    if ccw(a, c, d) * ccw(b, c, d) < 0 and ccw(a, b, c) * ccw(a, b, d) < 0:
        return 0.0
    return min(d_ps(a, c, d), d_ps(b, c, d), d_ps(c, a, b), d_ps(d, a, b))


items = []   # (layer, kind, geometry)
for L, pat in (('top', '*copperTop.gtl'), ('bottom', '*copperBottom.gbl')):
    fl, sg = parse_gerber(one(pat))
    items += [(L, 'c', (c, r)) for c, r in fl] + [(L, 's', (a, b, r)) for a, b, r in sg]
par = list(range(len(items)))


def f(i):
    while par[i] != i:
        par[i] = par[par[i]]
        i = par[i]
    return i


def gap(A, B):
    if A[1] == 'c' and B[1] == 'c':
        return math.dist(A[2][0], B[2][0]) - A[2][1] - B[2][1]
    if A[1] == 'c':
        return d_ps(A[2][0], B[2][0], B[2][1]) - A[2][1] - B[2][2]
    if B[1] == 'c':
        return gap(B, A)
    return d_ss(A[2][0], A[2][1], B[2][0], B[2][1]) - A[2][2] - B[2][2]


pairs = []
for i in range(len(items)):
    for j in range(i + 1, len(items)):
        if items[i][0] == items[j][0]:
            d = gap(items[i], items[j])
            if d <= 0.001:
                par[f(i)] = f(j)
            else:
                pairs.append((d, i, j))
txt = open(one('*drill.txt')).read()
if 'INCH' not in txt:
    sys.exit('drill file not in inches')
tools, tool, holes = {}, None, []
for line in txt.splitlines():
    m = re.match(r'T(\d+)C([\d.]+)', line)
    if m:
        tools[m.group(1)] = float(m.group(2)) * 25.4
        continue
    m = re.match(r'T(\d+)$', line)
    if m:
        tool = m.group(1)
        continue
    m = re.match(r'X(\d+)Y(\d+)', line)
    if m:
        holes.append(((int(m.group(1)) * 0.00254, int(m.group(2)) * 0.00254), tools[tool], int(tool) >= 100))
flash = [i for i, it in enumerate(items) if it[1] == 'c']
min_ring, n_pth, n_npth = 9.0, 0, 0
for c, dia, plated in holes:
    hit = [i for i in flash if math.dist(items[i][2][0], c) < 0.05]
    if plated:
        n_pth += 1
        if {items[i][0] for i in hit} != {'top', 'bottom'}:
            errors.append('plated hole at (%.2f, %.2f) without a pad on both layers' % c)
        for i in hit[1:]:
            par[f(i)] = f(hit[0])
        for i in hit:
            min_ring = min(min_ring, items[i][2][1] - dia / 2)
    else:
        n_npth += 1
        for it in items:
            d = (math.dist(it[2][0], c) - it[2][1]) if it[1] == 'c' else d_ps(c, it[2][0], it[2][1]) - it[2][2]
            if d - dia / 2 < 0.5:
                errors.append('copper %.2f mm from mounting hole at (%.2f, %.2f)' % (d - dia / 2, c[0], c[1]))
pin_net = {}
for t, cid, (x, y) in pads:
    hit = [i for i in flash if math.dist(items[i][2][0], (x, BOARD_H - y)) < 0.1]
    if not hit:
        errors.append('no Gerber pad for %s.%s' % (t, cid))
    else:
        pin_net[(t, cid)] = f(hit[0])
# the DK ties its GND pins together
dk_gnd = [f_ for (t, cid), f_ in pin_net.items() if t == 'DK1' and dk[cid]['name'] == 'GND']
alias = {r: dk_gnd[0] for r in dk_gnd}
root = lambda k: alias.get(pin_net[k], pin_net[k])
net_root, expected = {}, set()
for name, mem in NETS.items():
    rs = set()
    for t, nm in mem:
        k = (t, member_cid(t, nm)[1])
        expected.add(k)
        if k in pin_net:
            rs.add(root(k))
    if len(rs) != 1:
        errors.append('net %s is open (%d pieces)' % (name, len(rs)))
    net_root[name] = rs
seen = {}
for name, rs in net_root.items():
    for r in rs:
        if r in seen:
            errors.append('short: %s and %s' % (seen[r], name))
        seen[r] = name
for k in pin_net:
    if k not in expected and root(k) in seen and not (k[0] == 'DK1' and dk[k[1]]['name'] == 'GND'):
        errors.append('extra pad %s.%s on net %s' % (k[0], k[1], seen[root(k)]))
gnd_pins = sorted({dk[cid]['name'] + ' ' + cid for (t, cid) in pin_net if t == 'DK1' and dk[cid]['name'] == 'GND'
                   and pin_net[(t, cid)] in {pin_net[k] for k in pin_net if k[0] != 'DK1'}})
mc = min(pairs) if pairs else (9, 0, 0)
print('Gerbers: %s' % os.path.relpath(GDIR))
print('copper: %d pads, %d trace segments; holes: %d plated, %d mounting' % (len(flash), len(items) - len(flash), n_pth, n_npth))
print('pads mapped to sketch pins: %d of %d' % (len(pin_net), len(pads)))
print('min copper clearance %.3f mm, min annular ring %.3f mm, drills %s mm'
      % (mc[0], min_ring, ', '.join('%.2f' % v for v in sorted(set(tools.values())))))
print('nets: %d/%d complete, no shorts' % (sum(len(r) == 1 for r in net_root.values()), len(NETS)) if not errors else '')
print('note: shield GND reaches the DK ground through %d DK GND pins (%s)' % (len(gnd_pins), '; '.join(gnd_pins)))
if mc[0] < 0.2:
    errors.append('copper clearance below 0.2 mm')
if min_ring < 0.25:
    errors.append('annular ring below 0.25 mm')
if errors:
    print('GERBER CHECK FAILED:\n - ' + '\n - '.join(errors))
    sys.exit(1)
print('GERBER CHECK PASSED')
