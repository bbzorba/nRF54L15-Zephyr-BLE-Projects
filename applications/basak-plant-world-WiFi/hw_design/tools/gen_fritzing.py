#!/usr/bin/env python3
"""Generate the nRF54L15 DK sensor shield: Fritzing parts and the .fzz sketch.

Outputs (relative to hw_design/):
  parts/nRF54L15_DK_PCA10156.fzpz              DK part (drawn here; P0/P1/P2 headers, VDD pin)
  parts/Adafruit_TSL2591_header_only.fzpz      derived from Adafruit's TSL2591 part (header pads only, upright footprint)
  parts/Adafruit_ADS1115_16Bit_I2C_ADC.fzpz    Adafruit's ADS1115 part (breadboard art wrapped in a layer group)
  parts/Sensor_header_1x3_S1..S6.fzpz          1x3 2.54 mm headers VCC/GND/AOUT
  parts/VDD_IN_header_1x2.fzpz                 J7, wire input from the DK VDD pin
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
VDD_PIN = (28.6, 3.1)                 # DK VDD pin used by the TSL2591 today (Nordic: P6 pin 2); approx.
P6_X = (31.1, 28.6, 26.1)             # P6 pins 1 (GND), 2 (VDD), 3 (IDD side), approx.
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
    'P2.04': 'external flash IO1', 'P2.05': 'external flash CS', 'P2.06': 'trace CLK (shield v4: nRF -> ESP-01S RST, open-drain, active low)', 'P2.07': 'trace D0, LED 2',
    'P2.08': 'trace D1 (shield v4: nRF TX -> ESP-01S RXD)', 'P2.09': 'trace D2, LED 0',
    'P2.10': 'trace D3 (shield v4: nRF RX <- ESP-01S TXD via 1 k)',
}


def dk_pins():
    """(cid, header, n, name) for the 60 header pins + the VDD pin."""
    out = []
    for h_i, hdr in enumerate(('P0', 'P1', 'P2')):
        for n in range(1, 21):
            out.append(('connector%d' % (h_i * 20 + n - 1), hdr, n, hdr_pin_name(hdr, n)))
    out.append(('connector60', 'P6', 2, 'VDD'))
    return out


def dk_cid(hdr, n):
    if hdr == 'P6':
        return 'connector60'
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
    o.append('<rect x="24.8" y="1.8" width="7.6" height="2.6" fill="#151515"/>')
    for px_ in P6_X:
        if abs(px_ - VDD_PIN[0]) > 0.01:
            o.append('<rect x="%s" y="%s" width="0.64" height="0.64" fill="#d4af37"/>' % (f(px_ - 0.32), f(VDD_PIN[1] - 0.32)))
    t(VDD_PIN[0], 6.4, 'VDD', 1.2, 'middle', '#ffe060')
    t(31.1, 6.4, 'GND', 1.0)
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
        x, y = (VDD_PIN if hdr == 'P6' else hdr_pin_xy(hdr, n))
        o.append('<rect id="%spin" x="%s" y="%s" width="0.64" height="0.64" fill="#d4af37" stroke="#8a6d1e" stroke-width="0.08"/>'
                 % (cid, f(x - 0.32), f(y - 0.32)))
    o += ['</g>', '</svg>']
    return '\n'.join(o)


# schematic symbol, mil units: P1 + VDD on the right, P0/P2 on the left
SCH_W, SCH_H = 2000.0, 4800.0


def dk_sch_pin(hdr, n):
    if hdr == 'P6':
        return 'R', 300.0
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
         '<text x="1670" y="420" font-family="Droid Sans" font-size="50" fill="#000000" text-anchor="end" font-weight="bold">P1 header</text>',
         '<text x="330" y="220" font-family="Droid Sans" font-size="50" fill="#000000" font-weight="bold">P0 header</text>',
         '<text x="330" y="2420" font-family="Droid Sans" font-size="50" fill="#000000" font-weight="bold">P2 header</text>']
    for cid, hdr, n, name in dk_pins():
        side, y = dk_sch_pin(hdr, n)
        lab = name if hdr == 'P6' else '%s %s' % (n, name)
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
    for name in ('P31', 'P32'):
        cy = P5V0_HDR[name]
        o.append('<rect x="%s" y="%s" width="5.08" height="5.08" fill="none" stroke="#000000" stroke-width="0.12" stroke-dasharray="0.6,0.6"/>'
                 % (f(P5V0_X[0] - 1.27 - ox), f(cy - 2.54 - oy)))
    o.append('<rect x="%s" y="%s" width="5.08" height="5.08" fill="none" stroke="#000000" stroke-width="0.12" stroke-dasharray="0.6,0.6"/>'
             % (f(P5V0_X[0] - 1.27 - ox), f(P5V0_HDR['P30'] - 2.54 - oy)))
    t(63.05, 34.4, 'P2 PASS-THROUGH (P2.06 P2.08 P2.10 TO ESP-01S)', 0.9)
    t(63.05, 16.4, 'P0 PASS-THROUGH, NOT CONNECTED', 0.9)
    t(2.0, 37.0, 'nRF54L15 DK', 1.1, 'start')
    t(2.0, 38.6, 'SENSOR SHIELD v4', 1.1, 'start')
    for i, txt in enumerate(('P1 SOCKET ON BOTTOM', 'R1-R6 1M STANDING', 'ADS1115 FACE DOWN',
                             'TSL2591 UPRIGHT, EDGE', 'ESP-01S: ANTENNA LEFT', 'NO COPPER UNDER ANTENNA',
                             'J8: WIRE 5V + GND IN')):
        t(2.0, 40.6 + 1.6 * i, txt, 0.85, 'start')
    t(98.0, 56.6, 'ADS1115 FACE DOWN', 0.9)
    for i, nm in enumerate(TSL_PADS):
        t(TSL_X0 + 2.54 * i, TSL_PIN_Y + 2.6, '3Vo' if nm == '3.3V' else nm, 0.7)
    t(TSL_X0 - 4.6, TSL_PIN_Y + 0.3, 'TSL2591', 0.8, 'end')
    for i, nm in enumerate(('VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALRT', 'A0', 'A1', 'A2', 'A3')):
        t(ADS_X - 1.5, ADS_Y0 + 2.54 * i + 0.3, nm, 0.8, 'end')
    for hx, hy in MOUNT_HOLES:   # screw head outline
        o.append('<circle cx="%s" cy="%s" r="2.9" fill="none" stroke="#000000" stroke-width="0.15"/>' % (f(hx - ox), f(hy - oy)))
    o.append('</g>')
    o.append('<g id="copper1"><g id="copper0">')
    for hdr in ('P0', 'P1', 'P2'):   # P0/P2: pass-through pads for stacking headers, no shield traces
        for n in range(1, 21):
            x, y = hdr_pin_xy(hdr, n)
            o.append('<circle id="%spin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                     % (dk_cid(hdr, n), f(x - ox), f(y - oy), f(P1_PAD_R), f(P1_PAD_SW)))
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
         '(pin n = port pin n-3; pins 1/20 VDD:IO, 2/19 GND) and the DK VDD pin (P6 pin 2 per Nordic, position approximate). '
         'Header positions from the community KiCad template robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole (MIT), checked '
         'against the Nordic user guide figure. Breadboard view: top view of the DK. PCB view: the shield-side footprint only, '
         'i.e. the 2x10 socket for P1 at its DK position, 2x10 pass-through pads for P0 and P2 (no shield traces) and silkscreen; VDD is a hybrid connector there.</description>',
         ' <views>',
         '  <iconView><layers image="icon/%s_icon.svg"><layer layerId="icon"/></layers></iconView>' % base,
         '  <breadboardView><layers image="breadboard/%s_breadboard.svg"><layer layerId="breadboard"/></layers></breadboardView>' % base,
         '  <schematicView><layers image="schematic/%s_schematic.svg"><layer layerId="schematic"/></layers></schematicView>' % base,
         '  <pcbView><layers image="pcb/%s_pcb.svg"><layer layerId="copper0"/><layer layerId="silkscreen"/><layer layerId="copper1"/></layers></pcbView>' % base,
         ' </views>', ' <connectors>']
    for cid, hdr, n, name in dk_pins():
        if hdr == 'P6':
            d = 'DK VDD (nRF:VDD, 1.8-3.3 V, set to 3.3 V). Nordic names it P6 pin 2; check the pin the TSL2591 uses today.'
        else:
            d = '%s pin %d: %s' % (hdr, n, name)
            if name in DK_NOTES:
                d += ' (%s)' % DK_NOTES[name]
        pcb_hybrid = '' if hdr in ('P0', 'P1', 'P2') else ' hybrid="yes"'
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
TSL_FP_H = 6.0                     # footprint height (mm)
TSL_FP_PAD_Y = 4.5                 # pad row inside the footprint
TSL_BODY_Y = (0.5, 3.0)            # standing module (PCB + parts, ~2.5 mm), on the board-edge side of the pads
# Upright, sensor face towards the board edge: seen from the top, left to right INT SDA SCL GND 3Vo VIN
# (the front view, labels VIN..INT left to right, looks at it from outside the board).
TSL_UPRIGHT_ORDER = ['connector32', 'connector31', 'connector30', 'connector29', 'connector28', 'connector27']


def tsl_upright_pcb_svg():
    """TSL2591 standing on the shield edge (right-angle or bent 1x6 header). Copper: the 6 header pads only
    (same 1.78 mm pads as Adafruit's part); silkscreen: the module seen from above (a thin bar) on the
    board-edge side of the pads, with the sensor face towards the edge."""
    o = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" baseProfile="tiny" width="%smm" height="%smm" '
         'viewBox="0 0 %s %s">' % (f(TSL_W), f(TSL_FP_H), f(TSL_W), f(TSL_FP_H)), '<g id="silkscreen">']
    y0, y1 = TSL_BODY_Y
    o.append('<rect x="0.1" y="%s" width="%s" height="%s" fill="none" stroke="#000000" stroke-width="0.2"/>'
             % (f(y0), f(TSL_W - 0.2), f(y1 - y0)))
    # sensor face = the edge-side line of the bar; mark the TSL2591 chip position (centre) with a short tick
    o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.4"/>'
             % (f(TSL_W / 2 - 1.5), f(y0 + 0.1), f(TSL_W / 2 + 1.5), f(y0 + 0.1)))
    o.append('</g><g id="copper1"><g id="copper0">')
    x0 = TSL_W / 2 - 2.5 * 2.54
    for i, c in enumerate(TSL_UPRIGHT_ORDER):
        o.append('<circle id="%spad" cx="%s" cy="%s" r="0.6945" fill="none" stroke="#F7BD13" stroke-width="0.389"/>'
                 % (c, f(x0 + 2.54 * i), f(TSL_FP_PAD_Y)))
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
    r.find('title').text = 'Adafruit TSL2591 (0.1in header, upright)'
    d = r.find('description')
    d.text = ('Adafruit TSL2591 high dynamic range light sensor (PID 1980), derived from the Adafruit Fritzing part '
              '(github.com/adafruit/Fritzing-Library, CC BY-SA 3.0). PCB footprint reduced to the 1x6 0.1in header '
              '(VIN, 3Vo, GND, SCL, SDA, INT); STEMMA QT pads and mounting holes removed so no extra copper lands on '
              'the shield. Mounted UPRIGHT on the shield edge (right-angle/bent header), sensor facing the edge: '
              'top view left to right INT SDA SCL GND 3Vo VIN.')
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
    pcb_txt = tsl_upright_pcb_svg()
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


def header_part(mod_id, fname, title, label, pins, silk_lines, desc, sch_title):
    """pins: list of (name, description). PCB: vertical column, pin 1 at the BOTTOM (board edge side).
    silk_lines: extra silkscreen elements (strings, mm coords relative to the pad column, x=0 at pad,
    y=0 at the top pad)."""
    n = len(pins)
    pitch = 2.54
    # ---- breadboard: horizontal 1xn male header, pin 1 left
    bw = 2.54 * n
    bb = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="7.62mm" viewBox="0 0 %s 7.62">'
          % (f(bw), f(bw)), '<g id="breadboard">',
          '<rect x="0" y="3.4" width="%s" height="2.54" fill="#202020"/>' % f(bw),
          '<text x="%s" y="2.2" font-family="Droid Sans" font-size="1.8" fill="#000000" text-anchor="middle">%s</text>' % (f(bw / 2), escape(label))]
    for i, (name, _) in enumerate(pins):
        x = 1.27 + 2.54 * i
        bb.append('<rect x="%s" y="2.9" width="0.64" height="3.6" fill="#c8a040"/>' % f(x - 0.32))
        bb.append('<rect id="connector%dpin" x="%s" y="4.35" width="0.64" height="0.64" fill="#8c6c20"/>' % (i, f(x - 0.32)))
        bb.append('<text x="%s" y="7.4" font-family="Droid Sans" font-size="0.9" fill="#000000" text-anchor="middle">%s</text>' % (f(x), escape(name[:4])))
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
    pads = [(0.0, pitch * (n - 1 - i)) for i in range(n)]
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
    silk = [(-1.0, -1.7, 'J7 VDD IN', 1.0, 'start'), (1.6, 0.45, 'GND', 1.0, 'start'), (1.6, 2.54 + 0.45, 'VDD', 1.0, 'start')]
    return header_part('VDD_IN_header_1x2_9a4f2b7c61e84d0fb3c5%04d_1' % 7, 'VDD_IN_header_1x2.fzpz',
                       'VDD input header (1x2 2.54 mm: VDD GND)', 'J7',
                       [('VDD', 'VDD rail input: wire from the DK VDD pin'), ('GND', 'ground (optional return wire)')],
                       silk, 'Shield supply input. Pin 1 VDD (wire it to the DK VDD pin, 3.3 V), pin 2 GND.', 'J7 VDD in')


def build_5v_in():
    silk = [(-1.0, -1.7, 'J8 5V IN', 1.0, 'start'), (1.6, 0.45, 'GND', 1.0, 'start'), (1.6, 2.54 + 0.45, '5V', 1.0, 'start')]
    return header_part('V5_IN_header_1x2_c1d84e07a39b4f52a6e0%04d_1' % 8, 'V5_IN_header_1x2.fzpz',
                       '5V input header (1x2 2.54 mm: 5V GND)', 'J8',
                       [('5V', '5 V input for the Wi-Fi regulator U2 (wire from the DK 5 V / USB)'), ('GND', 'ground (common with the DK GND)')],
                       silk, 'Wi-Fi supply input. Pin 1 5 V (wire it to a 5 V source: USB VBUS / DK 5V0 header), pin 2 GND. '
                       'Feeds only U2 (LD1117V33 -> ESP-01S).', 'J8 5V in')


def build_pulldown(k):
    """R_k: 1 MOhm pull-down S_k AOUT -> GND. Axial resistor mounted standing, 2.54 mm pad pitch (THT).
    PCB: pad 1 (AOUT) on top, pad 2 (GND) 2.54 mm below; body outline over pad 2."""
    mod = 'Pulldown_1M_standing_R%d_6b2d9e41c3a84f75b0e1%04d_1' % (k, k)
    pins = [('AOUT', 'to sensor S%d AOUT' % k), ('GND', 'ground')]
    # breadboard: standing resistor, legs 0.1 in apart, connector1 (GND) left, connector0 (AOUT) right
    bb = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="5.08mm" height="10.16mm" viewBox="0 0 5.08 10.16">',
          '<g id="breadboard">',
          '<rect x="0.25" y="0.4" width="2.05" height="5.6" rx="0.9" fill="#d9c58c" stroke="#8a7a50" stroke-width="0.15"/>',
          '<rect x="0.25" y="1.4" width="2.05" height="0.5" fill="#8b4513"/><rect x="0.25" y="2.2" width="2.05" height="0.5" fill="#000000"/>',
          '<rect x="0.25" y="3.0" width="2.05" height="0.5" fill="#2e8b57"/><rect x="0.25" y="4.6" width="2.05" height="0.4" fill="#d4af37"/>',
          '<rect x="0.95" y="6.0" width="0.64" height="3.5" fill="#a0a0a0"/>',
          '<path d="M1.27,0.6 C1.27,-0.3 3.81,-0.3 3.81,0.6 L3.81,9.5" fill="none" stroke="#a0a0a0" stroke-width="0.5"/>',
          '<rect id="connector1pin" x="0.95" y="8.9" width="0.64" height="0.64" fill="#707070"/>',
          '<rect id="connector0pin" x="3.49" y="8.9" width="0.64" height="0.64" fill="#707070"/>',
          '<text x="3.1" y="4.4" font-family="Droid Sans" font-size="1.2" fill="#000000">R%d</text>' % k,
          '</g>', '</svg>']
    # schematic: vertical resistor, terminals top (AOUT) and bottom (GND) on the 0.1 in grid
    sc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="0.3in" height="0.3in" viewBox="0 0 300 300">',
          '<g id="schematic">',
          '<line id="connector0pin" x1="100" y1="0" x2="100" y2="70" stroke="#555555" stroke-width="10"/>',
          '<rect id="connector0terminal" x="95" y="0" width="10" height="0" fill="none" stroke="none"/>',
          '<line id="connector1pin" x1="100" y1="230" x2="100" y2="300" stroke="#555555" stroke-width="10"/>',
          '<rect id="connector1terminal" x="95" y="300" width="10" height="0" fill="none" stroke="none"/>',
          '<rect x="65" y="70" width="70" height="160" fill="none" stroke="#000000" stroke-width="10"/>',
          '<text x="150" y="140" font-family="Droid Sans" font-size="50" fill="#000000">R%d</text>' % k,
          '<text x="150" y="210" font-family="Droid Sans" font-size="45" fill="#000000">1M</text>',
          '</g>', '</svg>']
    # pcb: pads at (0,0) and (0,2.54) mm, frame offset so everything is inside the viewBox
    ox, oy = 1.6, 2.6
    pw, ph = 3.2, 2.54 + 4.0
    pc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
          % (f(pw), f(ph), f(pw), f(ph)), '<g id="silkscreen">',
          '<circle cx="%s" cy="%s" r="1.3" fill="none" stroke="#000000" stroke-width="0.15"/>' % (f(ox), f(2.54 + oy)),
          '<text x="%s" y="%s" font-family="OCRA" font-size="0.9" fill="#000000" text-anchor="middle">R%d</text>' % (f(ox), f(oy - 1.2), k),
          '</g>', '<g id="copper1"><g id="copper0">']
    for i, y in enumerate((0.0, 2.54)):
        pc.append('<circle id="connector%dpin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                  % (i, f(ox), f(y + oy), f(HDR_PAD_R), f(HDR_PAD_SW)))
    pc += ['</g></g>', '</svg>']
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<module fritzingVersion="0.9.3b" moduleId="%s">' % mod,
         ' <version>1</version>', ' <author>%s</author>' % AUTHOR, ' <title>Resistor 1 MOhm, standing, 2.54 mm (R%d)</title>' % k,
         ' <label>R</label>', ' <date>%s</date>' % DATE,
         ' <tags><tag>resistor</tag><tag>pull-down</tag></tags>',
         ' <properties><property name="family">resistor</property><property name="resistance">1MOhm</property>'
         '<property name="package">THT axial, standing, 2.54 mm pitch</property></properties>',
         ' <description>1 MOhm pull-down from sensor S%d AOUT to GND: an unplugged sensor reads ~0 V instead of '
         'floating. 1/4 W (or 1/8 W) axial resistor mounted standing, body over pad 2.</description>' % k, ' <views>',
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
    return write_fzpz('Pulldown_1M_R%d.fzpz' % k, {'part.%s.fzp' % mod: '\n'.join(o),
                                                    'svg.breadboard.%s_breadboard.svg' % mod: bbs,
                                                    'svg.schematic.%s_schematic.svg' % mod: '\n'.join(sc),
                                                    'svg.pcb.%s_pcb.svg' % mod: '\n'.join(pc),
                                                    'svg.icon.%s_icon.svg' % mod: bbs.replace('<g id="breadboard">', '<g id="icon">')})


# =============================================================================================
# 3b. v4 parts: ESP-01S socket U3, LD1117V33 U2, capacitors C1..C4, resistors R7/R8
# =============================================================================================
# ESP-01S socket (2x4, 2.54 mm), DK coordinates of the INNER column (nearer the antenna), row 1 (RXD / 3V3)
ESP_XI, ESP_Y1 = 42.0, 42.0
ESP_XO = ESP_XI + 2.54
ESP_ROWS = [ESP_Y1 + 2.54 * i for i in range(4)]
# Pin order of the part (row A then row B of the datasheet drawing seen from the top, antenna on the left):
#   inner column (towards the antenna), top to bottom: RXD GPIO0 GPIO2 GND
#   outer column (module edge),         top to bottom: 3V3 RST   EN(CH_PD) TXD
ESP_PINS = [('GND', 'inner', 3), ('GPIO2', 'inner', 2), ('GPIO0', 'inner', 1), ('RXD', 'inner', 0),
            ('TXD', 'outer', 3), ('EN', 'outer', 2), ('RST', 'outer', 1), ('3V3', 'outer', 0)]
ESP_MOD_W, ESP_MOD_H = 24.75, 14.5     # ESP-01S module outline
ESP_EDGE = 1.8                         # outer pin column to the module edge on the header side
ESP_ANT_L = 8.8                        # PCB antenna length from the far end
ESP_MARGIN = 1.5
# module rectangle (DK mm): the long axis is x, the antenna points to -x, the header side is at +x
ESP_MOD = (ESP_XO + ESP_EDGE - ESP_MOD_W, ESP_ROWS[0] + 1.5 * 2.54 - ESP_MOD_H / 2,
           ESP_XO + ESP_EDGE, ESP_ROWS[0] + 1.5 * 2.54 + ESP_MOD_H / 2)
# copper-free keep-out around the antenna (both layers)
ANT_KEEPOUT = (ESP_MOD[0] - ESP_MARGIN, ESP_MOD[1] - ESP_MARGIN, ESP_MOD[0] + ESP_ANT_L + ESP_MARGIN, ESP_MOD[3] + ESP_MARGIN)


def esp_xy(name):
    for nm, col, row in ESP_PINS:
        if nm == name:
            return (ESP_XI if col == 'inner' else ESP_XO), ESP_ROWS[row]
    raise KeyError(name)


def fzp_text(mod, title, label, props, tags, desc, pins):
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<module fritzingVersion="0.9.3b" moduleId="%s">' % mod,
         ' <version>1</version>', ' <author>%s</author>' % AUTHOR, ' <title>%s</title>' % escape(title),
         ' <label>%s</label>' % label, ' <date>%s</date>' % DATE,
         ' <tags>%s</tags>' % ''.join('<tag>%s</tag>' % t for t in tags),
         ' <properties>%s</properties>' % ''.join('<property name="%s">%s</property>' % kv for kv in props),
         ' <description>%s</description>' % escape(desc), ' <views>',
         '  <iconView><layers image="icon/%s_icon.svg"><layer layerId="icon"/></layers></iconView>' % mod,
         '  <breadboardView><layers image="breadboard/%s_breadboard.svg"><layer layerId="breadboard"/></layers></breadboardView>' % mod,
         '  <schematicView><layers image="schematic/%s_schematic.svg"><layer layerId="schematic"/></layers></schematicView>' % mod,
         '  <pcbView><layers image="pcb/%s_pcb.svg"><layer layerId="copper0"/><layer layerId="silkscreen"/><layer layerId="copper1"/></layers></pcbView>' % mod,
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
    return '\n'.join(o)


def svg_mm(w, h, body, gid):
    return (SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
            % (f(w), f(h), f(w), f(h)) + '<g id="%s">' % gid + body + '</g></svg>')


def pcb_svg(w, h, silk, pads):
    """pads: list of (connector index, x, y) in mm (frame of the svg)."""
    o = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%smm" height="%smm" viewBox="0 0 %s %s">'
         % (f(w), f(h), f(w), f(h)), '<g id="silkscreen">', silk, '</g>', '<g id="copper1"><g id="copper0">']
    for i, x, y in pads:
        o.append('<circle id="connector%dpin" cx="%s" cy="%s" r="%s" fill="none" stroke="#F7BD13" stroke-width="%s"/>'
                 % (i, f(x), f(y), f(HDR_PAD_R), f(HDR_PAD_SW)))
    o += ['</g></g>', '</svg>']
    return '\n'.join(o)


def sch_box(title, left, right=(), w=800, label_size=45, extra=''):
    """Schematic symbol on the 0.1 in grid. left/right: list of (connector index, pin label), listed top to bottom.
    Left pins are at x=0, right pins at x=w; first pin at y=100."""
    n = max(len(left), len(right))
    sh = 100 * (n + 1) + 50
    sc = [SVG_HEAD + '<svg xmlns="http://www.w3.org/2000/svg" version="1.2" width="%sin" height="%sin" viewBox="0 0 %d %d">'
          % (f(w / 1000), f(sh / 1000), w, sh), '<g id="schematic">',
          '<rect x="300" y="20" width="%d" height="%d" fill="#ffffff" stroke="#000000" stroke-width="10"/>' % (w - (600 if right else 320), sh - 40),
          '<text x="%d" y="%d" font-family="Droid Sans" font-size="55" fill="#000000" text-anchor="end">%s</text>'
          % (w - (330 if right else 35), sh - 35, escape(title))]
    for k, (i, nm) in enumerate(left):
        y = 100 * (k + 1)
        sc.append('<line id="connector%dpin" x1="0" y1="%d" x2="300" y2="%d" stroke="#555555" stroke-width="10"/>' % (i, y, y))
        sc.append('<rect id="connector%dterminal" x="0" y="%d" width="0" height="10" fill="none" stroke="none"/>' % (i, y - 5))
        sc.append('<text x="320" y="%d" font-family="Droid Sans" font-size="%d" fill="#000000">%s</text>' % (y + 15, label_size, escape(nm)))
    for k, (i, nm) in enumerate(right):
        y = 100 * (k + 1)
        sc.append('<line id="connector%dpin" x1="%d" y1="%d" x2="%d" y2="%d" stroke="#555555" stroke-width="10"/>' % (i, w - 300, y, w, y))
        sc.append('<rect id="connector%dterminal" x="%d" y="%d" width="0" height="10" fill="none" stroke="none"/>' % (i, w, y - 5))
        sc.append('<text x="%d" y="%d" font-family="Droid Sans" font-size="%d" fill="#000000" text-anchor="end">%s</text>'
                  % (w - 320, y + 15, label_size, escape(nm)))
    sc += [extra, '</g>', '</svg>']
    return '\n'.join(sc)


def write_custom(fname, mod, fzp, bb, sc, pc):
    return write_fzpz(fname, {'part.%s.fzp' % mod: fzp, 'svg.breadboard.%s_breadboard.svg' % mod: bb,
                              'svg.schematic.%s_schematic.svg' % mod: sc, 'svg.pcb.%s_pcb.svg' % mod: pc,
                              'svg.icon.%s_icon.svg' % mod: bb.replace('<g id="breadboard">', '<g id="icon">')})


def bb_pin(i, x, y, top=None):
    """breadboard leg + connector square; (x, y) = connector centre"""
    return ('<rect x="%s" y="%s" width="0.64" height="%s" fill="#c8c8c8"/>' % (f(x - 0.32), f(top if top is not None else y - 3.0), f(y + 0.5 - (top if top is not None else y - 3.0)))
            + '<rect id="connector%dpin" x="%s" y="%s" width="0.64" height="0.64" fill="#8c6c20"/>' % (i, f(x - 0.32), f(y - 0.32)))


def build_cap(k, value, volt, d_mm, big=False):
    """Radial electrolytic C_k (THT, 2.5/2.54 mm lead pitch). connector0 '+', connector1 '-'; PCB: '-' on top, '+' below."""
    mod = 'Cap_%s_C%d_4c7e1b92a5d64e38b0f3%04d_1' % (value.replace(' ', '').replace('.', 'p'), k, k)
    pins = [('+', 'capacitor plus (long lead)'), ('-', 'capacitor minus (stripe)')]
    ttl = '%s %s radial electrolytic (C%d)' % (value, volt, k)
    # breadboard
    w = max(5.08, d_mm + 1.6)
    cx = w / 2
    x0, x1 = cx - 1.27, cx + 1.27
    ypin = 13.0
    bb = ('<rect x="%s" y="1.0" width="%s" height="9.5" rx="0.9" fill="#1c3f7a" stroke="#0d2a50" stroke-width="0.15"/>' % (f(cx - d_mm / 2), f(d_mm))
          + '<rect x="%s" y="1.0" width="%s" height="9.5" rx="0.9" fill="#c8c8c8" opacity="0.8"/>' % (f(x1 - 0.6), f(1.2))
          + '<text x="%s" y="5.2" font-family="Droid Sans" font-size="1.5" fill="#ffffff" text-anchor="middle">%s</text>' % (f(cx - 0.6), escape(value))
          + '<text x="%s" y="7.2" font-family="Droid Sans" font-size="1.2" fill="#ffffff" text-anchor="middle">%s</text>' % (f(cx - 0.6), escape(volt))
          + '<text x="%s" y="0.9" font-family="Droid Sans" font-size="1.4" fill="#000000" text-anchor="middle">C%d</text>' % (f(cx), k)
          + bb_pin(0, x0, ypin, 10.0) + bb_pin(1, x1, ypin, 10.0))
    bbs = svg_mm(w, ypin + 1.2, bb, 'breadboard')
    sc = sch_box('C%d %s' % (k, value), [(0, '+'), (1, '-')])
    # pcb: pad '-' on top (0, 0), '+' below (0, 2.54)
    pw = d_mm + 2.2
    oy = max(1.2, d_mm / 2 - 1.27 + 0.6)
    ph = 2 * oy + 2.54
    ox = pw / 2
    silk = ('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#000000" stroke-width="0.2"/>' % (f(ox), f(oy + 1.27), f(d_mm / 2))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="1.0" fill="#000000" text-anchor="middle">+</text>' % (f(ox + 1.7), f(oy + 2.54 + 0.35))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="0.9" fill="#000000" text-anchor="middle">C%d</text>' % (f(ox - d_mm / 2 - 0.0 + 0.9), f(oy - 0.1), k))
    pc = pcb_svg(pw, ph, silk, [(0, ox, oy + 2.54), (1, ox, oy)])
    fz = fzp_text(mod, ttl, 'C', [('family', 'capacitor'), ('capacitance', value), ('voltage', volt), ('package', 'THT radial, 2.54 mm pitch')],
                  ['capacitor', 'electrolytic'], '%s, %s radial electrolytic (THT, lead pitch 2.5/2.54 mm, diameter about %.1f mm).' % (value, volt, d_mm), pins)
    return write_custom('Cap_C%d.fzpz' % k, mod, fz, bbs, sc, pc)


def build_cap_ceramic(k, value):
    mod = 'Cap_%s_C%d_4c7e1b92a5d64e38b0f3%04d_1' % (value.replace(' ', '').replace('.', 'p'), k, k)
    pins = [('+', 'pin 1 (no polarity)'), ('-', 'pin 2 (no polarity)')]
    w, ypin = 5.08, 11.0
    cx = w / 2
    x0, x1 = cx - 1.27, cx + 1.27
    bb = ('<rect x="%s" y="2.5" width="4.0" height="5.5" rx="1.2" fill="#d98a1e" stroke="#8a5a10" stroke-width="0.15"/>' % f(cx - 2.0)
          + '<text x="%s" y="5.6" font-family="Droid Sans" font-size="1.3" fill="#000000" text-anchor="middle">%s</text>' % (f(cx), escape(value))
          + '<text x="%s" y="2.2" font-family="Droid Sans" font-size="1.4" fill="#000000" text-anchor="middle">C%d</text>' % (f(cx), k)
          + bb_pin(0, x0, ypin, 7.5) + bb_pin(1, x1, ypin, 7.5))
    bbs = svg_mm(w, ypin + 1.2, bb, 'breadboard')
    sc = sch_box('C%d %s' % (k, value), [(0, '1'), (1, '2')])
    pw, oy = 6.0, 2.0
    ox = pw / 2
    silk = ('<rect x="%s" y="%s" width="4.4" height="4.0" fill="none" stroke="#000000" stroke-width="0.2"/>' % (f(ox - 2.2), f(oy + 1.27 - 2.0))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="0.9" fill="#000000" text-anchor="end">C%d</text>' % (f(ox - 2.6), f(oy + 1.5), k))
    pc = pcb_svg(pw + 2.4, oy * 2 + 2.54, silk, [(0, ox, oy + 2.54), (1, ox, oy)])
    fz = fzp_text(mod, '%s ceramic capacitor, THT 2.54 mm (C%d)' % (value, k), 'C',
                  [('family', 'capacitor'), ('capacitance', value), ('package', 'THT ceramic, 2.54 mm pitch')], ['capacitor', 'ceramic'],
                  '%s ceramic decoupling capacitor, THT, 2.54 mm lead pitch (no polarity). Close to the ESP-01S 3V3 pin.' % value, pins)
    return write_custom('Cap_C%d.fzpz' % k, mod, fz, bbs, sc, pc)


def build_resistor(k, value, pitch, pins, desc, standing):
    """R_k THT axial. PCB pads (0,0) = connector0 on top and (0, pitch) = connector1 below. standing: body vertical over
    connector1 (2.54 mm pitch); else lying along the pad line (pitch 5.08/7.62)."""
    mod = 'Resistor_%s_R%d_5a1d3e77c0b94f26a8d1%04d_1' % (value, k, k)
    if standing:
        w, ypin = 5.08, 10.0
        bb = ('<rect x="0.25" y="0.4" width="2.05" height="5.6" rx="0.9" fill="#d9c58c" stroke="#8a7a50" stroke-width="0.15"/>'
              '<rect x="0.25" y="1.4" width="2.05" height="0.5" fill="#8b4513"/><rect x="0.25" y="2.2" width="2.05" height="0.5" fill="#000000"/>'
              '<rect x="0.25" y="3.0" width="2.05" height="0.5" fill="#2e8b57"/><rect x="0.25" y="4.6" width="2.05" height="0.4" fill="#d4af37"/>'
              '<rect x="0.95" y="6.0" width="0.64" height="3.5" fill="#a0a0a0"/>'
              '<path d="M1.27,0.6 C1.27,-0.3 3.81,-0.3 3.81,0.6 L3.81,9.5" fill="none" stroke="#a0a0a0" stroke-width="0.5"/>'
              '<rect id="connector1pin" x="0.95" y="8.9" width="0.64" height="0.64" fill="#707070"/>'
              '<rect id="connector0pin" x="3.49" y="8.9" width="0.64" height="0.64" fill="#707070"/>'
              '<text x="3.1" y="4.4" font-family="Droid Sans" font-size="1.2" fill="#000000">R%d</text>' % k)
        bbs = svg_mm(5.08, 10.16, bb, 'breadboard')
    else:
        w = pitch + 2.54
        x0, x1 = 1.27, 1.27 + pitch
        ypin = 8.0
        bb = ('<rect x="%s" y="2.5" width="%s" height="3.2" rx="1.2" fill="#d9c58c" stroke="#8a7a50" stroke-width="0.15"/>' % (f(x0 + 1.6), f(pitch - 3.2))
              + '<rect x="%s" y="2.5" width="0.5" height="3.2" fill="#8b4513"/><rect x="%s" y="2.5" width="0.5" height="3.2" fill="#000000"/>' % (f(x0 + 2.4), f(x0 + 3.2))
              + '<rect x="%s" y="2.5" width="0.5" height="3.2" fill="#d4af37"/>' % f(x1 - 2.4)
              + '<path d="M%s,%s L%s,4.1 L%s,4.1 L%s,%s" fill="none" stroke="#a0a0a0" stroke-width="0.5"/>' % (f(x0), f(ypin), f(x0), f(x0 + 1.6), f(x0), f(ypin))
              + '<path d="M%s,%s L%s,4.1 L%s,4.1" fill="none" stroke="#a0a0a0" stroke-width="0.5"/>' % (f(x1), f(ypin), f(x1), f(x1 - 1.6))
              + '<text x="%s" y="1.9" font-family="Droid Sans" font-size="1.3" fill="#000000" text-anchor="middle">R%d %s</text>' % (f(w / 2), k, escape(value))
              + '<rect id="connector1pin" x="%s" y="%s" width="0.64" height="0.64" fill="#707070"/>' % (f(x0 - 0.32), f(ypin - 0.32))
              + '<rect id="connector0pin" x="%s" y="%s" width="0.64" height="0.64" fill="#707070"/>' % (f(x1 - 0.32), f(ypin - 0.32)))
        bbs = svg_mm(w, ypin + 1.2, bb, 'breadboard')
        # note: in the breadboard connector1 is the LEFT leg, connector0 the right leg (like the pull-downs)
    sc = sch_box('R%d %s' % (k, value), [(0, pins[0][0]), (1, pins[1][0])])
    ox, oy = 2.4, 2.4
    if standing:
        silk = ('<circle cx="%s" cy="%s" r="1.3" fill="none" stroke="#000000" stroke-width="0.15"/>' % (f(ox), f(pitch + oy))
                + '<text x="%s" y="%s" font-family="OCRA" font-size="0.9" fill="#000000" text-anchor="middle">R%d</text>' % (f(ox), f(oy - 1.2), k))
    else:
        silk = ('<rect x="%s" y="%s" width="2.6" height="%s" fill="none" stroke="#000000" stroke-width="0.2"/>' % (f(ox - 1.3), f(oy + 1.4), f(pitch - 2.8))
                + '<text x="%s" y="%s" font-family="OCRA" font-size="0.9" fill="#000000" text-anchor="start">R%d</text>' % (f(ox + 1.7), f(oy + pitch / 2 + 0.3), k))
    pc = pcb_svg(5.0 if standing else 6.6, pitch + 2 * oy, silk, [(0, ox, oy), (1, ox, oy + pitch)])
    fz = fzp_text(mod, 'Resistor %s, THT (R%d)' % (value, k), 'R',
                  [('family', 'resistor'), ('resistance', value), ('package', 'THT axial, %s mm pitch' % f(pitch))], ['resistor'], desc, pins)
    return write_custom('Resistor_R%d.fzpz' % k, mod, fz, bbs, sc, pc)


def build_ldo():
    """U2 LD1117V33 in TO-220 (THT). Part pin order IN, OUT, GND; pads in a row along x (2.54 mm)."""
    mod = 'LD1117V33_TO220_U2_2e9b7c14d85a4f60a3c1%04d_1' % 2
    pins = [('IN', 'input, 5 V (from J8)'), ('OUT', 'output, 3.3 V (ESP3V3)'), ('GND', 'ground / ADJ pin of the LD1117')]
    w, ypin = 10.16, 15.0
    bb = ('<rect x="1.0" y="3.0" width="8.16" height="8.5" fill="#202020"/><rect x="2.0" y="0.2" width="6.16" height="2.8" fill="#a8a8a8"/>'
          '<circle cx="5.08" cy="1.5" r="0.7" fill="#ffffff"/>'
          '<text x="5.08" y="6.6" font-family="Droid Sans" font-size="1.3" fill="#ffffff" text-anchor="middle">LD1117</text>'
          '<text x="5.08" y="8.4" font-family="Droid Sans" font-size="1.3" fill="#ffffff" text-anchor="middle">V33</text>'
          '<text x="5.08" y="10.4" font-family="Droid Sans" font-size="1.1" fill="#ffffff" text-anchor="middle">U2</text>'
          + ''.join(bb_pin(i, 2.54 + 2.54 * i, ypin, 11.0) for i in range(3))
          + ''.join('<text x="%s" y="%s" font-family="Droid Sans" font-size="1.0" fill="#000000" text-anchor="middle">%s</text>' % (f(2.54 + 2.54 * i), f(ypin + 1.5), n)
                    for i, n in enumerate(('IN', 'OUT', 'GND'))))
    bbs = svg_mm(w, ypin + 2.0, bb, 'breadboard')
    sc = sch_box('U2 LD1117V33', [(0, 'IN'), (1, 'OUT'), (2, 'GND')], w=1000)
    ox, oy = 5.08 - 2.54 + 0.0, 3.6
    pw, ph = 12.0, 8.2
    ox = pw / 2 - 2.54
    silk = ('<rect x="%s" y="%s" width="10.16" height="4.6" fill="none" stroke="#000000" stroke-width="0.2"/>' % (f(ox + 2.54 - 5.08), f(oy - 2.3 - 1.2))
            + '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.5"/>' % (f(ox + 2.54 - 5.08), f(oy - 2.3 - 1.2), f(ox + 2.54 + 5.08), f(oy - 2.3 - 1.2))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="0.9" fill="#000000" text-anchor="middle">U2 LD1117V33 (TAB TOP)</text>' % (f(ox + 2.54), f(oy + 2.8))
            + ''.join('<text x="%s" y="%s" font-family="OCRA" font-size="0.7" fill="#000000" text-anchor="middle">%s</text>' % (f(ox + 2.54 * i), f(oy + 1.7), n)
                      for i, n in enumerate(('IN', 'OUT', 'GND'))))
    pc = pcb_svg(pw, ph, silk, [(i, ox + 2.54 * i, oy) for i in range(3)])
    fz = fzp_text(mod, 'LD1117V33 3.3 V LDO, TO-220 (U2)', 'U',
                  [('family', 'voltage regulator'), ('package', 'TO-220 THT'), ('output voltage', '3.3 V')], ['LDO', 'LD1117'],
                  'LD1117V33 fixed 3.3 V low-dropout regulator in TO-220 (THT), 800 mA. Real pin order front view (tab at the back): '
                  '1 GND/ADJ, 2 OUT (also the tab), 3 IN. On this footprint the pads run IN, OUT, GND left to right (seen from the top, '
                  'tab/body above the pad row); mount it standing, or bent over lying, tab towards the top board edge.', pins)
    return write_custom('LD1117V33_U2.fzpz', mod, fz, bbs, sc, pc)


def build_esp():
    """U3: 2x4 female socket for the ESP-01S (breadboard: the 8 pins in one row, like a breadboard adapter)."""
    mod = 'ESP01S_socket_2x4_U3_7d3f2a68b1c94e05a8b6%04d_1' % 3
    pins = [('GND', 'ground'), ('GPIO2', 'GPIO2, not connected (on-board pull-up, must be high at boot)'),
            ('GPIO0', 'GPIO0, not connected (on-board pull-up, high = normal boot)'),
            ('RXD', 'UART RX of the ESP8266, driven by the nRF TX (P2.08)'),
            ('TXD', 'UART TX of the ESP8266, to the nRF RX (P2.10) through R7 1 k'),
            ('EN', 'CH_PD/EN, pulled to 3V3 through R8 10 k'),
            ('RST', 'reset, active low, driven by the nRF (P2.06, open-drain)'),
            ('3V3', 'ESP3V3 supply from U2 (never 5 V)')]
    # ---- breadboard: ESP-01S on an 8-pin breadboard adapter, pins in one row
    w, ypin = 2.54 * 8, 17.0
    ant = ''.join('<rect x="%s" y="%s" width="1.0" height="%s" fill="#d4af37"/>' % (f(1.0 + 1.6 * i), f(3.0 if i % 2 == 0 else 6.0), f(8.0 if i % 2 == 0 else 8.0))
                  for i in range(5))
    bb = ('<rect x="0" y="1.0" width="%s" height="13.5" fill="#101010" stroke="#303030" stroke-width="0.2"/>' % f(w)
          + ant + '<rect x="10.5" y="3.0" width="5.0" height="5.0" fill="#303030"/><rect x="16.0" y="3.0" width="4.0" height="5.0" fill="#505050"/>'
          '<text x="%s" y="13.4" font-family="Droid Sans" font-size="1.4" fill="#ffffff" text-anchor="middle">U3 ESP-01S</text>' % f(w / 2)
          + ''.join(bb_pin(i, 1.27 + 2.54 * i, ypin, 14.5) for i in range(8))
          + ''.join('<text x="%s" y="%s" font-family="Droid Sans" font-size="0.9" fill="#000000" text-anchor="middle">%s</text>'
                    % (f(1.27 + 2.54 * i), f(ypin + 1.6), n[:4]) for i, (n, _) in enumerate(pins)))
    bbs = svg_mm(w, ypin + 2.0, bb, 'breadboard')
    # ---- schematic
    left = [(7, '3V3'), (5, 'EN'), (0, 'GND')]
    right = [(3, 'RXD'), (4, 'TXD'), (6, 'RST'), (2, 'GPIO0'), (1, 'GPIO2')]
    sc = sch_box('U3 ESP-01S', left, right, w=1400)
    # ---- pcb (frame: svg x = rel x + OX, y = rel y + OY; rel (0,0) = inner column, row 1)
    OX, OY = 22.6, 5.4
    pw, ph = OX + ESP_EDGE + 2.54 + 1.0, OY + 3 * 2.54 + 8.0 + 0.5 + 6.0
    mx0 = ESP_MOD[0] - ESP_XI + OX
    my0 = ESP_MOD[1] - ESP_Y1 + OY
    ax0, ay0, ax1, ay1 = (ANT_KEEPOUT[0] - ESP_XI + OX, ANT_KEEPOUT[1] - ESP_Y1 + OY, ANT_KEEPOUT[2] - ESP_XI + OX, ANT_KEEPOUT[3] - ESP_Y1 + OY)
    silk = ('<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#000000" stroke-width="0.2"/>' % (f(mx0), f(my0), f(ESP_MOD_W), f(ESP_MOD_H))
            + '<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#000000" stroke-width="0.15" stroke-dasharray="0.8,0.6"/>'
            % (f(ax0), f(ay0), f(ax1 - ax0), f(ay1 - ay0))
            + '<path d="M%s,%s L%s,%s M%s,%s L%s,%s" stroke="#000000" stroke-width="0.15"/>' % (f(ax0), f(ay0), f(ax1), f(ay1), f(ax0), f(ay1), f(ax1), f(ay0))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="1.0" fill="#000000" text-anchor="middle">NO COPPER</text>' % (f((ax0 + ax1) / 2), f((ay0 + ay1) / 2 - 3.0))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="1.0" fill="#000000" text-anchor="middle">ANTENNA</text>' % (f((ax0 + ax1) / 2), f((ay0 + ay1) / 2 - 1.5))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="1.2" fill="#000000" text-anchor="middle">U3 ESP-01S</text>' % (f(mx0 + ESP_MOD_W * 0.62), f(my0 + ESP_MOD_H - 1.9))
            + '<text x="%s" y="%s" font-family="OCRA" font-size="0.7" fill="#000000" text-anchor="middle">TOP VIEW, ANTENNA LEFT</text>' % (f(mx0 + ESP_MOD_W * 0.62), f(my0 + ESP_MOD_H - 0.7))
            + '<rect x="%s" y="%s" width="1.6" height="1.6" fill="none" stroke="#000000" stroke-width="0.2"/>' % (f(OX - 0.8), f(OY - 0.8)))
    labels = ''
    for nm, col, row in ESP_PINS:
        x = OX if col == 'inner' else OX + 2.54
        y = OY + 2.54 * row
        if col == 'outer':
            labels += '<text x="%s" y="%s" font-family="OCRA" font-size="0.7" fill="#000000" text-anchor="start">%s</text>' % (f(x + 1.2), f(y + 0.25), nm)
        else:
            labels += '<text x="%s" y="%s" font-family="OCRA" font-size="0.7" fill="#000000" text-anchor="end">%s</text>' % (f(x - 1.2), f(y + 0.25), nm)
    pads = []
    for i, (nm, col, row) in enumerate(ESP_PINS):
        pads.append((i, OX if col == 'inner' else OX + 2.54, OY + 2.54 * row))
    pc = pcb_svg(pw, ph, silk + labels, pads)
    fz = fzp_text(mod, 'ESP-01S socket 2x4 (U3)', 'U',
                  [('family', 'wifi module socket'), ('pins', '8'), ('pitch', '2.54 mm')], ['ESP-01S', 'ESP8266', 'socket'],
                  '2x4 female 2.54 mm socket for an ESP-01S (ESP8266, AT firmware). Top view with the PCB antenna on the left: '
                  'inner column (towards the antenna) RXD GPIO0 GPIO2 GND, outer column (module edge) 3V3 RST EN TXD, top to bottom. '
                  'Rows across the 2.54 mm gap pair up RXD-3V3, GPIO0-RST, GPIO2-EN, GND-TXD. Breadboard view: the 8 pins in one row '
                  '(breadboard adapter), order GND GPIO2 GPIO0 RXD TXD EN RST 3V3.', pins)
    return write_custom('ESP01S_socket_U3.fzpz', mod, fz, bbs, sc, pc)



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
TSL_X0, TSL_PIN_Y = 86.0, 4.5      # leftmost pad (INT); INT SDA SCL GND 3Vo VIN at 2.54 mm steps
TSL_PADS = ['INT', 'SDA', 'SCL', 'GND', '3.3V', 'VIN']
# v4 (back to the v2.3 sensor pins; the nRF7002 EB II of v3 is gone): I2C22 SCL P1.11, SDA P1.12, S1 P1.13, S6 P1.06
P1_SCL, P1_SDA, P1_S1, P1_S6 = 14, 15, 16, 9   # P1 header pin numbers (pin n = P1.(n-3))
X_VDD_R = 114.5                    # VDD feed (bottom) up the right edge: S6 VCC -> TSL VIN + ADS VDD
# ADS1115 (face down): a vertical pad column right of the TSL2591, below it; top to bottom
# VDD GND SCL SDA ADDR ALERT A0 A1 A2 A3; the module body lies left of the column (x 93.3..110.4,
# y 26.1..54.0), clear of P0/P2 and of the hole at (106, 58.5)
ADS_X, ADS_Y0 = 108.5, 28.6
VIA_HOLE, VIA_RING = 0.4, 0.3      # mm (Fritzing default via), if one is ever needed
VIA_XY = {}                        # none: the column layout routes without crossings
S_X0, S_PITCH = 49.5, 6.35         # S1; S1..S6 at 6.35 mm steps (room for the standing pull-downs)
S_Y = {'AOUT': 55.0, 'GND': 57.54, 'VCC': 60.08}
R_DX = 3.175                       # R_k pads half way to the next header: pad 1 on the AOUT row, pad 2 on the GND row
J7_X = 21.0                        # next to the DK VDD pin (P6), short wire around the top edge
J7_Y = {'GND': 3.0, 'VDD': 5.54}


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
    S = [Part(build_sensor_header(k), 'S%d' % k) for k in range(1, 7)]
    J7 = Part(build_vdd_in(), 'J7')
    R = [Part(build_pulldown(k), 'R%d' % k) for k in range(1, 7)]
    J8 = Part(build_5v_in(), 'J8')
    U2 = Part(build_ldo(), 'U2')
    U3 = Part(build_esp(), 'U3')
    C = [Part(build_cap(1, '10 uF', '16 V', 5.0), 'C1'), Part(build_cap(2, '10 uF', '16 V', 5.0), 'C2'),
         Part(build_cap(3, '470 uF', '6.3 V', 6.3), 'C3'), Part(build_cap_ceramic(4, '100 nF'), 'C4')]
    R7 = Part(build_resistor(7, '1k', 2.54, [('ESP_TXD', 'to the ESP-01S TXD'), ('nRF_RX', 'to the nRF RX pin P2.10')],
                             '1 kOhm series resistor between the ESP-01S TXD and the nRF54L15 RX pin P2.10: protects the nRF pin '
                             'while the DK is unpowered and the ESP is on. 1/4 W axial, standing.', True), 'R7')
    R8 = Part(build_resistor(8, '10k', 7.62, [('3V3', 'to ESP3V3'), ('EN', 'to the ESP-01S EN/CH_PD')],
                             '10 kOhm pull-up of the ESP-01S EN (CH_PD) to ESP3V3. 1/4 W axial, lying (7.62 mm pitch).', False), 'R8')
    parts = [DK, TSL, ADS] + S + [J7] + R + [J8, U2, U3] + C + [R7, R8]
    VIAS.update({n: Via('Via%d' % i, VIA_XY[n]) for i, n in enumerate(sorted(VIA_XY), 1)})

    T = {n: TSL.cid(n) for n in ('VIN', '3.3V', 'GND', 'SCL', 'SDA', 'INT')}
    A = {n: ADS.cid(n) for n in ('VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALERT', 'AIN0', 'AIN1', 'AIN2', 'AIN3')}
    D = lambda hdr, n: (DK, dk_cid(hdr, n))
    E = {n: U3.cid(n) for n, _, _ in ESP_PINS}

    # ---------------- netlist (ground truth) ----------------
    NETS = {
        'VDD': [D('P6', 2), (J7, 'connector0'), (TSL, T['VIN']), (ADS, A['VDD'])] + [(s, 'connector0') for s in S],
        'GND': [D('P1', 19), (J7, 'connector1'), (TSL, T['GND']), (ADS, A['GND']), (ADS, A['ADDR'])] + [(s, 'connector1') for s in S]
               + [(r, 'connector1') for r in R]
               + [(J8, 'connector1'), (U2, 'connector2'), (U3, E['GND'])] + [(c, 'connector1') for c in C],
        'SCL': [D('P1', P1_SCL), (TSL, T['SCL']), (ADS, A['SCL'])],
        'SDA': [D('P1', P1_SDA), (TSL, T['SDA']), (ADS, A['SDA'])],
        'P1.13_S1': [D('P1', P1_S1), (S[0], 'connector2'), (R[0], 'connector0')],
        'P1.06_S6': [D('P1', P1_S6), (S[5], 'connector2'), (R[5], 'connector0')],
        'A0_S2': [(ADS, A['AIN0']), (S[1], 'connector2'), (R[1], 'connector0')],
        'A1_S3': [(ADS, A['AIN1']), (S[2], 'connector2'), (R[2], 'connector0')],
        'A2_S4': [(ADS, A['AIN2']), (S[3], 'connector2'), (R[3], 'connector0')],
        'A3_S5': [(ADS, A['AIN3']), (S[4], 'connector2'), (R[4], 'connector0')],
        # v4: ESP-01S Wi-Fi (UART on the DK trace pins P2.06 / P2.08 / P2.10) and its own 3.3 V supply
        '5V': [(J8, 'connector0'), (C[0], 'connector0'), (U2, 'connector0')],
        'ESP3V3': [(U2, 'connector1'), (C[1], 'connector0'), (C[2], 'connector0'), (C[3], 'connector0'),
                   (R8, 'connector0'), (U3, E['3V3'])],
        'ESP_RST (P2.06)': [D('P2', 9), (U3, E['RST'])],
        'ESP_RXD (P2.08)': [D('P2', 11), (U3, E['RXD'])],
        'ESP_TXD': [(U3, E['TXD']), (R7, 'connector0')],
        'nRF_RX (P2.10)': [D('P2', 13), (R7, 'connector1')],
        'ESP_EN': [(U3, E['EN']), (R8, 'connector1')],
    }

    # ---------------- PCB placement ----------------
    DK.pos['pcbView'] = mm(BOARD_X0, BOARD_Y0)
    TSL.place_by('pcbView', T['VIN'], mm(*tsl_xy('VIN')))
    ADS.place_by('pcbView', A['VDD'], mm(*ads_xy(0)))
    for k, s in enumerate(S, 1):
        s.place_by('pcbView', 'connector0', mm(*s_xy(k, 'VCC')))
    J7.place_by('pcbView', 'connector0', mm(J7_X, J7_Y['VDD']))
    for k, r in enumerate(R, 1):
        r.place_by('pcbView', 'connector0', mm(*r_xy(k, 0)))
    # v4 Wi-Fi block (DK mm): power parts in the band above the module, 5 V input at the left edge
    X_J8, X_C1, X_U2, X_C2, X_C3, X_C4 = 5.0, 12.5, 24.5, 35.5, 41.5, 48.0
    Y_G, Y_P, Y_L = 30.0, 32.54, 34.6      # GND rail, power-row pads, 3V3 lane
    R8_X, R7_X = X_C2, 53.0                # R8 hangs under the C2 / 3V3-lane junction
    y_en = (ESP_ROWS[2] + ESP_ROWS[3]) / 2                 # EN / R8 lane through the inner column (between GPIO2 and GND)
    y_rxd = (ESP_ROWS[1] + ESP_ROWS[2]) / 2                # RXD lane through both columns (between RST and EN rows)
    J8.place_by('pcbView', 'connector0', mm(X_J8, Y_P))
    C[0].place_by('pcbView', 'connector0', mm(X_C1, Y_P))
    U2.place_by('pcbView', 'connector0', mm(X_U2, Y_P))
    C[1].place_by('pcbView', 'connector0', mm(X_C2, Y_P))
    C[2].place_by('pcbView', 'connector0', mm(X_C3, Y_P))
    C[3].place_by('pcbView', 'connector0', mm(X_C4, 38.0))
    U3.place_by('pcbView', E['RXD'], mm(*esp_xy('RXD')))
    R8.place_by('pcbView', 'connector1', mm(R8_X, y_en))
    R7.place_by('pcbView', 'connector0', mm(R7_X, ESP_ROWS[3]))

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
    routes = [
        # net, layer, width, points, start ref, end ref
        # SCL (top): TSL SCL down to y=19.8 and left above the P1 even row into P1.09; on down + right to ADS SCL
        ('SCL', TOP, SIG, [tsl_xy('SCL'), (tx('SCL'), 19.8), (P1(P1_SCL)[0], 19.8)], (TSL, T['SCL']), None),
        ('SCL', TOP, SIG, [(P1(P1_SCL)[0], 19.8), P1(P1_SCL)], None, D('P1', P1_SCL)),
        ('SCL', TOP, SIG, [(tx('SCL'), 19.8), (tx('SCL'), ay(2)), ads_xy(2)], None, (ADS, A['SCL'])),
        # SDA (bottom): TSL SDA down to y=31.5 (between P1 and P2), left and up into P1.08; ADS SDA joins at the corner
        ('SDA', BOT, SIG, [tsl_xy('SDA'), (tx('SDA'), 31.5), (P1(P1_SDA)[0], 31.5)], (TSL, T['SDA']), None),
        ('SDA', BOT, SIG, [(P1(P1_SDA)[0], 31.5), P1(P1_SDA)], None, D('P1', P1_SDA)),
        ('SDA', BOT, SIG, [(tx('SDA'), 31.5), (tx('SDA'), ay(3)), ads_xy(3)], None, (ADS, A['SDA'])),
        # S1 AOUT -> P1.13 (bottom): up the left side of P2/P1, into the P1 even row from above
        ('P1.13', BOT, SIG, [s_xy(1, 'AOUT'), (sx(1), 21.6), (P1(P1_S1)[0], 21.6), P1(P1_S1)], SA(1), D('P1', P1_S1)),
        # S6 AOUT -> P1.06 (top): up the right side, left between P1 and P2
        ('P1.12', TOP, SIG, [s_xy(6, 'AOUT'), (sx(6), 30.5), (P1(P1_S6)[0], 30.5), P1(P1_S6)], SA(6), D('P1', P1_S6)),
    ] + [
        # ADS A0..A3 -> S2..S5 AOUT (bottom): straight left from each pad, then down to the sensor header.
        # Top pad (A0) -> leftmost header (S2) ... bottom pad (A3) -> S5: the lanes nest, nothing crosses.
        ('A%d' % c, BOT, SIG, [ads_xy(6 + c), (sx(2 + c), ay(6 + c)), s_xy(2 + c, 'AOUT')], (ADS, A['AIN%d' % c]), SA(2 + c))
        for c in range(4)
    ] + [
        # S_k AOUT -> R_k pad 1 (1 MOhm pull-down; pad 2 sits on the GND row)
        ('AOUT%d' % k, TOP, SIG, [s_xy(k, 'AOUT'), r_xy(k, 0)], SA(k), RA(k)) for k in range(1, 7)
    ]
    # GND row (top): S1 GND, R1, S2 GND, R2, ... S6 GND, R6, then up the right side (x=88) to P1 pin 19
    gnd_nodes = []
    for k in range(1, 7):
        gnd_nodes += [(s_xy(k, 'GND'), SG(k)), (r_xy(k, 1), RG(k))]
    for a, b in zip(gnd_nodes, gnd_nodes[1:]):
        routes.append(('GND', TOP, PWR, [a[0], b[0]], a[1], b[1]))
    routes += [
        ('GND', TOP, PWR, [r_xy(6, 1), (88.0, yG), (88.0, Y_GL)], RG(6), None),
        ('GND', TOP, PWR, [(88.0, Y_GL), (88.0, P1(19)[1])], None, None),
        ('GND', TOP, PWR, [(88.0, P1(19)[1]), P1(19)], None, D('P1', 19)),
        # J7 GND -> down the left side -> along the P1 even row into P1 pin 2 (DK GND; the DK joins it to pin 19)
        ('GND', TOP, PWR, [(J7_X, J7_Y['GND']), (23.5, J7_Y['GND']), (23.5, P1(2)[1]), (26.0, P1(2)[1])], (J7, 'connector1'), None),
        ('GND', TOP, PWR, [(26.0, P1(2)[1]), P1(2)], None, D('P1', 2)),
        # ADS GND and ADDR (address 0x48) -> strap right of the pads -> down -> left to the x=88 riser
        ('GND', TOP, PWR, [ads_xy(1), (X_GR, ay(1)), (X_GR, ay(4))], (ADS, A['GND']), None),
        # TSL GND (top): down to y=12, right to the strap column, down into the ADS GND strap
        ('GND', TOP, PWR, [tsl_xy('GND'), (tx('GND'), 12.0), (X_GR, 12.0), (X_GR, ay(1))], (TSL, T['GND']), None),
        ('GND', TOP, PWR, [ads_xy(4), (X_GR, ay(4))], (ADS, A['ADDR']), None),
        ('GND', TOP, PWR, [(X_GR, ay(4)), (X_GR, Y_GL), (88.0, Y_GL)], None, None),
        # VDD (bottom): J7 -> left side -> bottom edge -> S VCC row (S1..S6); S6 VCC -> along the bottom edge ->
        # up the right edge -> y=9 -> TSL VIN, and down to the ADS VDD (no trace crosses under the TSL SDA/SCL/GND)
        # (v4: the feed runs down x = 17, clear of the ESP-01S antenna keep-out)
        ('VDD', BOT, PWR, [(J7_X, J7_Y['VDD']), (17.0, J7_Y['VDD']), (17.0, 62.5), (sx(1), 62.5), s_xy(1, 'VCC')], (J7, 'connector0'), SV(1)),
        ('VDD', BOT, PWR, [s_xy(6, 'VCC'), (sx(6), 62.5), (X_VDD_R, 62.5), (X_VDD_R, 9.0), (X_VR, 9.0)], SV(6), None),
        ('VDD', BOT, PWR, [(X_VR, 9.0), (tx('VIN'), 9.0), tsl_xy('VIN')], None, (TSL, T['VIN'])),
        ('VDD', BOT, PWR, [(X_VR, 9.0), (X_VR, ay(0)), ads_xy(0)], None, (ADS, A['VDD'])),
    ] + [
        ('VDD', BOT, PWR, [s_xy(k, 'VCC'), s_xy(k + 1, 'VCC')], SV(k), SV(k + 1)) for k in range(1, 6)
    ]
    # ---- v4 Wi-Fi block ----
    U2_G = X_U2 + 5.08
    cap_m = lambda i: (C[i], 'connector1')
    cap_p = lambda i: (C[i], 'connector0')
    xi, xo = ESP_XI, ESP_XO
    R_ = ESP_ROWS
    C4_M = 38.0 - 2.54
    routes += [
        # 5 V: J8 -> C1 -> U2 IN (row y = 32.54)
        ('5V', TOP, PWR, [(X_J8, Y_P), (X_C1, Y_P)], (J8, 'connector0'), cap_p(0)),
        ('5V', TOP, PWR, [(X_C1, Y_P), (X_U2, Y_P)], cap_p(0), (U2, 'connector0')),
        # GND rail y = 30: J8, C1, U2, C2, C3, C4; joins the J7 GND line (y = 24.13) at x = 26
        ('GND', TOP, PWR, [(X_J8, Y_G), (X_C1, Y_G)], (J8, 'connector1'), cap_m(0)),
        ('GND', TOP, PWR, [(X_C1, Y_G), (26.0, Y_G)], cap_m(0), None),
        ('GND', TOP, PWR, [(26.0, Y_G), (26.0, P1(2)[1])], None, None),
        ('GND', TOP, PWR, [(26.0, Y_G), (U2_G, Y_G)], None, None),
        ('GND', TOP, PWR, [(U2_G, Y_P), (U2_G, Y_G)], (U2, 'connector2'), None),
        ('GND', TOP, PWR, [(U2_G, Y_G), (X_C2, Y_G)], None, cap_m(1)),
        ('GND', TOP, PWR, [(X_C2, Y_G), (X_C3, Y_G)], cap_m(1), cap_m(2)),
        ('GND', TOP, PWR, [(X_C3, Y_G), (X_C4, Y_G)], cap_m(2), None),
        ('GND', TOP, PWR, [(X_C4, Y_G), (X_C4, C4_M)], None, cap_m(3)),
        # ESP GND (inner column, bottom) -> down, right, down into S1 GND (clear of the mounting hole at (44, 58.5))
        ('GND', TOP, PWR, [(xi, R_[3]), (xi, 53.8), (48.0, 53.8), (48.0, S_Y['GND']), s_xy(1, 'GND')], (U3, E['GND']), SG(1)),
        # ESP3V3: U2 OUT -> lane y = 34.6 -> C2, R8, C3 and down to the ESP 3V3 pin (and on to C4)
        ('ESP3V3', TOP, PWR, [(X_U2 + 2.54, Y_P), (X_U2 + 2.54, Y_L), (X_C2, Y_L)], (U2, 'connector1'), None),
        ('ESP3V3', TOP, PWR, [(X_C2, Y_L), (X_C2, Y_P)], None, cap_p(1)),
        ('ESP3V3', TOP, PWR, [(R8_X, Y_L), (R8_X, y_en - 7.62)], None, (R8, 'connector0')),
        ('ESP3V3', TOP, PWR, [(R8_X, Y_L), (X_C3, Y_L)], None, None),
        ('ESP3V3', TOP, PWR, [(X_C3, Y_L), (X_C3, Y_P)], None, cap_p(2)),
        ('ESP3V3', TOP, PWR, [(X_C3, Y_L), (xo, Y_L), (xo, R_[0])], None, (U3, E['3V3'])),
        ('ESP3V3', TOP, PWR, [(xo, R_[0]), (X_C4, R_[0]), (X_C4, 38.0)], (U3, E['3V3']), cap_p(3)),
        # ESP EN: outer column -> down 1.27 -> left through the inner column (between GPIO2 and GND) -> R8
        ('ESP_EN', TOP, SIG, [(xo, R_[2]), (xo, y_en), (R8_X, y_en)], (U3, E['EN']), (R8, 'connector1')),
        # ESP RST <- P2.06: straight right from the pad, up into P2 pin 9
        ('ESP_RST', TOP, SIG, [(xo, R_[1]), (hdr_pin_xy('P2', 9)[0], R_[1]), hdr_pin_xy('P2', 9)], (U3, E['RST']), D('P2', 9)),
        # ESP RXD <- P2.08: left, down, then right through the gaps of both columns (between RST and EN), up into P2 pin 11
        ('ESP_RXD', TOP, SIG, [(xi, R_[0]), (xi - 1.8, R_[0]), (xi - 1.8, y_rxd), (hdr_pin_xy('P2', 11)[0], y_rxd),
                                hdr_pin_xy('P2', 11)], (U3, E['RXD']), D('P2', 11)),
        # ESP TXD -> R7 (1 k) -> P2.10
        ('ESP_TXD', TOP, SIG, [(xo, R_[3]), (R7_X, R_[3])], (U3, E['TXD']), (R7, 'connector0')),
        ('nRF_RX', TOP, SIG, [(R7_X, R_[3] + 2.54), (hdr_pin_xy('P2', 13)[0], R_[3] + 2.54), hdr_pin_xy('P2', 13)], (R7, 'connector1'), D('P2', 13)),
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
    S_COL = [33 + 4 * k for k in range(6)]
    for k, s in enumerate(S):
        plug_row(s, ['connector0', 'connector1', 'connector2'], S_COL[k])
    for k, r in enumerate(R):   # pull-down across the S GND (left leg) and AOUT (right leg) strips
        plug_row(r, ['connector1', 'connector0'], S_COL[k] + 1, 'B')
    # v4: Wi-Fi block in the upper half of the breadboard (rows F..J, which the sensors do not use)
    plug_row(J8, ['connector0', 'connector1'], 31, 'F')
    plug_row(C[0], ['connector0', 'connector1'], 34, 'F')
    plug_row(U2, ['connector0', 'connector1', 'connector2'], 37, 'F')
    plug_row(C[1], ['connector0', 'connector1'], 41, 'F')
    plug_row(C[2], ['connector0', 'connector1'], 44, 'F')
    plug_row(C[3], ['connector0', 'connector1'], 47, 'F')
    R8.place_by('breadboardView', 'connector1', bbx(50, 'F'))                  # 7.62 mm = 3 columns between the legs
    plugs += [(R8, 'connector1', 'pin50F'), (R8, 'connector0', 'pin53F')]
    plug_row(U3, [E[n] for n, _, _ in ESP_PINS], 55, 'F')                      # GND GPIO2 GPIO0 RXD TXD EN RST 3V3 in columns 55..62
    plug_row(R7, ['connector1', 'connector0'], 58, 'E')                        # lower half, free columns right of S6
    col_of = {(p.title, c): int(h[3:-1]) for p, c, h in plugs}
    COLN = lambda part, cid: col_of[(part.title, cid)]
    RED, BLK, YEL, BLU, GRN, ORG, PUR = '#cc1414', '#404040', '#ffe24d', '#418dd9', '#47cc79', '#ef6100', '#b673e6'
    bb_wires = []

    def bbw(pts, start, end, color, label):
        bb_wires.append({'pts': pts, 'start': start, 'end': end, 'color': color, 'label': label})

    def to_rail(part, cid, rail, color, row='A'):
        c = COLN(part, cid)
        h = rail_col(rail, c)
        bbw([bbx(c, row), bb_hole(h)], ('BB', 'pin%d%s' % (c, row)), ('BB', h), color, '%s %s' % (part.title, part.conn[cid]['name']))
    # rails: X (inner, y=136.8) = GND, W (outer, y=144) = VDD
    for part, cid in [(J7, 'connector0'), (TSL, T['VIN']), (ADS, A['VDD'])] + [(s, 'connector0') for s in S]:
        to_rail(part, cid, 'W', RED)
    for part, cid in [(J7, 'connector1'), (TSL, T['GND']), (ADS, A['GND']), (ADS, A['ADDR'])] + [(s, 'connector1') for s in S]:
        to_rail(part, cid, 'X', BLK)
    # v4 rails in the upper half: Z (outer) = 5 V, Y (inner) = GND (DK GND P1 pin 2); ESP3V3 and the ESP signals by jumper wires
    PINK, CYAN, BRN = '#ff69b4', '#00bcd4', '#8b5a2b'
    for part, cid in [(J8, 'connector0'), (C[0], 'connector0'), (U2, 'connector0')]:
        to_rail(part, cid, 'Z', PINK, 'J')
    for part, cid in [(J8, 'connector1'), (C[0], 'connector1'), (U2, 'connector2'), (C[1], 'connector1'), (C[2], 'connector1'),
                      (C[3], 'connector1'), (U3, E['GND'])]:
        to_rail(part, cid, 'Y', BLK, 'J')
    gh2 = rail_col('Y', 26)
    bbw([DK.scene('breadboardView', dk_cid('P1', 2)), bb_hole(gh2)], D('P1', 2), ('BB', gh2), BLK, 'DK GND P1-2 -> top GND rail')
    yJ = bbx(1, 'J')[1]
    chain = [(U2, 'connector1'), (C[1], 'connector0'), (C[2], 'connector0'), (C[3], 'connector0'), (R8, 'connector0'), (U3, E['3V3'])]
    for i, ((pa, ca), (pb, cb)) in enumerate(zip(chain, chain[1:])):
        c0, c1 = COLN(pa, ca), COLN(pb, cb)
        yl = yJ - (7 if i % 2 == 0 else 12)
        p0, p1 = bbx(c0, 'J'), bbx(c1, 'J')
        bbw([p0, (p0[0], yl), (p1[0], yl), p1], ('BB', 'pin%dJ' % c0), ('BB', 'pin%dJ' % c1), CYAN, 'ESP3V3 %s -> %s' % (pa.title, pb.title))
    for (pa, ca), (pb, cb), yl, color, lab in (((R8, 'connector1'), (U3, E['EN']), yJ - 17, BRN, 'ESP EN <- R8'),
                                               ((U3, E['TXD']), (R7, 'connector0'), yJ - 22, GRN, 'ESP TXD -> R7')):
        c0, c1 = COLN(pa, ca), COLN(pb, cb)
        r1 = 'D' if pb is R7 else 'J'
        p0, p1 = bbx(c0, 'J'), bbx(c1, r1)
        pts = [p0, p1] if pb is R7 else [p0, (p0[0], yl), (p1[0], yl), p1]
        bbw(pts, ('BB', 'pin%dJ' % c0), ('BB', 'pin%d%s' % (c1, r1)), color, lab)
    for hdr_n, part, cid, color, lab in ((9, U3, E['RST'], ORG, 'DK P2.06 -> ESP RST'), (11, U3, E['RXD'], YEL, 'DK P2.08 -> ESP RXD'),
                                         (13, R7, 'connector1', PUR, 'ESP TXD (R7 1k) -> DK P2.10')):
        c = COLN(part, cid)
        row = 'D' if part is R7 else 'J'
        bbw([DK.scene('breadboardView', dk_cid('P2', hdr_n)), bbx(c, row)], D('P2', hdr_n), ('BB', 'pin%d%s' % (c, row)), color, lab)
    # DK GND (P1 pin 19) -> GND rail, DK VDD -> J7 pin 1 (the flying lead)
    gh = rail_col('X', 58)
    bbw([DK.scene('breadboardView', dk_cid('P1', 19)), bb_hole(gh)], D('P1', 19), ('BB', gh), BLK, 'DK GND P1-19')
    bbw([DK.scene('breadboardView', dk_cid('P6', 2)), bbx(COLN(J7, 'connector0'), 'D')], D('P6', 2),
        ('BB', 'pin%dD' % COLN(J7, 'connector0')), RED, 'DK VDD -> J7 VDD IN (flying lead)')
    # I2C: DK -> TSL strips, TSL strips -> ADS strips
    for nm, hdr_n, color, r_dk, r_link in (('SCL', P1_SCL, YEL, 'D', 'C'), ('SDA', P1_SDA, BLU, 'D', 'B')):
        ct, ca = COLN(TSL, T[nm]), COLN(ADS, A[nm])
        bbw([DK.scene('breadboardView', dk_cid('P1', hdr_n)), bbx(ct, r_dk)], D('P1', hdr_n), ('BB', 'pin%d%s' % (ct, r_dk)), color, 'DK P1.%d -> TSL %s' % (hdr_n - 3, nm))
        ylane = bbx(1, 'A')[1] + (0.25 if nm == 'SCL' else 0.35) * 90
        p0, p1 = bbx(ct, r_link), bbx(ca, r_link)
        bbw([p0, (p0[0], ylane), (p1[0], ylane), p1], ('BB', 'pin%d%s' % (ct, r_link)), ('BB', 'pin%d%s' % (ca, r_link)), color, 'TSL %s -> ADS %s' % (nm, nm))
    # analog: S2..S5 AOUT -> A0..A3 (lanes below the breadboard), S1 -> P1.13, S6 -> P1.06
    for k in range(4):
        cs, ca = COLN(S[k + 1], 'connector2'), COLN(ADS, A['AIN%d' % k])
        ylane = bbx(1, 'A')[1] + (0.55 + 0.1 * k) * 90
        p0, p1 = bbx(cs, 'D'), bbx(ca, 'D')
        bbw([p0, (p0[0], ylane), (p1[0], ylane), p1], ('BB', 'pin%dD' % cs), ('BB', 'pin%dD' % ca), GRN, 'S%d AOUT -> ADS A%d' % (k + 2, k))
    for s, hdr_n, color in ((S[0], P1_S1, ORG), (S[5], P1_S6, PUR)):
        cs = COLN(s, 'connector2')
        bbw([DK.scene('breadboardView', dk_cid('P1', hdr_n)), bbx(cs, 'D')], D('P1', hdr_n), ('BB', 'pin%dD' % cs), color,
            'DK P1.%02d -> %s AOUT' % (hdr_n - 3, s.title))

    # ---------------- Schematic ----------------
    DK.pos['schematicView'] = inch(0, 0)
    place_sch = {TSL: (4.0, 0.3), ADS: (4.0, 1.9), J7: (4.0, 4.3),
                 J8: (-8.6, 0.5), C[0]: (-7.4, 0.5), U2: (-6.2, 0.5), C[1]: (-4.6, 0.5), C[2]: (-3.6, 0.5), C[3]: (-2.6, 0.5),
                 R8: (-6.0, 2.6), U3: (-4.6, 3.0), R7: (-2.2, 4.8)}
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
    new_gnd = [(J8, 'connector1'), (U2, 'connector2'), (U3, E['GND'])] + [(c, 'connector1') for c in C]
    NETS_SCH = dict(NETS)                       # the Wi-Fi block sits left of the DK: its GND goes to P2 pin 2 (same GND bus as P1 pin 19)
    NETS_SCH['GND'] = [m for m in NETS['GND'] if m not in new_gnd]
    NETS_SCH['GND_L'] = [D('P2', 2)] + new_gnd
    router = SchRouter((-100, -6, 100, 70), blocked)
    term_nodes = {}
    for net, members in NETS_SCH.items():
        for p, cid in members:
            term_nodes[(p.title, cid)] = G(p.scene('schematicView', cid))
    order = ['SCL', 'SDA', 'P1.13_S1', 'P1.06_S6', 'A0_S2', 'A1_S3', 'A2_S4', 'A3_S5',
             'ESP_RST (P2.06)', 'ESP_RXD (P2.08)', 'nRF_RX (P2.10)', 'ESP_TXD', 'ESP_EN', 'ESP3V3', '5V', 'GND_L', 'GND', 'VDD']
    assert set(order) == set(NETS_SCH), set(NETS_SCH) ^ set(order)
    sch_segments = {}
    for net in order:
        members = NETS_SCH[net]
        tree = {term_nodes[(members[0][0].title, members[0][1])]}
        for p, cid in members[1:]:
            t0 = term_nodes[(p.title, cid)]
            path = router.route(net, [t0], tree, escape_of[(p.title, cid)])
            if path is None:
                raise SystemExit('schematic: cannot route %s to %s.%s' % (net, p.title, cid))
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
                              'start': [(by_title[t], c) for t, c in term_at.get(a, []) if (by_title[t], c) in NETS_SCH[net]],
                              'end': [(by_title[t], c) for t, c in term_at.get(b, []) if (by_title[t], c) in NETS_SCH[net]]})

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
