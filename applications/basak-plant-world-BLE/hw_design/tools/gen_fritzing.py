#!/usr/bin/env python3
"""Generate the nRF54L15 DK sensor shield: Fritzing parts and the .fzz sketch.

Outputs (relative to hw_design/):
  parts/nRF54L15_DK_PCA10156.fzpz              DK part (drawn here; P0/P1/P2 headers, VDD pin)
  parts/Adafruit_TSL2591_header_only.fzpz      derived from Adafruit's TSL2591 part (header pads only, flat footprint)
  parts/Adafruit_ADS1115_16Bit_I2C_ADC.fzpz    Adafruit's ADS1115 part (breadboard art wrapped in a layer group)
  parts/Sensor_header_1x3_S1..S5.fzpz          1x3 2.54 mm headers VCC/GND/AOUT
  parts/MQ2_header_1x4.fzpz                    MQ-2 module header VCC5/GND/DO/AO
  parts/Resistor_R7_10k.fzpz, Resistor_R8_20k.fzpz, Cap_C1_100n.fzpz   MQ-2 AO divider (+ Pulldown_1M_R6)
  parts/V5_IN_header_1x2.fzpz                  J8, 5 V test point (5 V comes from DK P5V0 via the P31 socket)
  parts/VDD_IN_header_1x2.fzpz                 J7, VDD test point (VDD comes from DK P6 pin 2 via the P6 socket)
  nRF54L15_DK_sensor_shield.fzz

Geometry: PCB coordinates are "DK coordinates" in mm, top view of the DK, origin at the DK
top-left corner (the edge with the LEDs/NFC/P6 header is the top edge, the debugger USB-C is
on the left edge). The DK is 117.0 x 63.5 mm. P0/P1/P2 header positions come from the
community KiCad shield template robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole (MIT),
cross-checked against Nordic's nRF54L15 DK user guide figure (see README).
Fritzing scene units: 90 px per inch.
"""
import heapq
import os
import re
import sys
import zipfile
from collections import defaultdict
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fzlib import Svg  # noqa: E402

ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, 'parts')
SRC = os.path.join(PARTS, 'src')
SKETCH = 'nRF54L15_DK_sensor_shield'
FZZ = os.path.join(ROOT, SKETCH + '.fzz')
USERPARTS = 'C:/Users/Xigmatek/Documents/Fritzing/parts/user'
FRITZING_CORE = '/mnt/d/Softwares/fritzing.0.9.3b.64.pc/fritzing-parts'
AUTHOR = 'Baris Berk Zorba'
DATE = '2026-12-07'

PXMM = 90.0 / 25.4   # scene px per mm


def f(v):
    return ('%.4f' % v).rstrip('0').rstrip('.')


def mm(x, y):
    return (x * PXMM, y * PXMM)


def inch(x, y):
    return (x * 90.0, y * 90.0)


# =============================================================================================
# 1. nRF54L15 DK (PCA10156) geometry, DK coordinates in mm
# =============================================================================================
DK_W, DK_H = 117.0, 63.5
HDR_X1 = 51.620                       # pin 1 column of P0/P1/P2 (template: 115.900615-11.43-52.850615)
HDR_ROW = {'P0': (13.972, 11.432),    # (odd-pin row y, even-pin row y)
           'P1': (26.672, 24.132),
           'P2': (39.372, 36.832)}
PORT_MAX = {'P0': 4, 'P1': 14, 'P2': 10}     # highest port pin on the header (QFN48 nRF54L15)
P5V0_HDR = {'P30': 12.67, 'P31': 25.37, 'P32': 38.07}   # 2x2 5 V headers, centre y; x 42.76/45.30
P5V0_X = (42.761, 45.301)
# P5V0 = pin 1 of P30/P31/P32 (Nordic UG, connector interface: pin 1 P5V0 from the PMIC, 2 and 4 GND, 3 do not connect).
# Pin 1 is the LOWER-LEFT pin (towards P2 / the USB side): review 2026-12-20, two independent sources agree:
#  - Nordic UG figure "nRF54L15 DK GPIO headers" (connector_if page): each 2x2 header has its pin-1 circle and the
#    "P5V0" label at the lower-left pin, "GND" at the top-left (same convention as P0..P2: pin 1 VDD:IO lower-left);
#  - KiCad template robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole: P31 VBUS pad at KiCad (95.61, 77.15) = DK (42.76, 26.64).
# The template numbers the other three pins differently from Nordic, so only pin 1 is used on the shield.
P5V0_PIN = (P5V0_X[0], P5V0_HDR['P31'] + 1.27)
# v2.4 review: the shield takes P5V0 through a 2x2 female socket on its bottom side mating with the DK's P31 male header
# (like the P1 socket); pins 2..4 are pass-through pads, not connected on the shield. Nordic pin order (odd row lower).
P31_PIN = {1: (P5V0_X[0], P5V0_HDR['P31'] + 1.27), 2: (P5V0_X[0], P5V0_HDR['P31'] - 1.27),
           3: (P5V0_X[1], P5V0_HDR['P31'] + 1.27), 4: (P5V0_X[1], P5V0_HDR['P31'] - 1.27)}
# P6 "VDDM CURRENT MEASURE": 1x3 male header at the top edge. Nordic: pin 1 = GND (right), pin 2 = VDD = VDD_nRF/VDDM, the
# nRF54L15 supply (middle), pin 3 = PMIC buck output (left); the DK ships with a jumper on pins 3-2 (nRF54L15 DK HW UG v1.0.0
# fig. 5 "External VDDM supply": jumper on the left two pins, external supply on middle + GND; nPM1304 EK UG: VDD = P6 pin 2,
# GND = P6 pin 1). Not VDD:IO (buffered follower that also feeds the debugger; it left the TSL2591 unpowered, NOTES 2026-12-04).
# Position (v2.4 VDD fix, 2026-12-20): measured on the vector drawing of that figure rendered at 1200 dpi (51.0 px/mm, P1
# pitch 2.54 = 129.5 px), referenced to P1 pin 1. The same drawing puts P1 pin 1 at 51.66/26.66 mm from the board edges
# (template 51.62/26.67) and P31 pin 1 at x 42.72 (template 42.76), so P6 is good to about +-0.15 mm.
P6_Y = 2.91
P6_PIN = {1: (30.91, P6_Y), 2: (28.37, P6_Y), 3: (25.83, P6_Y)}
VDD_PIN = P6_PIN[2]                   # DK VDD (P6 pin 2): the shield VDD rail
P6_X = (P6_PIN[1][0], P6_PIN[2][0], P6_PIN[3][0])   # P6 pins 1 (GND), 2 (VDD), 3 (PMIC side)
P5_PINS = ((33.5, 58.8), (36.05, 58.8), (38.6, 58.8))   # P5 "VDD SWD0 GND" male header, approx.
# Mounting holes: Nordic nRF54L15 DK user guide, "Hardware description", figure "nRF54L15 DK dimensions
# in mm": top holes 5.00 from the top edge at x 12.60, 12.60+31.40, 44.00+69.10; bottom holes 5.00 from
# the bottom edge at x 8.00, 8.00+36.00, 44.00+62.00. Diameter not dimensioned: 3.2 mm (M3) assumed.
MOUNT_HOLES = ((12.6, 5.0), (44.0, 5.0), (113.1, 5.0), (8.0, 58.5), (44.0, 58.5), (106.0, 58.5))
HOLE_D = 3.2
HOLE_KEEPOUT = 3.3   # copper keep-out radius around a hole centre (M3 head 5.5 mm + margin)


def hdr_pin_xy(hdr, n):
    """DK coordinates (mm) of header pin n (1..20). Odd pins = lower row (VDD:IO, x.00, x.02 ...)."""
    col = (n - 1) // 2
    odd, even = HDR_ROW[hdr]
    return HDR_X1 + 2.54 * col, (odd if n % 2 else even)


def hdr_pin_name(hdr, n):
    if n in (1, 20):
        return 'VDD:IO'
    if n in (2, 19):
        return 'GND'
    port = n - 3
    if port > PORT_MAX[hdr]:
        return 'NC'
    return '%s.%02d' % (hdr, port)


DK_NOTES = {
    'P0.00': 'UART30 TXD (VCOM0)', 'P0.01': 'UART30 RXD (VCOM0)', 'P0.02': 'UART30 RTS (VCOM0)',
    'P0.03': 'UART30 CTS (VCOM0)', 'P0.04': 'Button 3',
    'P1.00': '32.768 kHz crystal XL1, not on the header by default', 'P1.01': '32.768 kHz crystal XL2, not on the header by default',
    'P1.02': 'NFC1, not on the header by default', 'P1.03': 'NFC2, not on the header by default',
    'P1.04': 'UART20 TXD (VCOM1, app console), AIN0', 'P1.05': 'UART20 RXD (VCOM1, app console), AIN1',
    'P1.06': 'UART20 RTS -> debugger CTS input (HWFC detection), AIN2', 'P1.07': 'UART20 CTS, driven by the debugger, 100k pull-down, AIN3',
    'P1.08': 'Button 2', 'P1.09': 'Button 1', 'P1.10': 'LED 1', 'P1.11': 'AIN4, free (I2C22 SCL in this app)',
    'P1.12': 'AIN5, free (I2C22 SDA in this app)', 'P1.13': 'Button 0, AIN6', 'P1.14': 'LED 3, AIN7',
    'P2.00': 'external flash IO3', 'P2.01': 'external flash SCK', 'P2.02': 'external flash IO0', 'P2.03': 'external flash IO2',
    'P2.04': 'external flash IO1', 'P2.05': 'external flash CS', 'P2.06': 'trace CLK', 'P2.07': 'trace D0, LED 2',
    'P2.08': 'trace D1', 'P2.09': 'trace D2, LED 0', 'P2.10': 'trace D3',
}


def dk_pins():
    """(cid, header, n, name) for the 60 header pins + the VDD pin."""
    out = []
    for h_i, hdr in enumerate(('P0', 'P1', 'P2')):
        for n in range(1, 21):
            out.append(('connector%d' % (h_i * 20 + n - 1), hdr, n, hdr_pin_name(hdr, n)))
    out.append(('connector60', 'P6', 2, 'VDD'))
    out.append(('connector61', 'P31', 1, 'P5V0'))
    for n in (2, 3, 4):    # socket pads only, not connected on the shield (not on the DK GND bus on purpose)
        out.append(('connector%d' % (60 + n), 'P31', n, 'P31 pin %d' % n))
    # P6 socket (VDD fix): pin 1 GND is a socket pad only; pin 3 (PMIC side) is bridged to pin 2 on the shield (= the jumper)
    out.append(('connector65', 'P6', 1, 'P6 pin 1'))
    out.append(('connector66', 'P6', 3, 'P6 pin 3'))
    return out


def dk_cid(hdr, n):
    if hdr == 'P6':
        return {2: 'connector60', 1: 'connector65', 3: 'connector66'}[n]
    if hdr == 'P31':
        return 'connector%d' % (60 + n)
    return 'connector%d' % ({'P0': 0, 'P1': 20, 'P2': 40}[hdr] + n - 1)


DK_ID = 'nRF54L15_DK_PCA10156_header_map_7c2e9a41d5b84f03a61e2d9c8b0f4a17_1'
SVG_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'

# ---- shield board (PCB view), DK coordinates -------------------------------------------------
BOARD_X0, BOARD_Y0 = 0.0, 0.0      # v2: same outline as the DK
BOARD_W, BOARD_H = DK_W, DK_H


def dk_breadboard_svg():
    """Top view of the DK (117 x 63.5 mm), mm units. Only header pins (and VDD) are connectors."""
    W, H = DK_W, DK_H
    o = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
         % (f(W), f(H), f(W), f(H)), '<g id="breadboard">',
         '<rect x="0" y="0" width="%s" height="%s" rx="3" fill="#1f4e8c" stroke="#0d2a50" stroke-width="0.4"/>' % (f(W), f(H))]
    t = lambda x, y, s, size=1.6, anchor='middle', fill='#ffffff', rot=None: o.append(
        '<text x="%s" y="%s" font-family="Droid Sans" font-size="%s" fill="%s" text-anchor="%s"%s>%s</text>'
        % (f(x), f(y), f(size), fill, anchor, (' transform="rotate(%d %s %s)"' % (rot, f(x), f(y))) if rot else '', escape(s)))
    # mounting holes (approximate), USB-C, debugger, PMIC, SoC, NFC, LEDs, buttons, debug connectors
    for hx, hy in MOUNT_HOLES:
        o.append('<circle cx="%s" cy="%s" r="1.6" fill="#ffffff" stroke="#c0c0c0" stroke-width="0.3"/>' % (f(hx), f(hy)))
    o.append('<rect x="-0.5" y="26.5" width="7.5" height="9.5" rx="1" fill="#c8c8c8" stroke="#707070" stroke-width="0.3"/>')
    t(3.2, 25.4, 'USB-C', 1.3)
    t(8.0, 22.0, 'DEBUGGER', 1.4, 'start')
    o.append('<rect x="14" y="40" width="9" height="9" fill="#202020"/>')
    t(18.5, 51.0, 'nRF5340 debugger', 1.1)
    o.append('<rect x="17" y="15" width="7" height="7" fill="#202020"/>')
    t(20.5, 24.0, 'nPM1300', 1.1)
    o.append('<rect x="95" y="22.5" width="7" height="7" fill="#202020"/>')
    t(98.5, 21.5, 'nRF54L15', 1.3)
    o.append('<circle cx="108.1" cy="25.4" r="1.3" fill="#d4af37"/>')
    o.append('<rect x="84.5" y="4" width="5" height="4" fill="#e0e0e0"/>')
    t(87.0, 3.4, 'NFC', 1.2)
    for i, (lx, ly) in enumerate(((97.8, 4.3), (103.7, 4.3), (97.8, 6.8), (103.7, 6.8))):
        o.append('<rect x="%s" y="%s" width="2" height="1" fill="#30d050"/>' % (f(lx - 1), f(ly - 0.5)))
        t(lx + 2.3, ly + 0.4, 'LED%d' % i, 0.9, 'start')
    for i, (bx, by) in enumerate(((87.7, 49.9), (97.8, 49.9), (87.7, 59.2), (97.8, 59.2))):
        o.append('<rect x="%s" y="%s" width="6" height="6" fill="#e8e8e8"/><circle cx="%s" cy="%s" r="1.7" fill="#202020"/>'
                 % (f(bx - 3), f(by - 3), f(bx), f(by)))
        t(bx, by - 3.6, 'BUTTON %d' % i, 1.0)
    o.append('<rect x="55" y="53.5" width="13" height="5" fill="#303030"/>')
    t(61.5, 52.8, 'DEBUG IN / TRACE', 1.1)
    o.append('<rect x="31" y="56" width="6" height="4" fill="#303030"/>')
    t(34.0, 55.4, 'DEBUG OUT', 1.1)
    t(14.0, 33.0, 'nRF54L15-DK', 2.6, 'start')
    t(14.0, 36.0, 'PCA10156', 1.6, 'start')
    t(113.5, 32.0, 'NORDIC', 3.0, 'middle', '#ffffff', -90)
    t(89.0, 39.5, 'GPIO pins in parentheses need board changes', 1.0, 'middle', '#d0d8ff')
    # P6: VDD current-measure header (top edge). Pin 2 (VDD) is the connector.
    t(23.0, 2.0, 'VDD CURRENT', 1.0, 'end')
    t(23.0, 3.4, 'MEASURE  P6', 1.0, 'end')
    o.append('<rect x="%s" y="%s" width="7.62" height="2.54" fill="#151515"/>' % (f(P6_PIN[3][0] - 1.27), f(P6_Y - 1.27)))
    t(VDD_PIN[0], 6.4, 'VDD', 1.2, 'middle', '#ffe060')
    t(P6_PIN[3][0], 6.4, 'PMIC', 0.9, 'middle', '#ffe060')
    t(P5V0_PIN[0] - 3.2, P5V0_PIN[1] + 3.2, 'P5V0 = pin 1, lower left', 0.9, 'end', '#ffe060')
    t(P6_PIN[1][0], 6.4, 'GND', 1.0)
    # 2x2 P5V0 headers
    for name, cy in P5V0_HDR.items():
        o.append('<rect x="41.43" y="%s" width="5.2" height="5.2" fill="#151515"/>' % f(cy - 2.6))
        for px_ in P5V0_X:
            for py_ in (cy - 1.27, cy + 1.27):
                o.append('<rect x="%s" y="%s" width="0.64" height="0.64" fill="#d4af37"/>' % (f(px_ - 0.32), f(py_ - 0.32)))
        t(40.8, cy + 3.6, 'P5V0', 1.0, 'end')
        t(44.0, cy - 3.0, 'GND', 1.0)
        t(47.6, cy + 0.4, name, 1.0, 'middle', '#ffffff', -90)
    # P0/P1/P2 headers
    for hdr in ('P0', 'P1', 'P2'):
        odd, even = HDR_ROW[hdr]
        o.append('<rect x="%s" y="%s" width="25.4" height="5.08" fill="#151515"/>' % (f(HDR_X1 - 1.27), f(even - 1.27)))
        t(HDR_X1 - 2.6, (odd + even) / 2 + 0.5, 'PORT ' + hdr, 1.1, 'middle', '#ffffff', -90)
        for n in range(1, 21):
            x, y = hdr_pin_xy(hdr, n)
            name = hdr_pin_name(hdr, n)
            lab = name.split('.')[-1] if '.' in name else name
            if hdr == 'P1' and lab in ('00', '01', '02', '03'):
                lab = '(%s)' % lab
            if lab == 'NC':
                lab = ''
            if n % 2:
                t(x, odd + 2.6, lab, 0.9)
            else:
                t(x, even - 1.9, lab, 0.9)
        x1, y1 = hdr_pin_xy(hdr, 1)
        o.append('<rect x="%s" y="%s" width="1.5" height="1.5" fill="none" stroke="#e03030" stroke-width="0.25"/>' % (f(x1 - 0.75), f(y1 - 0.75)))
    for cid, hdr, n, name in dk_pins():
        x, y = (P6_PIN[n] if hdr == 'P6' else P31_PIN[n] if hdr == 'P31' else hdr_pin_xy(hdr, n))
        o.append('<rect id="%spin" x="%s" y="%s" width="0.64" height="0.64" fill="#d4af37" stroke="#8a6d1e" stroke-width="0.08"/>'
                 % (cid, f(x - 0.32), f(y - 0.32)))
    o += ['</g>', '</svg>']
    return '\n'.join(o)


# schematic symbol, mil units: P1 + VDD on the right, P0/P2 on the left
SCH_W, SCH_H = 2000.0, 4800.0


def dk_sch_pin(hdr, n):
    if hdr == 'P6':
        return 'R', {2: 300.0, 3: 400.0, 1: 3100.0}[n]
    if hdr == 'P31':
        return 'R', 200.0 if n == 1 else 2600.0 + 100 * n
    if hdr == 'P1':
        return 'R', 500.0 + 100 * n
    if hdr == 'P0':
        return 'L', 200.0 + 100 * n
    return 'L', 2400.0 + 100 * n


def dk_schematic_svg():
    o = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%sin" height="%sin" viewBox="0 0 %s %s">'
         % (f(SCH_W / 1000), f(SCH_H / 1000), f(SCH_W), f(SCH_H)), '<g id="schematic">',
         '<rect x="300" y="100" width="1400" height="4600" fill="#ffffff" stroke="#000000" stroke-width="10"/>',
         '<text x="1000" y="2350" font-family="Droid Sans" font-size="90" fill="#000000" text-anchor="middle">nRF54L15 DK</text>',
         '<text x="1000" y="2460" font-family="Droid Sans" font-size="60" fill="#000000" text-anchor="middle">PCA10156</text>',
         '<text x="1670" y="510" font-family="Droid Sans" font-size="50" fill="#000000" text-anchor="end" font-weight="bold">P1 header</text>',
         '<text x="330" y="220" font-family="Droid Sans" font-size="50" fill="#000000" font-weight="bold">P0 header</text>',
         '<text x="330" y="2420" font-family="Droid Sans" font-size="50" fill="#000000" font-weight="bold">P2 header</text>']
    for cid, hdr, n, name in dk_pins():
        side, y = dk_sch_pin(hdr, n)
        lab = (name if n == 1 else '%s (n.c.)' % name) if hdr == 'P31' else \
            {2: 'VDD (P6 pin 2)', 3: 'P6 pin 3 PMIC (bridged)', 1: 'P6 pin 1 GND (n.c.)'}[n] if hdr == 'P6' else '%s %s' % (n, name)
        if side == 'L':
            o.append('<line id="%spin" x1="0" y1="%s" x2="300" y2="%s" stroke="#555555" stroke-width="10"/>' % (cid, f(y), f(y)))
            o.append('<rect id="%sterminal" x="0" y="%s" width="0" height="10" fill="none" stroke="none"/>' % (cid, f(y - 5)))
            o.append('<text x="330" y="%s" font-family="Droid Sans" font-size="45" fill="#000000">%s</text>' % (f(y + 15), escape(lab)))
        else:
            o.append('<line id="%spin" x1="1700" y1="%s" x2="2000" y2="%s" stroke="#555555" stroke-width="10"/>' % (cid, f(y), f(y)))
            o.append('<rect id="%sterminal" x="2000" y="%s" width="0" height="10" fill="none" stroke="none"/>' % (cid, f(y - 5)))
            o.append('<text x="1670" y="%s" font-family="Droid Sans" font-size="45" fill="#000000" text-anchor="end">%s</text>' % (f(y + 15), escape(lab)))
    o += ['</g>', '</svg>']
    return '\n'.join(o)


P1_PAD_R, P1_PAD_SW = 0.675, 0.35     # 1.7 mm pad, 1.0 mm drill (as in the KiCad template)


def dk_pcb_svg():
    """Shield-side footprint: the 2x10 socket pads at P1, plus silkscreen. Origin = board origin."""
    W, H = BOARD_W, BOARD_H
    ox, oy = BOARD_X0, BOARD_Y0
    o = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
         % (f(W), f(H), f(W), f(H)), '<g id="silkscreen">']
    t = lambda x, y, s, size=1.2, anchor='middle': o.append(
        '<text x="%s" y="%s" font-family="OCRA" font-size="%s" fill="#000000" text-anchor="%s">%s</text>'
        % (f(x - ox), f(y - oy), f(size), anchor, escape(s)))
    # P1 socket outline (on the bottom side) and pin 1 mark
    x1, _ = hdr_pin_xy('P1', 1)
    _, ye = HDR_ROW['P1']
    o.append('<rect x="%s" y="%s" width="25.4" height="5.08" fill="none" stroke="#000000" stroke-width="0.2"/>'
             % (f(x1 - 1.27 - ox), f(ye - 1.27 - oy)))
    o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.3"/>'
             % (f(x1 - 1.8 - ox), f(26.0 - oy), f(x1 - 1.8 - ox), f(27.4 - oy)))
    # DK male pins under the shield: keep-out outlines (P2 and the P31/P32 5 V headers)
    for h in ('P0', 'P2'):   # pass-through headers: solid outline + pin 1 mark like P1
        _, yhe = HDR_ROW[h]
        o.append('<rect x="%s" y="%s" width="25.4" height="5.08" fill="none" stroke="#000000" stroke-width="0.2"/>'
                 % (f(x1 - 1.27 - ox), f(yhe - 1.27 - oy)))
        o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.3"/>'
                 % (f(x1 - 1.8 - ox), f(HDR_ROW[h][0] - 0.7 - oy), f(x1 - 1.8 - ox), f(HDR_ROW[h][0] + 0.7 - oy)))
    # P31: 2x2 female socket on the bottom (P5V0 = pin 1, lower left): solid outline + pin 1 mark
    o.append('<rect x="%s" y="%s" width="5.08" height="5.08" fill="none" stroke="#000000" stroke-width="0.2"/>'
             % (f(P5V0_X[0] - 1.27 - ox), f(P5V0_HDR['P31'] - 2.54 - oy)))
    o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.3"/>'
             % (f(P5V0_X[0] - 1.8 - ox), f(P31_PIN[1][1] - 0.7 - oy), f(P5V0_X[0] - 1.8 - ox), f(P31_PIN[1][1] + 0.7 - oy)))
    # P6: 1x3 female socket on the bottom (VDD fix 2026-12-20): pin 2 = DK VDD, pin 3 bridged to pin 2 (replaces the DK
    # jumper, which must be removed), pin 1 (GND, right) not connected. Pin 1 mark right of pin 1.
    o.append('<rect x="%s" y="%s" width="7.62" height="2.54" fill="none" stroke="#000000" stroke-width="0.2"/>'
             % (f(P6_PIN[3][0] - 1.27 - ox), f(P6_Y - 1.27 - oy)))
    o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.3"/>'
             % (f(P6_PIN[1][0] + 1.8 - ox), f(P6_Y - 0.7 - oy), f(P6_PIN[1][0] + 1.8 - ox), f(P6_Y + 0.7 - oy)))
    t(VDD_PIN[0] + 1.2, P6_Y + 2.9, 'P6 VDD SOCKET', 1.0)
    t(VDD_PIN[0] + 1.2, P6_Y + 4.4, 'DK P6 JUMPER OFF', 1.0)
    t(P5V0_X[0] + 1.27, P5V0_HDR['P31'] - 3.1, 'P31 5V', 1.0)
    t(P5V0_X[0] - 1.9, P31_PIN[1][1] + 2.4, 'P5V0', 1.0, 'start')
    for name in ('P32',):
        cy = P5V0_HDR[name]
        o.append('<rect x="%s" y="%s" width="5.08" height="5.08" fill="none" stroke="#000000" stroke-width="0.12" stroke-dasharray="0.6,0.6"/>'
                 % (f(P5V0_X[0] - 1.27 - ox), f(cy - 2.54 - oy)))
    o.append('<rect x="%s" y="%s" width="5.08" height="5.08" fill="none" stroke="#000000" stroke-width="0.12" stroke-dasharray="0.6,0.6"/>'
             % (f(P5V0_X[0] - 1.27 - ox), f(P5V0_HDR['P30'] - 2.54 - oy)))
    t(63.05, 42.2, 'P2 PASS-THROUGH, NOT CONNECTED', 0.9)
    t(63.05, 16.4, 'P0 PASS-THROUGH, NOT CONNECTED', 0.9)
    t(44.0, 41.4, 'DK 5V', 0.8)
    t(25.5, 60.6, 'nRF54L15 DK SENSOR SHIELD v2.4', 1.3)
    t(25.5, 59.0, 'P1 SOCKET ON BOTTOM. ADS1115 FACE DOWN. TSL2591 FLAT', 0.8)
    t(98.0, 56.6, 'ADS1115 FACE DOWN', 0.9)
    t(21.5, 57.2, 'AO>R7 10K>P1.06  R8 20K  R6 1M  C1 100N', 0.7)
    # MQ-2 module keep-out (32 x 22 mm, can ~18 mm high, hot): dashed outline
    mx0, my0, mx1, my1 = MQ_BODY
    o.append('<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#000000" stroke-width="0.2" stroke-dasharray="1.2,0.8"/>'
             % (f(mx0 - ox), f(my0 - oy), f(mx1 - mx0), f(my1 - my0)))
    t((mx0 + mx1) / 2, my0 + 3.0, 'MQ-2 MODULE 32 X 22 MM', 1.0)
    t((mx0 + mx1) / 2, my0 + 4.8, 'SENSOR CAN ~18 MM HIGH, HEATER HOT (5 V)', 0.8)
    t((mx0 + mx1) / 2, my0 + 6.4, 'KEEP CLEAR, NOTHING ELSE UNDER IT', 0.8)
    t(TSL_X0 + 2.54 * 2.5, TSL_PIN_Y - TSL_PAD_Y + 1.3, 'TSL2591 FLAT, FACE UP: KEEP OPEN ABOVE', 0.8)
    for i, nm in enumerate(TSL_PADS):
        t(TSL_X0 + 2.54 * i, TSL_PIN_Y - 1.7, '3Vo' if nm == '3.3V' else nm, 1.0)
    for i, nm in enumerate(('VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALRT', 'A0', 'A1', 'A2', 'A3')):
        t(ADS_X - 1.5, ADS_Y0 + 2.54 * i + 0.35, nm, 1.0, 'end')
    for hx, hy in MOUNT_HOLES:   # screw head outline
        o.append('<circle cx="%s" cy="%s" r="2.9" fill="none" stroke="#000000" stroke-width="0.15"/>' % (f(hx - ox), f(hy - oy)))
    o.append('</g>')
    o.append('<g id="copper1"><g id="copper0">')
    for hdr in ('P0', 'P1', 'P2'):   # P0/P2: pass-through pads for stacking headers, no shield traces
        for n in range(1, 21):
            x, y = hdr_pin_xy(hdr, n)
            o.append('<circle id="%spin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                     % (dk_cid(hdr, n), f(x - ox), f(y - oy), f(P1_PAD_R), f(P1_PAD_SW)))
    for n, (x, y) in sorted(P31_PIN.items()):   # P31 5 V socket (bottom): pin 1 P5V0, pins 2..4 not connected
        o.append('<circle id="%spin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                 % (dk_cid('P31', n), f(x - ox), f(y - oy), f(P1_PAD_R), f(P1_PAD_SW)))
    for n, (x, y) in sorted(P6_PIN.items()):    # P6 VDD socket (bottom): pin 2 VDD, pin 3 bridged to it, pin 1 n.c.
        o.append('<circle id="%spin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                 % (dk_cid('P6', n), f(x - ox), f(y - oy), f(P1_PAD_R), f(P1_PAD_SW)))
    o += ['</g></g>', '</svg>']
    return '\n'.join(o)


def dk_fzp(base):
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<module fritzingVersion="0.9.3b" moduleId="%s">' % DK_ID,
         ' <version>1</version>', ' <author>%s</author>' % AUTHOR,
         ' <title>nRF54L15 DK (PCA10156)</title>', ' <label>DK</label>', ' <date>%s</date>' % DATE,
         ' <url>https://www.nordicsemi.com/Products/Development-hardware/nRF54L15-DK</url>',
         ' <tags><tag>Nordic</tag><tag>nRF54L15</tag><tag>nRF54L15 DK</tag><tag>PCA10156</tag><tag>BLE</tag></tags>',
         ' <properties>',
         '  <property name="family">microcontroller board (nordic)</property>',
         '  <property name="type">nRF54L15 DK</property>',
         '  <property name="part number">PCA10156</property>',
         ' </properties>',
         ' <description>Nordic nRF54L15 DK (PCA10156), 117.0 x 63.5 mm, with the three 2x10 2.54 mm GPIO headers P0, P1, P2 '
         '(pin n = port pin n-3; pins 1/20 VDD:IO, 2/19 GND), the 2x2 P5V0 header P31 and the 1x3 VDD current-measure header P6 '
         '(pin 1 GND, pin 2 VDD, pin 3 PMIC side; position from the Nordic UG drawing). '
         'Header positions from the community KiCad template robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole (MIT), checked '
         'against the Nordic user guide figure. Breadboard view: top view of the DK. PCB view: the shield-side footprint only, '
         'i.e. the 2x10 socket for P1 at its DK position, the 2x2 socket for P31 (P5V0 = pin 1, lower left), the 1x3 socket for P6 (VDD = pin 2, pin 3 bridged to it in place of the DK jumper), 2x10 pass-through pads for P0 and P2 (no shield traces) and silkscreen.</description>',
         ' <views>',
         '  <iconView><layers image="icon/%s_icon.svg"><layer layerId="icon"/></layers></iconView>' % base,
         '  <breadboardView><layers image="breadboard/%s_breadboard.svg"><layer layerId="breadboard"/></layers></breadboardView>' % base,
         '  <schematicView><layers image="schematic/%s_schematic.svg"><layer layerId="schematic"/></layers></schematicView>' % base,
         '  <pcbView><layers image="pcb/%s_pcb.svg"><layer layerId="copper0"/><layer layerId="silkscreen"/><layer layerId="copper1"/></layers></pcbView>' % base,
         ' </views>', ' <connectors>']
    for cid, hdr, n, name in dk_pins():
        if hdr == 'P31':
            d = ('DK P5V0 (5.0 V from the USB/PMIC), pin 1 of P31 = lower-left pin (Nordic UG figure: pin-1 circle + P5V0 label); '
                 'the shield mates with it through a 2x2 female socket on its bottom side') if n == 1 else \
                'P31 pin %d: socket pad only, not connected on the shield' % n
        elif hdr == 'P6':
            d = {2: 'DK VDD = P6 pin 2 (middle; VDD_nRF/VDDM, 1.8-3.3 V, set to 3.3 V), not VDD:IO. The shield takes it through '
                    'a 1x3 female socket on its bottom side.',
                 3: 'P6 pin 3 (left): PMIC buck output. The DK jumper normally bridges it to pin 2; with the shield fitted the '
                    'jumper is removed and the shield bridges pin 3 to pin 2 instead.',
                 1: 'P6 pin 1 (right): GND. Socket pad only, not connected on the shield.'}[n]
        else:
            d = '%s pin %d: %s' % (hdr, n, name)
            if name in DK_NOTES:
                d += ' (%s)' % DK_NOTES[name]
        pcb_hybrid = '' if hdr in ('P0', 'P1', 'P2', 'P31', 'P6') else ' hybrid="yes"'
        o += ['  <connector id="%s" name="%s" type="male">' % (cid, escape(name)),
              '   <description>%s</description>' % escape(d), '   <views>',
              '    <breadboardView><p layer="breadboard" svgId="%spin"/></breadboardView>' % cid,
              '    <schematicView><p layer="schematic" svgId="%spin" terminalId="%sterminal"/></schematicView>' % (cid, cid),
              '    <pcbView><p layer="copper0" svgId="%spin"%s/><p layer="copper1" svgId="%spin"%s/></pcbView>'
              % (cid, pcb_hybrid, cid, pcb_hybrid),
              '   </views>', '  </connector>']
    o += [' </connectors>', ' <buses>']
    for bus in ('GND', 'VDD:IO'):
        o.append('  <bus id="%s">' % bus)
        for cid, hdr, n, name in dk_pins():
            if name == bus:
                o.append('   <nodeMember connectorId="%s"/>' % cid)
        o.append('  </bus>')
    o += [' </buses>', '</module>']
    return '\n'.join(o)


def write_fzpz(fname, files):
    with zipfile.ZipFile(os.path.join(PARTS, fname), 'w', zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    return files


def build_dk_part():
    base = DK_ID
    bb = dk_breadboard_svg()
    return write_fzpz('nRF54L15_DK_PCA10156.fzpz', {
        'part.%s.fzp' % base: dk_fzp(base),
        'svg.breadboard.%s_breadboard.svg' % base: bb,
        'svg.schematic.%s_schematic.svg' % base: dk_schematic_svg(),
        'svg.pcb.%s_pcb.svg' % base: dk_pcb_svg(),
        'svg.icon.%s_icon.svg' % base: bb.replace('<g id="breadboard">', '<g id="icon">'),
    })


# =============================================================================================
# 2. Adafruit parts
# =============================================================================================
def load_fzpz(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n).decode('utf-8') for n in z.namelist()}


def wrap_breadboard(bb):
    if 'id="breadboard"' in bb:
        return bb
    m = re.search(r'<svg[^>]*>', bb)
    bb = bb[:m.end()] + '<g id="breadboard">' + bb[m.end():]
    return bb[:bb.rfind('</svg>')] + '</g></svg>'


def black_silk(svg):
    # Fritzing recolours silkscreen drawn as 'white'/'black' to the view colour (white), which is invisible on the
    # white preview background; an explicit #000000 is kept. Same layer, same geometry.
    return re.sub(r'(stroke|fill)=(["\'])(white|black)\2', r'\1="#000000"', svg)


TSL_SRC_ID = 'adafruit_db6bce3efb076895869aa13b41eef865_1'
TSL_SVG_ID = 'adafruit_f47ffeb0e578f104ec1994e0747e99b5_1'
TSL_ID = 'Adafruit_TSL2591_header_only_3b9d0e6a7f2c4c18b5a1e94d2c7f6a05_1'
TSL_KEEP = ['connector%d' % i for i in range(27, 33)]   # VIN 3Vo GND SCL SDA INT
ADS_SRC_ID = 'adafruit_b5f9951570be0e9678775cd7193acf99'
ADS_BASE = 'Adafruit_ADS1115_shield_8d3f1c6b2a7e4f90b1c5d7e9a2f4b6c8'
ADS_ID = ADS_BASE + '_1'


TSL_W = 25.4                       # module width (mm); 1x6 header centred on it
TSL_H = 17.78                      # module height (mm)
TSL_PAD_Y = 15.24                  # pad row inside the footprint (2.54 mm above the south edge)
TSL_PAD_X0 = 6.35                  # VIN pad (Adafruit: 18 px of 72 per inch)
# Flat (parallel to the board, component side UP, soldered on a 1x6 header, face away from the board): seen from the
# top the header is on the south edge, left to right VIN 3Vo GND SCL SDA INT, the sensor chip towards the middle.
TSL_ORDER = ['connector27', 'connector28', 'connector29', 'connector30', 'connector31', 'connector32']


def tsl_flat_pcb_svg():
    """TSL2591 lying flat on the shield: copper = the 6 header pads (same 1.78 mm pads as Adafruit's part);
    silkscreen = the module outline (25.4 x 17.78 mm, as the Adafruit footprint), the sensor chip (approximate
    position) and a pin-1 (VIN) mark."""
    o = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" baseProfile="tiny" width="%smm" height="%smm" '
         'viewBox="0 0 %s %s">' % (f(TSL_W), f(TSL_H), f(TSL_W), f(TSL_H)), '<g id="silkscreen">']
    o.append('<rect x="0.15" y="0.15" width="%s" height="%s" rx="2.4" fill="none" stroke="#000000" stroke-width="0.3"/>'
             % (f(TSL_W - 0.3), f(TSL_H - 0.3)))
    o.append('<rect x="%s" y="5.3" width="3.2" height="3.2" fill="none" stroke="#000000" stroke-width="0.25"/>' % f(TSL_W / 2 - 1.6))
    o.append('<text x="%s" y="4.3" font-family="OCRA" font-size="0.8" fill="#000000" text-anchor="middle">SENSOR (APPROX.)</text>' % f(TSL_W / 2))
    o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.3"/>'
             % (f(TSL_PAD_X0 - 1.5), f(TSL_PAD_Y + 1.5), f(TSL_PAD_X0 - 1.5), f(TSL_PAD_Y - 1.5)))
    o.append('</g><g id="copper1"><g id="copper0">')
    for i, c in enumerate(TSL_ORDER):
        o.append('<circle id="%spad" cx="%s" cy="%s" r="0.6945" fill="none" stroke="#F7BD13" stroke-width="0.389"/>'
                 % (c, f(TSL_PAD_X0 + 2.54 * i), f(TSL_PAD_Y)))
    o.append('</g></g></svg>')
    return '\n'.join(o)


def build_tsl_part():
    import xml.etree.ElementTree as ET
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    src = load_fzpz(os.path.join(SRC, 'Adafruit_TSL2591.fzpz'))
    r = ET.fromstring(src['part.%s.fzp' % TSL_SRC_ID].encode('utf-8'))
    r.set('moduleId', TSL_ID)
    r.set('fritzingVersion', '0.9.3b')
    r.attrib.pop('referenceFile', None)
    r.find('title').text = 'Adafruit TSL2591 (0.1in header, flat)'
    d = r.find('description')
    d.text = ('Adafruit TSL2591 high dynamic range light sensor (PID 1980), derived from the Adafruit Fritzing part '
              '(github.com/adafruit/Fritzing-Library, CC BY-SA 3.0). PCB footprint reduced to the 1x6 0.1in header '
              '(VIN, 3Vo, GND, SCL, SDA, INT); STEMMA QT pads and mounting holes removed so no extra copper lands on '
              'the shield. Mounted FLAT (parallel to the board, face up) on the 1x6 header: '
              'top view left to right VIN 3Vo GND SCL SDA INT.')
    for lay in r.iter('layers'):
        lay.set('image', lay.get('image').replace(TSL_SVG_ID, TSL_ID))
    conns = r.find('connectors')
    for c in list(conns):
        if c.get('id') not in TSL_KEEP:
            conns.remove(c)
    names = {'connector27': 'VIN'}
    for c in conns:
        if c.get('id') in names:
            c.set('name', names[c.get('id')])
    buses = r.find('buses')
    if buses is not None:
        r.remove(buses)
    fzp = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(r, encoding='unicode')
    pcb_txt = tsl_flat_pcb_svg()
    files = {
        'part.%s.fzp' % TSL_ID: fzp,
        'svg.breadboard.%s_breadboard.svg' % TSL_ID: wrap_breadboard(src['svg.breadboard.%s_breadboard.svg' % TSL_SVG_ID]),
        'svg.schematic.%s_schematic.svg' % TSL_ID: src['svg.schematic.%s_schematic.svg' % TSL_SVG_ID],
        'svg.pcb.%s_pcb.svg' % TSL_ID: pcb_txt,
        'svg.icon.%s_icon.svg' % TSL_ID: src['svg.icon.%s_icon.svg' % TSL_SVG_ID],
    }
    return write_fzpz('Adafruit_TSL2591_header_only.fzpz', files)


def build_ads_part():
    src = load_fzpz(os.path.join(SRC, 'Adafruit ADS1115 16Bit I2C ADC.fzpz'))
    out = {}
    for k, v in src.items():
        # own moduleId so a copy of the original part in the user's Fritzing library cannot shadow this one
        k, v = k.replace(ADS_SRC_ID, ADS_BASE), v.replace(ADS_SRC_ID, ADS_BASE)
        if k.startswith('part.'):
            v = v.replace('referenceFile="Adafruit ADS1115 16Bit I2C ADC.fzp"', 'fritzingVersion0="0.5.2b"')
            v = v.replace('fritzingVersion0="0.5.2b" fritzingVersion="0.5.2b.02.18.4756"', 'fritzingVersion="0.9.3b"')
        if k.startswith('svg.breadboard.'):
            v = wrap_breadboard(v)
        elif k.startswith('svg.pcb.'):
            v = black_silk(mirror_ads_pcb(v))
        out[k] = v
    return write_fzpz('Adafruit_ADS1115_16Bit_I2C_ADC.fzpz', out)


def mirror_ads_pcb(txt):
    """The user's ADS1115 breakout has its header soldered on the component side, so it plugs in
    FACE DOWN and its pins are mirrored. Footprint = the Adafruit one transposed (x'' = y, y'' = x):
    a mirror image (face down) turned so the 1x10 row is vertical with VDD at the top and A3 at the
    bottom, and the module body to the left of the row. Pads and silkscreen are transformed; the
    breadboard and schematic art are unchanged.
    Top view, top to bottom: VDD GND SCL SDA ADDR ALERT A0 A1 A2 A3."""
    import xml.etree.ElementTree as ET
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    r = ET.fromstring(txt.encode('utf-8'))
    vb = [float(v) for v in r.get('viewBox').split()]
    r.set('viewBox', '%s %s %s %s' % (f(vb[1]), f(vb[0]), f(vb[3]), f(vb[2])))
    w, h = r.get('width'), r.get('height')
    r.set('width', h)
    r.set('height', w)
    pads = 0
    for el in r.iter():
        i = el.get('id') or ''
        if re.fullmatch(r'connector\d+pad', i):
            cx, cy = el.get('cx'), el.get('cy')
            el.set('cx', cy)
            el.set('cy', cx)
            pads += 1
        elif i == 'silkscreen':
            g = ET.Element('{http://www.w3.org/2000/svg}g', {'transform': 'matrix(0 1 1 0 0 0)'})
            for ch in list(el):
                el.remove(ch)
                g.append(ch)
            el.append(g)
    assert pads == 10, pads
    return SVG_HEAD + ET.tostring(r, encoding='unicode')


# =============================================================================================
# 3. Small headers drawn here: S1..S6 (VCC GND AOUT) and J7 (VDD IN)
# =============================================================================================
HDR_PAD_R, HDR_PAD_SW = 0.675, 0.35


def header_part(mod_id, fname, title, label, pins, silk_lines, desc, sch_title, pin1_top=False, bb_module=None):
    """pins: list of (name, description). PCB: vertical column, pin 1 at the BOTTOM (board edge side).
    silk_lines: extra silkscreen elements (strings, mm coords relative to the pad column, x=0 at pad,
    y=0 at the top pad)."""
    n = len(pins)
    pitch = 2.54
    # ---- breadboard: horizontal 1xn male header, pin 1 left
    bw = 2.54 * n
    # optional module drawing (bb_module = (left, right, up, fn(ox, oy) -> svg strings)): standing on the header, drawn first
    ml, mr, up, mfn = bb_module if bb_module else (0.0, 0.0, 0.0, None)
    ox, oy = ml, up
    tw, th = bw + ml + mr, 7.62 + up
    bb = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
          % (f(tw), f(th), f(tw), f(th)), '<g id="breadboard">']
    if mfn:
        bb += mfn(ox, oy)
    bb += ['<rect x="%s" y="%s" width="%s" height="2.54" fill="#202020"/>' % (f(ox), f(oy + 3.4), f(bw))]
    if not mfn:
        bb.append('<text x="%s" y="%s" font-family="Droid Sans" font-size="1.8" fill="#000000" text-anchor="middle">%s</text>'
                  % (f(ox + bw / 2), f(oy + 2.2), escape(label)))
    for i, (name, _) in enumerate(pins):
        x = ox + 1.27 + 2.54 * i
        bb.append('<rect x="%s" y="%s" width="0.64" height="3.6" fill="#c8a040"/>' % (f(x - 0.32), f(oy + 2.9)))
        bb.append('<rect id="connector%dpin" x="%s" y="%s" width="0.64" height="0.64" fill="#8c6c20"/>' % (i, f(x - 0.32), f(oy + 4.35)))
        bb.append('<text x="%s" y="%s" font-family="Droid Sans" font-size="0.9" fill="#000000" text-anchor="middle">%s</text>' % (f(x), f(oy + 7.4), escape(name[:4])))
    bb += ['</g>', '</svg>']
    # ---- schematic: pins on the left, 0.1 in grid
    sh = 100 * (n + 1) + 50   # extra 0.05 in so the title sits below the last pin name
    sc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="0.8in" height="%sin" viewBox="0 0 800 %d">'
          % (f(sh / 1000), sh), '<g id="schematic">',
          '<rect x="300" y="20" width="480" height="%d" fill="#ffffff" stroke="#000000" stroke-width="10"/>' % (sh - 40),
          '<text x="765" y="%d" font-family="Droid Sans" font-size="55" fill="#000000" text-anchor="end">%s</text>'
          % (sh - 35, escape(sch_title))]
    for i, (name, _) in enumerate(pins):
        y = 100 * (i + 1)
        sc.append('<line id="connector%dpin" x1="0" y1="%d" x2="300" y2="%d" stroke="#555555" stroke-width="10"/>' % (i, y, y))
        sc.append('<rect id="connector%dterminal" x="0" y="%d" width="0" height="10" fill="none" stroke="none"/>' % (i, y - 5))
        sc.append('<text x="320" y="%d" font-family="Droid Sans" font-size="45" fill="#000000">%d %s</text>' % (y + 15, i + 1, escape(name)))
    sc += ['</g>', '</svg>']
    # ---- pcb: vertical column, pin 1 at the bottom. Frame: pad column x=0, top pad y=0 (mm).
    pads = [(0.0, pitch * i) for i in range(n)] if pin1_top else [(0.0, pitch * (n - 1 - i)) for i in range(n)]
    xs = [-1.3, 1.45]
    ys = [-1.3, pitch * (n - 1) + 1.3]
    for dx, dy, txt, size, anchor in silk_lines:
        wdt = len(txt) * size * 0.65
        x0 = dx - (wdt if anchor == 'end' else wdt / 2 if anchor == 'middle' else 0)
        xs += [x0, x0 + wdt]
        ys += [dy - size, dy + 0.2 * size]
    ox, oy = -min(xs) + 0.2, -min(ys) + 0.2
    pw, ph = max(xs) + ox + 0.2, max(ys) + oy + 0.2
    pc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
          % (f(pw), f(ph), f(pw), f(ph)), '<g id="silkscreen">']
    x1, y1 = pads[0]
    pc.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.25"/>'
              % (f(x1 + 1.15 + ox), f(y1 - 0.8 + oy), f(x1 + 1.15 + ox), f(y1 + 0.8 + oy)))
    for dx, dy, txt, size, anchor in silk_lines:
        pc.append('<text x="%s" y="%s" font-family="OCRA" font-size="%s" fill="#000000" text-anchor="%s">%s</text>'
                  % (f(dx + ox), f(dy + oy), f(size), anchor, escape(txt)))
    pc += ['</g>', '<g id="copper1"><g id="copper0">']
    for i, (x, y) in enumerate(pads):
        pc.append('<circle id="connector%dpin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                  % (i, f(x + ox), f(y + oy), f(HDR_PAD_R), f(HDR_PAD_SW)))
    pc += ['</g></g>', '</svg>']
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<module fritzingVersion="0.9.3b" moduleId="%s">' % mod_id,
         ' <version>1</version>', ' <author>%s</author>' % AUTHOR, ' <title>%s</title>' % escape(title),
         ' <label>%s</label>' % re.sub(r'\d+$', '', label), ' <date>%s</date>' % DATE,
         ' <tags><tag>pin header</tag><tag>2.54 mm</tag></tags>',
         ' <properties><property name="family">pin header</property><property name="pins">%d</property>'
         '<property name="pitch">2.54 mm</property></properties>' % n,
         ' <description>%s</description>' % escape(desc), ' <views>',
         '  <iconView><layers image="icon/%s_icon.svg"><layer layerId="icon"/></layers></iconView>' % mod_id,
         '  <breadboardView><layers image="breadboard/%s_breadboard.svg"><layer layerId="breadboard"/></layers></breadboardView>' % mod_id,
         '  <schematicView><layers image="schematic/%s_schematic.svg"><layer layerId="schematic"/></layers></schematicView>' % mod_id,
         '  <pcbView><layers image="pcb/%s_pcb.svg"><layer layerId="copper0"/><layer layerId="silkscreen"/><layer layerId="copper1"/></layers></pcbView>' % mod_id,
         ' </views>', ' <connectors>']
    for i, (name, d) in enumerate(pins):
        cid = 'connector%d' % i
        o += ['  <connector id="%s" name="%s" type="male">' % (cid, escape(name)),
              '   <description>pin %d: %s</description>' % (i + 1, escape(d)), '   <views>',
              '    <breadboardView><p layer="breadboard" svgId="%spin"/></breadboardView>' % cid,
              '    <schematicView><p layer="schematic" svgId="%spin" terminalId="%sterminal"/></schematicView>' % (cid, cid),
              '    <pcbView><p layer="copper0" svgId="%spin"/><p layer="copper1" svgId="%spin"/></pcbView>' % (cid, cid),
              '   </views>', '  </connector>']
    o += [' </connectors>', '</module>']
    bbs = '\n'.join(bb)
    return write_fzpz(fname, {'part.%s.fzp' % mod_id: '\n'.join(o),
                              'svg.breadboard.%s_breadboard.svg' % mod_id: bbs,
                              'svg.schematic.%s_schematic.svg' % mod_id: '\n'.join(sc),
                              'svg.pcb.%s_pcb.svg' % mod_id: '\n'.join(pc),
                              'svg.icon.%s_icon.svg' % mod_id: bbs.replace('<g id="breadboard">', '<g id="icon">')})


S_PINS = [('VCC', 'sensor supply, VDD rail (always on)'), ('GND', 'ground'), ('AOUT', 'sensor analog output')]


def build_sensor_header(k):
    silk = [(0, 2 * 2.54 + 2.3, 'S%d' % k, 1.3, 'middle')]
    if k == 1:   # row labels left of S1 (rows: AOUT top, GND, VCC at the board edge)
        silk += [(-1.6, 0.45, 'AOUT', 1.0, 'end'), (-1.6, 2.54 + 0.45, 'GND', 1.0, 'end'), (-1.6, 5.08 + 0.45, 'VCC', 1.0, 'end')]
    mod = 'Sensor_header_1x3_S%d_5e1c7a90b2d34f6e8a0c%04d_1' % (k, k)
    return header_part(mod, 'Sensor_header_1x3_S%d.fzpz' % k, 'Sensor header S%d (1x3 2.54 mm: VCC GND AOUT)' % k,
                       'S%d' % k, S_PINS, silk,
                       'Soil-moisture sensor S%d connection, 1x3 2.54 mm male header. Pin 1 VCC (VDD rail, always on), '
                       'pin 2 GND, pin 3 AOUT. The sensor is wired with jumper wires.' % k, 'S%d sensor' % k)


def build_vdd_in():
    silk = [(-1.6, -1.7, 'J7 VDD TEST', 1.0, 'end'), (-1.6, 0.45, 'GND', 1.0, 'end'), (-1.6, 2.54 + 0.45, 'VDD', 1.0, 'end')]
    return header_part('VDD_IN_header_1x2_9a4f2b7c61e84d0fb3c5%04d_1' % 7, 'VDD_IN_header_1x2.fzpz',
                       'VDD test point (1x2 2.54 mm: VDD GND)', 'J7',
                       [('VDD', 'VDD rail (= DK P6 pin 2 through the P6 socket): test point / fallback input'), ('GND', 'ground')],
                       silk, 'VDD rail test point. The rail comes from DK P6 pin 2 (VDD) through the P6 socket; only if that '
                       'socket is not fitted, wire J7 pin 1 to the DK VDD pin instead (and keep the DK P6 jumper on). Pin 2 GND.', 'J7 VDD test')


def build_rc(mod, fname, label, kind, valtxt, title, desc, pins, pcb_swap=False, bb_flat=None):
    """Standing 2-pin part (resistor 'R' or ceramic capacitor 'C'), 2.54 mm pad pitch (THT).
    connector0 / connector1 = pins[0] / pins[1]. Breadboard: connector1 on the left leg, connector0 on the right.
    PCB: connector0 on the top pad, connector1 2.54 mm below (pcb_swap: the other way round); body outline over
    the lower pad. Schematic: vertical, connector0 on top."""
    bodycol = '#d9c58c' if kind == 'R' else '#e0a030'
    bb = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="5.08mm" height="10.16mm" viewBox="0 0 5.08 10.16">',
          '<g id="breadboard">',
          '<rect x="0.25" y="0.4" width="2.05" height="5.6" rx="0.9" fill="%s" stroke="#8a7a50" stroke-width="0.15"/>' % bodycol]
    if kind == 'R':
        bb += ['<rect x="0.25" y="1.4" width="2.05" height="0.5" fill="#8b4513"/><rect x="0.25" y="2.2" width="2.05" height="0.5" fill="#000000"/>',
               '<rect x="0.25" y="3.0" width="2.05" height="0.5" fill="#2e8b57"/><rect x="0.25" y="4.6" width="2.05" height="0.4" fill="#d4af37"/>']
    bb += ['<rect x="0.95" y="6.0" width="0.64" height="3.5" fill="#a0a0a0"/>',
           '<path d="M1.27,0.6 C1.27,-0.3 3.81,-0.3 3.81,0.6 L3.81,9.5" fill="none" stroke="#a0a0a0" stroke-width="0.5"/>',
           '<rect id="connector1pin" x="0.95" y="8.9" width="0.64" height="0.64" fill="#707070"/>',
           '<rect id="connector0pin" x="3.49" y="8.9" width="0.64" height="0.64" fill="#707070"/>',
           '<text x="3.1" y="4.4" font-family="Droid Sans" font-size="1.2" fill="#000000">%s</text>' % label,
           '</g>', '</svg>']
    if bb_flat:
        # lying flat on the breadboard: legs bb_span columns apart, left leg = bb_left connector
        span, left = bb_flat
        right = 'connector1' if left == 'connector0' else 'connector0'
        xl, xr = 1.27, 1.27 + 2.54 * span
        bb = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="3.9mm" viewBox="0 0 %s 3.9">'
              % (f(xr + 1.27), f(xr + 1.27)), '<g id="breadboard">',
              '<line x1="%s" y1="2.6" x2="%s" y2="2.6" stroke="#a0a0a0" stroke-width="0.5"/>' % (f(xl), f(xr)),
              '<rect x="%s" y="1.7" width="%s" height="1.8" rx="0.8" fill="%s" stroke="#8a7a50" stroke-width="0.15"/>'
              % (f(xl + 2.0), f(xr - xl - 4.0), bodycol),
              '<text x="%s" y="3.0" font-family="Droid Sans" font-size="1.15" fill="#000000" text-anchor="middle">%s %s</text>'
              % (f((xl + xr) / 2), label, valtxt),
              '<rect id="%spin" x="%s" y="2.28" width="0.64" height="0.64" fill="#707070"/>' % (left, f(xl - 0.32)),
              '<rect id="%spin" x="%s" y="2.28" width="0.64" height="0.64" fill="#707070"/>' % (right, f(xr - 0.32)),
              '</g>', '</svg>']
    sc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="0.3in" height="0.3in" viewBox="0 0 300 300">',
          '<g id="schematic">',
          '<line id="connector0pin" x1="100" y1="0" x2="100" y2="%d" stroke="#555555" stroke-width="10"/>' % (70 if kind == 'R' else 120),
          '<rect id="connector0terminal" x="95" y="0" width="10" height="0" fill="none" stroke="none"/>',
          '<line id="connector1pin" x1="100" y1="%d" x2="100" y2="300" stroke="#555555" stroke-width="10"/>' % (230 if kind == 'R' else 180),
          '<rect id="connector1terminal" x="95" y="300" width="10" height="0" fill="none" stroke="none"/>']
    if kind == 'R':
        sc.append('<rect x="65" y="70" width="70" height="160" fill="none" stroke="#000000" stroke-width="10"/>')
    else:
        sc += ['<line x1="50" y1="120" x2="150" y2="120" stroke="#000000" stroke-width="12"/>',
               '<line x1="50" y1="180" x2="150" y2="180" stroke="#000000" stroke-width="12"/>']
    sc += ['<text x="160" y="140" font-family="Droid Sans" font-size="50" fill="#000000">%s</text>' % label,
           '<text x="160" y="210" font-family="Droid Sans" font-size="45" fill="#000000">%s</text>' % valtxt,
           '</g>', '</svg>']
    ox, oy = 1.6, 2.6
    pw, ph = 3.2, 2.54 + 4.0
    ys = (2.54, 0.0) if pcb_swap else (0.0, 2.54)      # y of connector0, connector1
    pc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
          % (f(pw), f(ph), f(pw), f(ph)), '<g id="silkscreen">',
          '<circle cx="%s" cy="%s" r="1.3" fill="none" stroke="#000000" stroke-width="0.15"/>' % (f(ox), f(2.54 + oy)),
          '<text x="%s" y="%s" font-family="OCRA" font-size="1.0" fill="#000000" text-anchor="middle">%s</text>' % (f(ox), f(oy - 1.2), label),
          '</g>', '<g id="copper1"><g id="copper0">']
    for i, y in enumerate(ys):
        pc.append('<circle id="connector%dpin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                  % (i, f(ox), f(y + oy), f(HDR_PAD_R), f(HDR_PAD_SW)))
    pc += ['</g></g>', '</svg>']
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<module fritzingVersion="0.9.3b" moduleId="%s">' % mod,
         ' <version>1</version>', ' <author>%s</author>' % AUTHOR, ' <title>%s</title>' % escape(title),
         ' <label>%s</label>' % kind, ' <date>%s</date>' % DATE,
         ' <tags><tag>%s</tag></tags>' % ('resistor' if kind == 'R' else 'capacitor'),
         ' <properties><property name="family">%s</property><property name="package">THT, standing, 2.54 mm pitch</property></properties>'
         % ('resistor' if kind == 'R' else 'ceramic capacitor'),
         ' <description>%s</description>' % escape(desc), ' <views>',
         '  <iconView><layers image="icon/%s_icon.svg"><layer layerId="icon"/></layers></iconView>' % mod,
         '  <breadboardView><layers image="breadboard/%s_breadboard.svg"><layer layerId="breadboard"/></layers></breadboardView>' % mod,
         '  <schematicView><layers image="schematic/%s_schematic.svg"><layer layerId="schematic"/></layers></schematicView>' % mod,
         '  <pcbView><layers image="pcb/%s_pcb.svg"><layer layerId="copper0"/><layer layerId="silkscreen"/><layer layerId="copper1"/></layers></pcbView>' % mod,
         ' </views>', ' <connectors>']
    for i, (name, d) in enumerate(pins):
        cid = 'connector%d' % i
        o += ['  <connector id="%s" name="%s" type="male">' % (cid, name),
              '   <description>pin %d: %s</description>' % (i + 1, escape(d)), '   <views>',
              '    <breadboardView><p layer="breadboard" svgId="%spin"/></breadboardView>' % cid,
              '    <schematicView><p layer="schematic" svgId="%spin" terminalId="%sterminal"/></schematicView>' % (cid, cid),
              '    <pcbView><p layer="copper0" svgId="%spin"/><p layer="copper1" svgId="%spin"/></pcbView>' % (cid, cid),
              '   </views>', '  </connector>']
    o += [' </connectors>', '</module>']
    bbs = '\n'.join(bb)
    return write_fzpz(fname, {'part.%s.fzp' % mod: '\n'.join(o),
                              'svg.breadboard.%s_breadboard.svg' % mod: bbs,
                              'svg.schematic.%s_schematic.svg' % mod: '\n'.join(sc),
                              'svg.pcb.%s_pcb.svg' % mod: '\n'.join(pc),
                              'svg.icon.%s_icon.svg' % mod: bbs.replace('<g id="breadboard">', '<g id="icon">')})


def build_pulldown(k):
    """R_k: 1 MOhm pull-down S_k AOUT -> GND (for R6: the P1.06 node -> GND, in parallel with R8)."""
    mod = 'Pulldown_1M_standing_R%d_6b2d9e41c3a84f75b0e1%04d_1' % (k, k)
    what = 'sensor S%d AOUT' % k if k < 6 else 'the MQ-2 divider node (P1.06)'
    return build_rc(mod, 'Pulldown_1M_R%d.fzpz' % k, 'R%d' % k, 'R', '1M', 'Resistor 1 MOhm, standing, 2.54 mm (R%d)' % k,
                    '1 MOhm pull-down from %s to GND: an unplugged sensor/module reads ~0 V instead of floating. '
                    '1/4 W (or 1/8 W) axial resistor mounted standing, body over the lower pad.' % what,
                    [('AOUT', 'to %s' % what), ('GND', 'ground')], bb_flat=(5, 'connector1') if k == 6 else None)


def build_r7():
    return build_rc('Resistor_10k_standing_R7_4c8e1f7a2b9d4036a5c1e0d7f3b92a64_1', 'Resistor_R7_10k.fzpz', 'R7', 'R', '10k',
                    'Resistor 10 kOhm, standing, 2.54 mm (R7)',
                    'MQ-2 divider top resistor R1 in the firmware (APP_GAS_DIV_TOP_OHM): module AO to the P1.06 node. Standing axial resistor.',
                    [('AO', 'MQ-2 module AO (0..5 V)'), ('P1.06', 'divider node = P1.06 (AIN2)')], pcb_swap=True, bb_flat=(3, 'connector0'))


def build_r8():
    return build_rc('Resistor_20k_standing_R8_9d3b6e2a7c1f4085b4a2c9e8d1f06b37_1', 'Resistor_R8_20k.fzpz', 'R8', 'R', '20k',
                    'Resistor 20 kOhm, standing, 2.54 mm (R8)',
                    'MQ-2 divider bottom resistor (APP_GAS_DIV_BOTTOM_OHM): P1.06 node to GND, in parallel with the 1 MOhm R6. '
                    'AO 5 V -> 3.31 V at the pin.', [('P1.06', 'divider node = P1.06'), ('GND', 'ground')], bb_flat=(5, 'connector1'))


def build_c1():
    return build_rc('Cap_100n_standing_C1_2e7a5c9b1d3f4068a9b0c4e1f7d82a53_1', 'Cap_C1_100n.fzpz', 'C1', 'C', '100n',
                    'Capacitor 100 nF, standing, 2.54 mm (C1, optional)',
                    'Optional 100 nF ceramic capacitor from the P1.06 node to GND (noise filter for the SAADC input).',
                    [('P1.06', 'divider node = P1.06'), ('GND', 'ground')], bb_flat=(5, 'connector1'))


MQ_PINS = [('VCC5', 'module supply 5 V (heater ~150 mA), DK P5V0 through the P31 socket'), ('GND', 'ground'),
           ('DO', 'digital output: not connected'), ('AO', 'analog output 0..5 V: only through R7 10k, NEVER directly to P1.06')]


def mq2_module_bb(ox, oy):
    """Breadboard art of the MQ-2 module (22 x 32 mm, standing on its 4-pin header): blue PCB, metal sensor can, trimmer, LEDs."""
    cx = ox + 5.08            # header centre
    x0, x1, y0, y1 = cx - 11.0, cx + 11.0, oy + 3.0 - 32.0, oy + 3.0
    o = ['<rect x="%s" y="%s" width="22" height="32" rx="1" fill="#1b4fa0" stroke="#0d2f66" stroke-width="0.3"/>' % (f(x0), f(y0))]
    for hx, hy in ((x0 + 2, y0 + 2), (x1 - 2, y0 + 2)):
        o.append('<circle cx="%s" cy="%s" r="1.2" fill="#d8d8d8" stroke="#0d2f66" stroke-width="0.3"/>' % (f(hx), f(hy)))
    # metal can with mesh
    ccx, ccy = cx, y0 + 12.5
    o.append('<circle cx="%s" cy="%s" r="9" fill="#b8b8b8" stroke="#707070" stroke-width="0.5"/>' % (f(ccx), f(ccy)))
    o.append('<circle cx="%s" cy="%s" r="7" fill="#d9d9d9" stroke="#909090" stroke-width="0.3"/>' % (f(ccx), f(ccy)))
    for d in (-4.5, -1.5, 1.5, 4.5):
        o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#808080" stroke-width="0.3"/>' % (f(ccx - 6.5), f(ccy + d), f(ccx + 6.5), f(ccy + d)))
        o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#808080" stroke-width="0.3"/>' % (f(ccx + d), f(ccy - 6.5), f(ccx + d), f(ccy + 6.5)))
    o.append('<text x="%s" y="%s" font-family="Droid Sans" font-size="2.4" font-weight="bold" fill="#ffffff" text-anchor="middle">MQ-2</text>'
             % (f(cx), f(y0 + 22.8)))
    o.append('<text x="%s" y="%s" font-family="Droid Sans" font-size="1.4" fill="#ffffff" text-anchor="middle">GAS MODULE</text>'
             % (f(cx), f(y0 + 24.4)))
    # trimmer + LEDs + comparator IC
    o.append('<rect x="%s" y="%s" width="4.5" height="4.5" fill="#2a64c8" stroke="#0d2f66" stroke-width="0.2"/>' % (f(x1 - 6.5), f(y0 + 26.0)))
    o.append('<circle cx="%s" cy="%s" r="1.4" fill="#e8e8e8"/>' % (f(x1 - 4.25), f(y0 + 28.25)))
    o.append('<rect x="%s" y="%s" width="1.6" height="1" fill="#30d050"/>' % (f(x0 + 1.5), f(y0 + 26.5)))
    o.append('<rect x="%s" y="%s" width="1.6" height="1" fill="#d03030"/>' % (f(x0 + 1.5), f(y0 + 28.5)))
    o.append('<rect x="%s" y="%s" width="4" height="2.4" fill="#202020"/>' % (f(x0 + 4.2), f(y0 + 26.8)))
    return o


def build_mq2_header():
    silk = [(0, -1.9, 'MQ-2', 1.2, 'middle')] + [(1.7, 2.54 * i + 0.4, nm, 1.0, 'start') for i, nm in enumerate(('VCC5', 'GND', 'DO', 'AO'))]
    return header_part('MQ2_header_1x4_3f6b8d1e5a2c4097b7d3e0a9c5f14b82_1', 'MQ2_header_1x4.fzpz',
                       'MQ-2 gas module header (1x4 2.54 mm: VCC5 GND DO AO)', 'MQ2', MQ_PINS, silk,
                       'MQ-2 gas sensor module connection, 1x4 2.54 mm male header, top to bottom VCC5 (5 V, DK P5V0 via P31), GND, DO '
                       '(not connected), AO (to R7 10k only). Wired with jumper wires or plugged in.', 'MQ-2 module', pin1_top=True,
                       bb_module=(6.0, 6.0, 29.0, mq2_module_bb))


def build_v5_in():
    silk = [(-1.0, -1.7, 'J8 5V TEST', 1.0, 'start'), (1.6, 0.45, 'GND', 1.0, 'start'), (1.6, 2.54 + 0.45, '5V', 1.0, 'start')]
    return header_part('V5_IN_header_1x2_7a1d4c9e2b6f4083a5e7d0c8b3f91e26_1', 'V5_IN_header_1x2.fzpz',
                       '5 V input header (1x2 2.54 mm: 5V GND)', 'J8',
                       [('5V', '5 V rail of the MQ-2 heater (= DK P5V0 through the P31 socket): test point / fallback input'), ('GND', 'ground')],
                       silk, 'MQ-2 5 V rail test point. The rail comes from DK P5V0 through the P31 socket; only if that socket is not fitted, '
                       'wire J8 pin 1 to the DK P5V0 pin instead. Never feed an external 5 V here while the DK is powered.', 'J8 5V')


# =============================================================================================
# 4. Part instances
# =============================================================================================
class Part:
    def __init__(self, files, inst_title):
        import xml.etree.ElementTree as ET
        self.files = files
        fzp_name = [k for k in files if k.startswith('part.')][0]
        r = ET.fromstring(files[fzp_name].encode('utf-8'))
        self.module_id = r.get('moduleId')
        self.title = inst_title
        self.svgs = {}
        for v in r.find('views'):
            lay = v.find('layers')
            if lay is None:
                continue
            view, fname = lay.get('image').split('/', 1)
            self.svgs[v.tag] = Svg(files['svg.%s.%s' % (view, fname)])
        self.conn = {}
        for c in r.iter('connector'):
            d = {'name': c.get('name')}
            for v in c.find('views'):
                ps = v.findall('p')
                d[v.tag] = {'svgId': ps[0].get('svgId'), 'terminalId': ps[0].get('terminalId'),
                            'hybrid': ps[0].get('hybrid') == 'yes'}
            self.conn[c.get('id')] = d
        self.pos = {}

    def cid(self, name):
        c = [k for k, d in self.conn.items() if d['name'] == name]
        assert len(c) == 1, (self.title, name, c)
        return c[0]

    def local_in(self, view, cid):
        info = self.conn[cid][view]
        s = self.svgs[view]
        el = info['terminalId'] if (view == 'schematicView' and info['terminalId'] and s.has(info['terminalId'])) else info['svgId']
        return s.center_in(el)

    def scene(self, view, cid):
        lx, ly = self.local_in(view, cid)
        x, y = self.pos[view]
        return (x + lx * 90.0, y + ly * 90.0)

    def place_by(self, view, cid, target):
        """Set the position so that connector cid lands on scene point target."""
        lx, ly = self.local_in(view, cid)
        self.pos[view] = (target[0] - lx * 90.0, target[1] - ly * 90.0)


# =============================================================================================
# 5. Layout + connectivity (the shield netlist)
# =============================================================================================
# PCB pad positions (DK mm)
# v2.3 layout: TSL2591 upright on the top edge, top right (far from the sensor headers), sensor facing out;
# ADS1115 above S2..S5, S1..S6 along the bottom edge
TSL_X0, TSL_PIN_Y = 88.0, 17.0     # VIN pad; VIN 3Vo GND SCL SDA INT at 2.54 mm steps (flat, face up)
TSL_PADS = ['VIN', '3.3V', 'GND', 'SCL', 'SDA', 'INT']
TSL_BODY = (TSL_X0 - TSL_PAD_X0, TSL_PIN_Y - TSL_PAD_Y, TSL_X0 - TSL_PAD_X0 + TSL_W, TSL_PIN_Y - TSL_PAD_Y + TSL_H)   # x0 y0 x1 y1
X_VDD_R = 114.5                    # VDD feed (bottom) up the right edge: S5 VCC -> TSL VIN + ADS VDD
Y_VDD_T = 14.5                     # VDD line (bottom layer) above the TSL pads
# ADS1115 (face down): a vertical pad column right of the TSL2591, below it; top to bottom
# VDD GND SCL SDA ADDR ALERT A0 A1 A2 A3; the module body lies left of the column (x 93.3..110.4,
# y 26.1..54.0), clear of P0/P2 and of the hole at (106, 58.5)
ADS_X, ADS_Y0 = 108.5, 28.6
VIA_HOLE, VIA_RING = 0.4, 0.3      # mm (Fritzing default via), if one is ever needed
VIA_XY = {}                        # none: the column layout routes without crossings
S_X0, S_PITCH = 49.5, 6.35         # S1; S1..S5 at 6.35 mm steps (room for the standing pull-downs)
S_Y = {'AOUT': 55.0, 'GND': 57.54, 'VCC': 60.08}
R_DX = 3.175                       # R_k pads half way to the next header: pad 1 on the AOUT row, pad 2 on the GND row
J7_X = 21.0                        # VDD test point next to the P6 socket (fed from P6 pin 3/2 by a bottom trace)
J7_Y = {'GND': 3.0, 'VDD': 5.54}
# ---- v2.4: MQ-2 gas module (far left, far from the TSL2591, the soil headers and the ADS1115)
MQ_X, MQ_Y0 = 4.2, 33.19           # MQ-2 header column, top to bottom VCC5 GND DO AO (pitch 2.54)
MQ_BODY = (7.5, 26.0, 39.5, 48.0)  # module keep-out 32 x 22 mm (silkscreen); sensor can ~18 mm high, hot
J8_X = MQ_X                        # 5V IN header above the MQ-2 header: GND (top), 5V (bottom)
J8_Y = {'GND': 20.5, '5V': 23.04}
CL_YA, CL_YB = 52.2, 54.74         # divider cluster pad rows (standing parts, top / bottom pad)
CL_X = {'R7': 14.0, 'R8': 19.0, 'R6': 24.0, 'C1': 29.0}
X_GM = 6.4                         # MQ-2 GND link column
Y_NODE = 30.5                      # P1.06 node trace between P1 and P2
X_NODE = 47.5
X_GP1 = 48.6                       # J7/J8 GND riser into P1 pin 2 (east of the P31 socket)
X_5V = 40.8                        # 5 V riser from the P31 socket pin 1 (between the MQ-2 keep-out and the socket)


def mq_xy(i):
    return MQ_X, MQ_Y0 + 2.54 * i


def tsl_xy(name):
    return TSL_X0 + 2.54 * TSL_PADS.index(name), TSL_PIN_Y


def ads_xy(i):
    """Pad i in the part's pin order (0 VDD, 1 GND, 2 SCL, 3 SDA, 4 ADDR, 5 ALERT, 6..9 A0..A3):
    one column, VDD at the top (see mirror_ads_pcb)."""
    return ADS_X, ADS_Y0 + 2.54 * i


class Via:
    """Core Fritzing via (ViaModuleID); one connector on both copper layers."""
    def __init__(self, title, xy):
        self.title, self.xy, self.index = title, xy, None

    def scene(self, view, cid):
        return mm(*self.xy)


def s_xy(k, pin):
    return S_X0 + S_PITCH * (k - 1), S_Y[pin]


def r_xy(k, pad):
    return S_X0 + S_PITCH * (k - 1) + R_DX, S_Y['AOUT' if pad == 0 else 'GND']


# Breadboard (core "full+" breadboard2) hole centres, parsed from the core SVG (72 dpi px)
BB_ID = 'Breadboard-RSR03MB102-ModuleID'
BB_POS_IN = (0.0, 3.2)


def bb_holes():
    t = open(os.path.join(FRITZING_CORE, 'svg/core/breadboard/breadboard2.svg'), encoding='utf-8').read()
    d = {}
    for m in re.finditer(r'<g id="(pin\d+[A-Z])">(.*?)</g>', t, re.S):
        c = re.search(r'<circle[^>]*cx="([\d.]+)" cy="([\d.]+)"', m.group(2))
        d[m.group(1)] = (float(c.group(1)), float(c.group(2)))
    return d


HOLES = bb_holes()


def bb_hole(name):
    x, y = HOLES[name]
    return inch(BB_POS_IN[0] + x / 72.0, BB_POS_IN[1] + y / 72.0)


def rail_col(rail, col):
    """Nearest existing rail hole to breadboard column col."""
    cols = sorted(int(k[3:-1]) for k in HOLES if k.endswith(rail) and k.startswith('pin'))
    return 'pin%d%s' % (min(cols, key=lambda c: (abs(c - col), c)), rail)


# ---------------------------------------------------------------------------------------------
# Schematic maze router (0.1 in grid, bend penalty, crossings allowed only straight-through)
# ---------------------------------------------------------------------------------------------
class SchRouter:
    def __init__(self, bounds, blocked):
        self.x0, self.y0, self.x1, self.y1 = bounds    # grid units (0.1 in)
        self.blocked = set(blocked)                    # nodes no wire may enter
        self.owner = {}                                # node -> net
        self.dirs = defaultdict(set)                   # node -> {'h','v'} used by its owner
        self.edges = defaultdict(set)                  # net -> set of frozenset({a, b})

    def route(self, net, start_nodes, goal_nodes, escape):
        """Dijkstra from the terminal (start) to any node in goal_nodes (the net's tree)."""
        INF = 1e18
        best = {}
        pq = []
        for s in start_nodes:
            for dname, (dx, dy) in (('E', (1, 0)), ('W', (-1, 0)), ('S', (0, 1)), ('N', (0, -1))):
                if escape and dname != escape:
                    continue
                heapq.heappush(pq, (0.0, s, dname, None))
        came = {}
        goal = set(goal_nodes)
        while pq:
            cost, node, d, prev = heapq.heappop(pq)
            key = (node, d)
            if key in best:
                continue
            best[key] = cost
            came[key] = prev
            if node in goal and prev is not None:
                path = [node]
                k = key
                while came[k] is not None:
                    k = came[k]
                    path.append(k[0])
                return path[::-1]
            dx, dy = {'E': (1, 0), 'W': (-1, 0), 'S': (0, 1), 'N': (0, -1)}[d]
            for nd, (ex, ey) in (('E', (1, 0)), ('W', (-1, 0)), ('S', (0, 1)), ('N', (0, -1))):
                if (ex, ey) == (-dx, -dy):
                    continue
                if prev is None and nd != d:
                    continue
                nxt = (node[0] + ex, node[1] + ey)
                if not (self.x0 <= nxt[0] <= self.x1 and self.y0 <= nxt[1] <= self.y1):
                    continue
                axis = 'h' if ex else 'v'
                if nxt in self.blocked and nxt not in goal:
                    continue
                own = self.owner.get(nxt)
                if own is not None and own != net:
                    # crossing only straight through a node where the other net runs straight along the other axis
                    if nxt in goal or self.dirs[nxt] != ({'h', 'v'} - {axis}):
                        continue
                own_cur = self.owner.get(node)
                if own_cur is not None and own_cur != net and nd != d:
                    continue    # no bending on a crossing node
                step = 1.0 + (2.5 if nd != d else 0.0)
                if own is not None and own != net:
                    step += 1.5
                heapq.heappush(pq, (cost + step, nxt, nd, key))
        return None

    def commit(self, net, path):
        for i, n in enumerate(path):
            axes = set()
            for j in (i - 1, i + 1):
                if 0 <= j < len(path):
                    axes.add('h' if path[j][1] == n[1] else 'v')
            if self.owner.get(n, net) == net:
                self.owner[n] = net
                self.dirs[n] |= axes
            else:
                self.dirs[n] = {'h', 'v'}     # crossing node: closed for everybody else
        for a, b in zip(path, path[1:]):
            self.edges[net].add(frozenset((a, b)))


def tree_to_chains(edges):
    """Convert a set of unit grid edges into maximal straight segments split at nodes of degree != 2
    or at bends. Returns list of (p0, p1) in grid units."""
    adj = defaultdict(set)
    for e in edges:
        a, b = tuple(e)
        adj[a].add(b)
        adj[b].add(a)

    def is_break(n):
        nb = list(adj[n])
        if len(nb) != 2:
            return True
        (ax, ay), (bx, by) = nb
        return not (ax == bx == n[0] or ay == by == n[1])
    segs = []
    seen = set()
    for n in adj:
        if not is_break(n):
            continue
        for m in adj[n]:
            e = frozenset((n, m))
            if e in seen:
                continue
            path = [n, m]
            seen.add(e)
            while not is_break(path[-1]):
                nxt = [q for q in adj[path[-1]] if q != path[-2]][0]
                seen.add(frozenset((path[-1], nxt)))
                path.append(nxt)
            segs.append((path[0], path[-1]))
    return segs


# =============================================================================================
def main():
    os.makedirs(PARTS, exist_ok=True)
    DK = Part(build_dk_part(), 'DK1')
    TSL = Part(build_tsl_part(), 'TSL2591')
    ADS = Part(build_ads_part(), 'ADS1115')
    S = [Part(build_sensor_header(k), 'S%d' % k) for k in range(1, 6)]
    J7 = Part(build_vdd_in(), 'J7')
    J8 = Part(build_v5_in(), 'J8')
    MQ = Part(build_mq2_header(), 'MQ2')
    R = [Part(build_pulldown(k), 'R%d' % k) for k in range(1, 7)]       # R1..R5: S1..S5 pull-downs, R6: P1.06 node
    R7 = Part(build_r7(), 'R7')
    R8 = Part(build_r8(), 'R8')
    C1 = Part(build_c1(), 'C1')
    parts = [DK, TSL, ADS] + S + [J7, J8, MQ] + R + [R7, R8, C1]
    VIAS.update({n: Via('Via%d' % i, VIA_XY[n]) for i, n in enumerate(sorted(VIA_XY), 1)})

    T = {n: TSL.cid(n) for n in ('VIN', '3.3V', 'GND', 'SCL', 'SDA', 'INT')}
    M = {n: MQ.cid(n) for n in ('VCC5', 'GND', 'DO', 'AO')}
    A = {n: ADS.cid(n) for n in ('VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALERT', 'AIN0', 'AIN1', 'AIN2', 'AIN3')}
    D = lambda hdr, n: (DK, dk_cid(hdr, n))

    # ---------------- netlist (ground truth) ----------------
    NETS = {
        'VDD': [D('P6', 2), D('P6', 3), (J7, 'connector0'), (TSL, T['VIN']), (ADS, A['VDD'])] + [(s, 'connector0') for s in S],
        'GND': [D('P1', 19), (J7, 'connector1'), (TSL, T['GND']), (ADS, A['GND']), (ADS, A['ADDR'])] + [(s, 'connector1') for s in S]
               + [(r, 'connector1') for r in R] + [(J8, 'connector1'), (MQ, M['GND']), (R8, 'connector1'), (C1, 'connector1')],
        '5V': [D('P31', 1), (J8, 'connector0'), (MQ, M['VCC5'])],
        'MQ_AO': [(MQ, M['AO']), (R7, 'connector0')],
        'SCL': [D('P1', 14), (TSL, T['SCL']), (ADS, A['SCL'])],
        'SDA': [D('P1', 15), (TSL, T['SDA']), (ADS, A['SDA'])],
        'P1.13_S1': [D('P1', 16), (S[0], 'connector2'), (R[0], 'connector0')],
        'P1.06_MQ2': [D('P1', 9), (R7, 'connector1'), (R8, 'connector0'), (R[5], 'connector0'), (C1, 'connector0')],
        'A0_S2': [(ADS, A['AIN0']), (S[1], 'connector2'), (R[1], 'connector0')],
        'A1_S3': [(ADS, A['AIN1']), (S[2], 'connector2'), (R[2], 'connector0')],
        'A2_S4': [(ADS, A['AIN2']), (S[3], 'connector2'), (R[3], 'connector0')],
        'A3_S5': [(ADS, A['AIN3']), (S[4], 'connector2'), (R[4], 'connector0')],
    }

    # ---------------- PCB placement ----------------
    DK.pos['pcbView'] = mm(BOARD_X0, BOARD_Y0)
    TSL.place_by('pcbView', T['VIN'], mm(*tsl_xy('VIN')))   # flat: body north of the pad row
    ADS.place_by('pcbView', A['VDD'], mm(*ads_xy(0)))
    for k, s in enumerate(S, 1):
        s.place_by('pcbView', 'connector0', mm(*s_xy(k, 'VCC')))
    J7.place_by('pcbView', 'connector0', mm(J7_X, J7_Y['VDD']))
    J8.place_by('pcbView', 'connector0', mm(J8_X, J8_Y['5V']))
    MQ.place_by('pcbView', 'connector0', mm(*mq_xy(0)))
    for k, r in enumerate(R[:5], 1):
        r.place_by('pcbView', 'connector0', mm(*r_xy(k, 0)))
    R[5].place_by('pcbView', 'connector0', mm(CL_X['R6'], CL_YA))
    R7.place_by('pcbView', 'connector1', mm(CL_X['R7'], CL_YA))       # node on the top pad, AO on the bottom pad
    R8.place_by('pcbView', 'connector0', mm(CL_X['R8'], CL_YA))
    C1.place_by('pcbView', 'connector0', mm(CL_X['C1'], CL_YA))

    # ---------------- PCB traces (DK mm) ----------------
    TOP, BOT = 'copper1trace', 'copper0trace'
    SIG, PWR = 0.3 / 0.0254, 0.6 / 0.0254   # mils
    P1 = lambda n: hdr_pin_xy('P1', n)
    tx = lambda n: tsl_xy(n)[0]
    ax = lambda i: ads_xy(i)[0]
    sx = lambda k: s_xy(k, 'AOUT')[0]
    yS = S_Y
    SA = lambda k: (S[k - 1], 'connector2')
    SG = lambda k: (S[k - 1], 'connector1')
    SV = lambda k: (S[k - 1], 'connector0')
    RA = lambda k: (R[k - 1], 'connector0')
    RG = lambda k: (R[k - 1], 'connector1')
    yA, yG, yV = S_Y['AOUT'], S_Y['GND'], S_Y['VCC']
    AX = ADS_X                    # ADS pad column (face down, VDD at the top, A3 at the bottom)
    ay = lambda i: ads_xy(i)[1]
    X_GR = AX + 2.5               # ADS GND/ADDR strap column (top), right of the pads
    X_VR = AX + 2.0               # ADS VDD feed column (bottom), right of the pads
    Y_GL = 53.5                   # GND link (top) from the ADS strap to the x=88 GND riser
    Y_GT = 12.0                   # TSL GND (top layer) runs along y = 12 to the strap column
    Y_SCL = 19.5                  # TSL SCL (top) runs left along y = 19.5 to P1.11
    MQP = lambda i: mq_xy(i)
    RA7, RB7 = (R7, 'connector1'), (R7, 'connector0')     # R7 node pad / AO pad
    routes = [
        # net, layer, width, points, start ref, end ref
        # SCL (top): TSL SCL down to y=21 and left above the P1 even row into P1.11; on down + right to ADS SCL
        ('SCL', TOP, SIG, [tsl_xy('SCL'), (tx('SCL'), Y_SCL), (P1(14)[0], Y_SCL)], (TSL, T['SCL']), None),
        ('SCL', TOP, SIG, [(P1(14)[0], Y_SCL), P1(14)], None, D('P1', 14)),
        ('SCL', TOP, SIG, [(tx('SCL'), Y_SCL), (tx('SCL'), ay(2)), ads_xy(2)], None, (ADS, A['SCL'])),
        # SDA (bottom): TSL SDA down to y=31.5 (between P1 and P2), left and up into P1.12; ADS SDA joins at the corner
        ('SDA', BOT, SIG, [tsl_xy('SDA'), (tx('SDA'), 31.5), (P1(15)[0], 31.5)], (TSL, T['SDA']), None),
        ('SDA', BOT, SIG, [(P1(15)[0], 31.5), P1(15)], None, D('P1', 15)),
        ('SDA', BOT, SIG, [(tx('SDA'), 31.5), (tx('SDA'), ay(3)), ads_xy(3)], None, (ADS, A['SDA'])),
        # S1 AOUT -> P1.13 (bottom): up the left side of P2/P1, into the P1 even row from above
        ('P1.13', BOT, SIG, [s_xy(1, 'AOUT'), (sx(1), 21.6), (P1(16)[0], 21.6), P1(16)], SA(1), D('P1', 16)),
    ] + [
        # ADS A0..A3 -> S2..S5 AOUT (bottom): straight left from each pad, then down to the sensor header.
        ('A%d' % c, BOT, SIG, [ads_xy(6 + c), (sx(2 + c), ay(6 + c)), s_xy(2 + c, 'AOUT')], (ADS, A['AIN%d' % c]), SA(2 + c))
        for c in range(4)
    ] + [
        # S_k AOUT -> R_k pad 1 (1 MOhm pull-down; pad 2 sits on the GND row)
        ('AOUT%d' % k, TOP, SIG, [s_xy(k, 'AOUT'), r_xy(k, 0)], SA(k), RA(k)) for k in range(1, 6)
    ]
    # GND row (top): S1 GND, R1, S2 GND, R2, ... S5 GND, R5, then up the right side (x=88) to P1 pin 19
    gnd_nodes = []
    for k in range(1, 6):
        gnd_nodes += [(s_xy(k, 'GND'), SG(k)), (r_xy(k, 1), RG(k))]
    for a_, b_ in zip(gnd_nodes, gnd_nodes[1:]):
        routes.append(('GND', TOP, PWR, [a_[0], b_[0]], a_[1], b_[1]))
    routes += [
        ('GND', TOP, PWR, [r_xy(5, 1), (88.0, yG), (88.0, Y_GL)], RG(5), None),
        ('GND', TOP, PWR, [(88.0, Y_GL), (88.0, P1(19)[1])], None, None),
        ('GND', TOP, PWR, [(88.0, P1(19)[1]), P1(19)], None, D('P1', 19)),
        # J7 GND -> down the left side -> along the P1 even row into P1 pin 2 (DK GND; the DK joins it to pin 19);
        # the J8 / MQ-2 GND link joins at (23.5, 20.5)
        ('GND', TOP, PWR, [(J7_X, J7_Y['GND']), (23.5, J7_Y['GND']), (23.5, J8_Y['GND'])], (J7, 'connector1'), None),
        # (review 2026-12-20: along y=20.5 and down x=48.6, clear of the new P31 socket pads at y 24.1 / 26.6)
        ('GND', TOP, PWR, [(23.5, J8_Y['GND']), (X_GP1, J8_Y['GND']), (X_GP1, P1(2)[1]), P1(2)], None, D('P1', 2)),
        # ADS GND and ADDR (address 0x48) -> strap right of the pads -> down -> left to the x=88 riser
        ('GND', TOP, PWR, [ads_xy(1), (X_GR, ay(1)), (X_GR, ay(4))], (ADS, A['GND']), None),
        # TSL GND (top): up to y=13.5, right to the strap column, down into the ADS GND strap
        ('GND', TOP, PWR, [tsl_xy('GND'), (tx('GND'), Y_GT), (X_GR, Y_GT), (X_GR, ay(1))], (TSL, T['GND']), None),
        ('GND', TOP, PWR, [ads_xy(4), (X_GR, ay(4))], (ADS, A['ADDR']), None),
        ('GND', TOP, PWR, [(X_GR, ay(4)), (X_GR, Y_GL), (88.0, Y_GL)], None, None),
        # J8 GND -> right to the link column, and on along y=20.5 into the J7 GND trace; MQ-2 GND joins the link column
        ('GND', TOP, PWR, [(J8_X, J8_Y['GND']), (X_GM, J8_Y['GND'])], (J8, 'connector1'), None),
        ('GND', TOP, PWR, [(X_GM, J8_Y['GND']), (23.5, J8_Y['GND'])], None, None),
        ('GND', TOP, PWR, [MQP(1), (X_GM, MQP(1)[1]), (X_GM, J8_Y['GND'])], (MQ, M['GND']), None),
        # VDD (bottom): J7 -> y=8.9 -> left edge (x=2) -> bottom edge -> S VCC row (S1..S5); S5 VCC -> along the bottom edge ->
        # up the right edge -> y=16 -> TSL VIN, and down to the ADS VDD (no trace crosses under the TSL SDA/SCL/GND)
        # DK VDD from the P6 socket (bottom): pin 2 -> pin 3 (the bridge that replaces the DK jumper) -> down -> west to J7
        ('VDD', BOT, PWR, [P6_PIN[2], P6_PIN[3]], D('P6', 2), D('P6', 3)),
        ('VDD', BOT, PWR, [P6_PIN[3], (P6_PIN[3][0], J7_Y['VDD']), (J7_X, J7_Y['VDD'])], D('P6', 3), (J7, 'connector0')),
        ('VDD', BOT, PWR, [(J7_X, J7_Y['VDD']), (J7_X, 8.9), (2.0, 8.9), (2.0, 62.5), (sx(1), 62.5), s_xy(1, 'VCC')], (J7, 'connector0'), SV(1)),
        ('VDD', BOT, PWR, [s_xy(5, 'VCC'), (sx(5), 62.5), (X_VDD_R, 62.5), (X_VDD_R, Y_VDD_T), (X_VR, Y_VDD_T)], SV(5), None),
        ('VDD', BOT, PWR, [(X_VR, Y_VDD_T), (tx('VIN'), Y_VDD_T), tsl_xy('VIN')], None, (TSL, T['VIN'])),
        ('VDD', BOT, PWR, [(X_VR, Y_VDD_T), (X_VR, ay(0)), ads_xy(0)], None, (ADS, A['VDD'])),
    ] + [
        ('VDD', BOT, PWR, [s_xy(k, 'VCC'), s_xy(k + 1, 'VCC')], SV(k), SV(k + 1)) for k in range(1, 5)
    ] + [
        # ---- MQ-2 (top layer): 5 V from J8 to VCC5 (0.6 mm: heater 150 mA)
        ('5V', TOP, PWR, [(J8_X, J8_Y['5V']), MQP(0)], (J8, 'connector0'), (MQ, M['VCC5'])),
        # 5 V from the P31 socket pin 1 (DK P5V0) to J8 (bottom layer: west, north past the P31 pin 2 pad, west along y=23.04)
        ('5V', BOT, PWR, [P31_PIN[1], (X_5V, P31_PIN[1][1]), (X_5V, J8_Y['5V']), (J8_X, J8_Y['5V'])], D('P31', 1), (J8, 'connector0')),
        # AO -> down the left side -> along y=54.74 into R7 (bottom pad)
        ('MQ_AO', TOP, SIG, [MQP(3), (MQ_X, CL_YB), (CL_X['R7'], CL_YB)], (MQ, M['AO']), RB7),
        # P1.06 node (top): R7 - R8 - R6 - C1 along y=52.2, then to P1 pin 9 via x=47.5 and y=30.5
        ('P1.06', TOP, SIG, [(CL_X['R7'], CL_YA), (CL_X['R8'], CL_YA)], RA7, (R8, 'connector0')),
        ('P1.06', TOP, SIG, [(CL_X['R8'], CL_YA), (CL_X['R6'], CL_YA)], (R8, 'connector0'), (R[5], 'connector0')),
        ('P1.06', TOP, SIG, [(CL_X['R6'], CL_YA), (CL_X['C1'], CL_YA)], (R[5], 'connector0'), (C1, 'connector0')),
        ('P1.06', TOP, SIG, [(CL_X['C1'], CL_YA), (X_NODE, CL_YA), (X_NODE, Y_NODE), (P1(9)[0], Y_NODE), P1(9)], (C1, 'connector0'), D('P1', 9)),
        # cluster GND (top): R8 - R6 - C1 along y=54.74, then east and down into the S1 GND pad
        ('GND', TOP, PWR, [(CL_X['R8'], CL_YB), (CL_X['R6'], CL_YB)], (R8, 'connector1'), (R[5], 'connector1')),
        ('GND', TOP, PWR, [(CL_X['R6'], CL_YB), (CL_X['C1'], CL_YB)], (R[5], 'connector1'), (C1, 'connector1')),
        ('GND', TOP, PWR, [(CL_X['C1'], CL_YB), (47.6, CL_YB), (47.6, yG), s_xy(1, 'GND')], (C1, 'connector1'), SG(1)),
    ]
    pcb_wires = [{'pts': [mm(*p) for p in pts], 'start': s, 'end': e, 'layer': layer, 'mils': w, 'net': net}
                 for net, layer, w, pts, s, e in routes]

    # ---------------- Breadboard ----------------
    DK.pos['breadboardView'] = inch(0.6, 0.0)
    bbx = lambda c, r: bb_hole('pin%d%s' % (c, r))
    plugs = []

    def plug_row(part, cids, col0, row='E'):
        part.place_by('breadboardView', cids[0], bbx(col0, row))
        for i, c in enumerate(cids):
            plugs.append((part, c, 'pin%d%s' % (col0 + i, row)))
    plug_row(J7, ['connector0', 'connector1'], 2)
    plug_row(TSL, [T[n] for n in ('VIN', '3.3V', 'GND', 'SCL', 'SDA', 'INT')], 8)
    plug_row(ADS, [A[n] for n in ('VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALERT', 'AIN0', 'AIN1', 'AIN2', 'AIN3')], 20)
    S_COL = [33 + 4 * k for k in range(5)]
    for k, s in enumerate(S):
        plug_row(s, ['connector0', 'connector1', 'connector2'], S_COL[k])
    for k, r in enumerate(R[:5]):   # pull-down across the S GND (left leg) and AOUT (right leg) strips
        plug_row(r, ['connector1', 'connector0'], S_COL[k] + 1, 'B')
    # MQ-2: header on strips 53..56 (VCC5 GND DO AO). Flat parts, one row each: R8 / R6 / C1 from GND strip 54 to the node strip 59
    # (= P1.06), R7 from the AO strip 56 to the node strip 59.
    plug_row(MQ, [M[n] for n in ('VCC5', 'GND', 'DO', 'AO')], 53)
    for part, row in ((R8, 'C'), (R[5], 'B'), (C1, 'A')):
        part.place_by('breadboardView', 'connector1', bbx(54, row))
        plugs += [(part, 'connector1', 'pin54%s' % row), (part, 'connector0', 'pin59%s' % row)]
    R7.place_by('breadboardView', 'connector0', bbx(56, 'D'))
    plugs += [(R7, 'connector0', 'pin56D'), (R7, 'connector1', 'pin59D')]
    plug_row(J8, ['connector0', 'connector1'], 61)             # 5V IN on strips 61 (5V) / 62 (GND)
    col_of = {(p.title, c): int(h[3:-1]) for p, c, h in plugs}
    C = lambda part, cid: col_of[(part.title, cid)]
    RED, BLK, YEL, BLU, GRN, ORG, PUR = '#cc1414', '#404040', '#ffe24d', '#418dd9', '#47cc79', '#ef6100', '#b673e6'
    bb_wires = []

    def bbw(pts, start, end, color, label):
        bb_wires.append({'pts': pts, 'start': start, 'end': end, 'color': color, 'label': label})

    def to_rail(part, cid, rail, color, row='A'):
        c = C(part, cid)
        h = rail_col(rail, c)
        bbw([bbx(c, row), bb_hole(h)], ('BB', 'pin%d%s' % (c, row)), ('BB', h), color, '%s %s' % (part.title, part.conn[cid]['name']))
    # rails: X (inner, y=136.8) = GND, W (outer, y=144) = VDD
    for part, cid in [(J7, 'connector0'), (TSL, T['VIN']), (ADS, A['VDD'])] + [(s, 'connector0') for s in S]:
        to_rail(part, cid, 'W', RED)
    for part, cid in [(J7, 'connector1'), (TSL, T['GND']), (ADS, A['GND']), (ADS, A['ADDR'])] + [(s, 'connector1') for s in S] \
            + [(J8, 'connector1')]:
        to_rail(part, cid, 'X', BLK)
    to_rail(MQ, M['GND'], 'X', BLK, 'D')          # GND strip 54: MQ-2 GND, R8, R6, C1
    # DK GND (P1 pin 19) -> GND rail, DK VDD (P6 pin 2) -> J7 pin 1
    gh = rail_col('X', 58)
    bbw([DK.scene('breadboardView', dk_cid('P1', 19)), bb_hole(gh)], D('P1', 19), ('BB', gh), BLK, 'DK GND P1-19')
    bbw([DK.scene('breadboardView', dk_cid('P6', 2)), bbx(C(J7, 'connector0'), 'D')], D('P6', 2),
        ('BB', 'pin%dD' % C(J7, 'connector0')), RED, 'DK VDD (P6 pin 2) -> J7 VDD (P6 socket on the PCB)')
    p3, p2 = DK.scene('breadboardView', dk_cid('P6', 3)), DK.scene('breadboardView', dk_cid('P6', 2))
    yb = p3[1] - 0.06 * 90
    bbw([p3, (p3[0], yb), (p2[0], yb), p2], D('P6', 3), D('P6', 2), RED, 'P6 pin 3 -> pin 2: bridged on the shield (DK jumper removed)')
    # I2C: DK -> TSL strips, TSL strips -> ADS strips
    for nm, hdr_n, color, r_dk, r_link in (('SCL', 14, YEL, 'D', 'C'), ('SDA', 15, BLU, 'D', 'B')):
        ct, ca = C(TSL, T[nm]), C(ADS, A[nm])
        bbw([DK.scene('breadboardView', dk_cid('P1', hdr_n)), bbx(ct, r_dk)], D('P1', hdr_n), ('BB', 'pin%d%s' % (ct, r_dk)), color, 'DK P1.%d -> TSL %s' % (hdr_n - 3, nm))
        ylane = bbx(1, 'A')[1] + (0.25 if nm == 'SCL' else 0.35) * 90
        p0, p1 = bbx(ct, r_link), bbx(ca, r_link)
        bbw([p0, (p0[0], ylane), (p1[0], ylane), p1], ('BB', 'pin%d%s' % (ct, r_link)), ('BB', 'pin%d%s' % (ca, r_link)), color, 'TSL %s -> ADS %s' % (nm, nm))
    # analog: S2..S5 AOUT -> A0..A3 (lanes below the breadboard), S1 -> P1.13, S6 -> P1.06
    for k in range(4):
        cs, ca = C(S[k + 1], 'connector2'), C(ADS, A['AIN%d' % k])
        ylane = bbx(1, 'A')[1] + (0.55 + 0.1 * k) * 90
        p0, p1 = bbx(cs, 'D'), bbx(ca, 'D')
        bbw([p0, (p0[0], ylane), (p1[0], ylane), p1], ('BB', 'pin%dD' % cs), ('BB', 'pin%dD' % ca), GRN, 'S%d AOUT -> ADS A%d' % (k + 2, k))
    for s, hdr_n, color in ((S[0], 16, ORG),):
        cs = C(s, 'connector2')
        bbw([DK.scene('breadboardView', dk_cid('P1', hdr_n)), bbx(cs, 'D')], D('P1', hdr_n), ('BB', 'pin%dD' % cs), color,
            'DK P1.%02d -> %s AOUT' % (hdr_n - 3, s.title))

    # MQ-2: J8 5V strip 61 -> VCC5 strip 53 (jumper), DK P5V0 -> J8, DK P1.06 -> node strip 59
    WHT = '#ff8fb1'
    yl = bbx(1, 'A')[1]
    p0, p1 = bbx(61, 'A'), bbx(53, 'A')
    bbw([p0, (p0[0], yl + 1.05 * 90), (p1[0], yl + 1.05 * 90), p1], ('BB', 'pin61A'), ('BB', 'pin53A'), WHT, 'J8 5V -> MQ-2 VCC5')
    bbw([DK.scene('breadboardView', dk_cid('P31', 1)), bbx(61, 'D')], D('P31', 1), ('BB', 'pin61D'), WHT, 'DK P5V0 (P31 pin 1) -> J8 5V (P31 socket on the PCB)')
    bbw([DK.scene('breadboardView', dk_cid('P1', 9)), bbx(59, 'E')], D('P1', 9), ('BB', 'pin59E'), PUR, 'DK P1.06 -> divider node')

    # ---------------- Schematic ----------------
    DK.pos['schematicView'] = inch(0, 0)
    place_sch = {TSL: (4.0, 0.3), ADS: (4.0, 1.9), J7: (4.0, 4.3), J8: (4.0, 5.4), MQ: (7.4, 4.9),
                 R[5]: (5.8, 5.0), R7: (5.8, 6.3), R8: (5.8, 7.6), C1: (5.8, 8.9)}
    for k, s in enumerate(S):
        place_sch[s] = (7.0, 0.2 + 0.9 * k)
        place_sch[R[k]] = (5.8, 0.6 + 0.9 * k)
    for p, xy in place_sch.items():
        p.pos['schematicView'] = inch(*xy)
    G = lambda pt: (int(round(pt[0] / 9.0)), int(round(pt[1] / 9.0)))     # scene px -> 0.1 in grid
    blocked = set()
    escape_of = {}
    for p in parts:
        s = p.svgs['schematicView']
        x0, y0 = G(p.pos['schematicView'])
        x1, y1 = G((p.pos['schematicView'][0] + s.w_in * 90, p.pos['schematicView'][1] + s.h_in * 90))
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                blocked.add((gx, gy))
        for cid in p.conn:
            gx, gy = G(p.scene('schematicView', cid))
            escape_of[(p.title, cid)] = 'W' if gx <= x0 else 'E' if gx >= x1 else 'N' if gy <= y0 else 'S'
    router = SchRouter((-6, -6, 110, 130), blocked)
    term_nodes = {}
    for net, members in NETS.items():
        for p, cid in members:
            term_nodes[(p.title, cid)] = G(p.scene('schematicView', cid))
    order = ['SCL', 'SDA', 'P1.13_S1', 'A0_S2', 'A1_S3', 'A2_S4', 'A3_S5', 'GND', 'VDD', 'P1.06_MQ2', 'MQ_AO', '5V']
    sch_segments = {}
    for net in order:
        members = NETS[net]
        tree = {term_nodes[(members[0][0].title, members[0][1])]}
        for p, cid in members[1:]:
            t0 = term_nodes[(p.title, cid)]
            path = router.route(net, [t0], tree, escape_of[(p.title, cid)])
            if path is None:
                raise SystemExit('schematic: cannot route %s to %s.%s from %s esc %s; tree size %d' % (net, p.title, cid, t0, escape_of[(p.title, cid)], len(tree)))
            router.commit(net, path)
            tree |= set(path)
        sch_segments[net] = tree_to_chains(router.edges[net])
    # wire records: each segment one wire; connections resolved by coincidence in write_fz
    sch_wires = []
    term_at = {}
    for (title, cid), node in term_nodes.items():
        term_at.setdefault(node, []).append((title, cid))
    by_title = {p.title: p for p in parts}
    for net, segs in sch_segments.items():
        for a, b in segs:
            sch_wires.append({'pts': [inch(a[0] / 10, a[1] / 10), inch(b[0] / 10, b[1] / 10)], 'net': net,
                              'start': [(by_title[t], c) for t, c in term_at.get(a, []) if (by_title[t], c) in NETS[net]],
                              'end': [(by_title[t], c) for t, c in term_at.get(b, []) if (by_title[t], c) in NETS[net]]})

    # ---------------- sanity: wire ends on the connectors they claim ----------------
    def check_end(view, pt, ref):
        if ref is None or ref[0] == 'BB':
            return
        p = ref[0].scene(view, ref[1])
        if abs(p[0] - pt[0]) > 0.01 or abs(p[1] - pt[1]) > 0.01:
            raise SystemExit('%s: wire end %s does not match %s.%s at %s' % (view, pt, ref[0].title, ref[1], p))
    for w in pcb_wires:
        check_end('pcbView', w['pts'][0], w['start'])
        check_end('pcbView', w['pts'][-1], w['end'])
    for w in bb_wires:
        check_end('breadboardView', w['pts'][0], w['start'])
        check_end('breadboardView', w['pts'][-1], w['end'])
    for w in sch_wires:
        for r in w['start']:
            check_end('schematicView', w['pts'][0], r)
        for r in w['end']:
            check_end('schematicView', w['pts'][-1], r)
    for part, cid, hole in plugs:
        check_end('breadboardView', bb_hole(hole), (part, cid))

    fz = write_fz(parts, plugs, bb_wires, pcb_wires, sch_wires)
    with zipfile.ZipFile(FZZ, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(SKETCH + '.fz', fz)
        for p in parts:
            for k, v in p.files.items():
                z.writestr(k, v)
    print('wrote', FZZ)
    print('parts:', ', '.join(sorted(os.listdir(PARTS))))


# =============================================================================================
# 6. .fz writer
# =============================================================================================
VIAS = {}


def write_fz(parts, plugs, bb_wires, pcb_wires, sch_wires):
    idx = [1000]

    def new_index():
        idx[0] += 1
        return idx[0]
    for p in parts:
        p.index = new_index()
    for v in VIAS.values():
        v.index = new_index()
    BB_INDEX = new_index()
    BOARD_INDEX = new_index()
    links = defaultdict(list)

    def link(a, alayer, b, blayer):
        if (b[0], b[1], blayer) in links[(a[0], a[1], alayer)]:
            return
        links[(a[0], a[1], alayer)].append((b[0], b[1], blayer))
        links[(b[0], b[1], blayer)].append((a[0], a[1], alayer))
    for part, cid, hole in plugs:
        link((part.index, cid), 'breadboard', (BB_INDEX, hole), 'breadboardbreadboard')
    wires = []

    def ref_index(r):
        return BB_INDEX if r[0] == 'BB' else r[0].index

    def add_chain(view, layer, flags, pts, color, mils, starts, ends, part_layer, title):
        chain = []
        for i in range(len(pts) - 1):
            chain.append({'index': new_index(), 'view': view, 'layer': layer, 'flags': flags, 'p0': pts[i],
                          'p1': pts[i + 1], 'color': color, 'mils': mils, 'title': title})
        for a, b in zip(chain, chain[1:]):
            link((a['index'], 'connector1'), layer, (b['index'], 'connector0'), layer)
        for r in starts:
            pl = 'breadboardbreadboard' if r[0] == 'BB' else part_layer
            link((chain[0]['index'], 'connector0'), layer, (ref_index(r), r[1]), pl)
        for r in ends:
            pl = 'breadboardbreadboard' if r[0] == 'BB' else part_layer
            link((chain[-1]['index'], 'connector1'), layer, (ref_index(r), r[1]), pl)
        wires.extend(chain)
        return chain

    for w in bb_wires:
        add_chain('breadboardView', 'breadboardWire', 64, w['pts'], w['color'], 22.2222, [w['start']], [w['end']],
                  'breadboard', 'Wire ' + w['label'])
    for w in pcb_wires:
        part_layer = 'copper1' if w['layer'] == 'copper1trace' else 'copper0'
        color = '#f2c600' if w['layer'] == 'copper1trace' else '#f28a00'
        add_chain('pcbView', w['layer'], 4, w['pts'], color, w['mils'], [w['start']] if w['start'] else [],
                  [w['end']] if w['end'] else [], part_layer, 'Trace ' + w['net'])
    for w in sch_wires:
        add_chain('schematicView', 'schematicTrace', 128, w['pts'], '#404040', 9.7222, w['start'], w['end'],
                  'schematic', 'Wire ' + w['net'])
    # wire-to-wire joints: chain ends that coincide with another wire's end in the same view/layer
    ends = defaultdict(list)
    for w in wires:
        for key, pt in (('connector0', w['p0']), ('connector1', w['p1'])):
            ends[(w['view'], w['layer'], round(pt[0], 3), round(pt[1], 3))].append((w['index'], key))
    for k, lst in ends.items():
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                link(lst[i], k[1], lst[j], k[1])

    def connectors_xml(index, view_layers, ind):
        rows = []
        for (_, cid, layer) in sorted(k for k in links if k[0] == index and k[2] in view_layers):
            rows.append(ind + '<connector connectorId="%s" layer="%s">' % (cid, layer))
            rows.append(ind + ' <geometry x="0" y="0"/>')
            rows.append(ind + ' <connects>')
            for (oi, oc, ol) in links[(index, cid, layer)]:
                rows.append(ind + '  <connect connectorId="%s" modelIndex="%d" layer="%s"/>' % (oc, oi, ol))
            rows.append(ind + ' </connects>')
            rows.append(ind + '</connector>')
        if not rows:
            return ''
        return '\n'.join([ind[:-1] + '<connectors>'] + rows + [ind[:-1] + '</connectors>'])

    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<module fritzingVersion="0.9.3b.04.19.5c895d327c44a3114e5fcc9d8260daf0cbb52806" icon=".png">',
         ' <boards>',
         '  <board moduleId="TwoLayerRectanglePCBModuleID" title="Rectangular PCB - Resizable" instance="PCB1" width="%scm" height="%scm"/>'
         % (f(BOARD_W / 10), f(BOARD_H / 10)),
         ' </boards>', ' <views>',
         '  <view name="breadboardView" backgroundColor="#ffffff" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>',
         '  <view name="schematicView" backgroundColor="#ffffff" gridSize="0.1in" showGrid="1" alignToGrid="1" viewFromBelow="0"/>',
         '  <view name="pcbView" backgroundColor="#333333" gridSize="0.05in" showGrid="1" alignToGrid="0" viewFromBelow="0" '
         'autorouteTraceWidth="24" autorouteViaHoleSize="0.4mm" autorouteViaRingThickness="0.3mm" DRC_Keepout="0.01in" GPG_Keepout=""/>',
         ' </views>', ' <instances>']
    bx, by = mm(BOARD_X0, BOARD_Y0)
    o += ['  <instance moduleIdRef="TwoLayerRectanglePCBModuleID" modelIndex="%d" path=":/resources/parts/core/rectangle_pcb_two_layers.fzp">' % BOARD_INDEX,
          '   <property name="layers" value="2"/>', '   <property name="width" value="%s"/>' % f(BOARD_W),
          '   <property name="height" value="%s"/>' % f(BOARD_H), '   <title>PCB1</title>', '   <views>',
          '    <pcbView layer="board"><geometry z="1.5" x="%s" y="%s"/></pcbView>' % (f(bx), f(by)),
          '   </views>', '  </instance>']
    # mounting holes (core Hole part; its SVG is the hole plus 2 px (at 90 dpi) of margin on each side)
    off = HOLE_D / 2 + 25.4 * 2 / 90.0
    for i, (hx, hy) in enumerate(MOUNT_HOLES, 1):
        hx0, hy0 = mm(hx - off, hy - off)
        o += ['  <instance moduleIdRef="HoleModuleID" modelIndex="%d" path=":/resources/parts/core/hole.fzp">' % new_index(),
              '   <property name="hole size" value="%smm,0.0mm"/>' % f(HOLE_D), '   <title>H%d</title>' % i, '   <views>',
              '    <pcbView layer="copper0"><geometry z="5.6" x="%s" y="%s"/></pcbView>' % (f(hx0), f(hy0)),
              '   </views>', '  </instance>']
    # vias (core Via part; like the Hole, its SVG has 2 px (at 90 dpi) of margin around the ring)
    off = VIA_HOLE / 2 + VIA_RING + 25.4 * 2 / 90.0
    for v in sorted(VIAS.values(), key=lambda v: v.title):
        vx0, vy0 = mm(v.xy[0] - off, v.xy[1] - off)
        o += ['  <instance moduleIdRef="ViaModuleID" modelIndex="%d" path=":/resources/parts/core/via.fzp">' % v.index,
              '   <property name="hole size" value="%smm,%smm"/>' % (f(VIA_HOLE), f(VIA_RING)), '   <title>%s</title>' % v.title,
              '   <views>', '    <pcbView layer="copper0">', '     <geometry z="5.7" x="%s" y="%s"/>' % (f(vx0), f(vy0)),
              connectors_xml(v.index, ['copper0', 'copper1'], '      '), '    </pcbView>', '   </views>', '  </instance>']
    bbx_, bby_ = inch(*BB_POS_IN)
    o += ['  <instance moduleIdRef="%s" modelIndex="%d" path="D:/Softwares/fritzing.0.9.3b.64.pc/fritzing-parts/core/breadboard2.fzp">' % (BB_ID, BB_INDEX),
          '   <title>Breadboard1</title>', '   <views>', '    <breadboardView layer="breadboardbreadboard">',
          '     <geometry z="1.5" x="%s" y="%s"/>' % (f(bbx_), f(bby_)),
          connectors_xml(BB_INDEX, ['breadboardbreadboard'], '      '),
          '    </breadboardView>', '   </views>', '  </instance>']
    for p in parts:
        o.append('  <instance moduleIdRef="%s" modelIndex="%d" path="%s/%s.fzp">' % (p.module_id, p.index, USERPARTS, p.module_id))
        o.append('   <title>%s</title>' % escape(p.title))
        o.append('   <views>')
        x, y = p.pos['breadboardView']
        o += ['    <breadboardView layer="breadboard">', '     <geometry z="2.5" x="%s" y="%s"/>' % (f(x), f(y)),
              connectors_xml(p.index, ['breadboard'], '      '), '    </breadboardView>']
        x, y = p.pos['pcbView']
        o += ['    <pcbView layer="copper0">', '     <geometry z="5.5" x="%s" y="%s"/>' % (f(x), f(y)),
              connectors_xml(p.index, ['copper0', 'copper1'], '      '), '    </pcbView>']
        x, y = p.pos['schematicView']
        o += ['    <schematicView layer="schematic">', '     <geometry z="2.5" x="%s" y="%s"/>' % (f(x), f(y)),
              connectors_xml(p.index, ['schematic'], '      '), '    </schematicView>']
        o += ['   </views>', '  </instance>']
    zc = {'breadboardWire': 3.5, 'copper0trace': 6.5, 'copper1trace': 9.5, 'schematicTrace': 5.5}
    for w in wires:
        x0, y0 = w['p0']
        x1, y1 = w['p1']
        zc[w['layer']] += 0.00001
        extra = ' bottom="true"' if w['layer'] == 'copper0trace' else ''
        o += ['  <instance moduleIdRef="WireModuleID" modelIndex="%d" path=":/resources/parts/core/wire.fzp">' % w['index'],
              '   <title>%s</title>' % escape(w['title']), '   <views>',
              '    <%s layer="%s"%s>' % (w['view'], w['layer'], extra),
              '     <geometry z="%.5f" x="%s" y="%s" x1="0" y1="0" x2="%s" y2="%s" wireFlags="%d"/>'
              % (zc[w['layer']], f(x0), f(y0), f(x1 - x0), f(y1 - y0), w['flags']),
              '     <wireExtras mils="%s" color="%s" opacity="1" banded="0"/>' % (f(w['mils']), w['color']),
              connectors_xml(w['index'], [w['layer']], '      '),
              '    </%s>' % w['view'], '   </views>', '  </instance>']
    o += [' </instances>', '</module>', '']
    return '\n'.join(line for line in o if line != '')


if __name__ == '__main__':
    main()
