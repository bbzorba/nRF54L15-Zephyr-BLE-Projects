#!/usr/bin/env python3
"""Calibrate HW390 capacitive soil-moisture sensors one after another on P1.13.

The DK runs the moisture_calibration firmware, which prints "CAL mv=..." 4x per
second. Every sensor is measured on the same pin (P1.13). For each one you say
which plant-tracker header it will live on (S1..S6); the script records its
dry (air) and wet (water) AOUT voltage and writes

  calibration/moisture_cal.json   all sensors calibrated so far (kept between runs)
  calibration/moisture_cal.h      the same as C arrays for ble_plant_tracker

A phase is done when the reading is stable: the last 8 s within 25 mV and the
mean no longer drifting (< 6 mV between the two 4 s halves), after a minimum
settling time (dry 15 s, wet 30 s; capacitive sensors creep after going into
water). Expect ~1.5-2.5 min per sensor including the swap.

POWER-OFF AWARE (default): between sensors the script waits until the DK goes
OFF (its stream stops, or the COM port vanishes when USB is unplugged) and
comes back ON (BOOT line / stream resumes) before it accepts the next sensor.
If the stream stops during a measurement, that phase starts again.
--hot-swap skips the power cycle (not recommended, see the README).

Usage (Windows Python with pyserial, DK application console = COM24):
  py -3 moisture_calib.py COM24
  py -3 moisture_calib.py COM24 --probe     # no questions: wait for a stable reading, print it, exit
"""
import argparse
import collections
import datetime
import json
import os
import re
import statistics
import sys
import threading
import time

try:
    import serial
except ImportError:
    sys.exit('pyserial is missing: py -3 -m pip install pyserial')

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(APP_DIR, 'calibration')
JSON_PATH = os.path.join(OUT_DIR, 'moisture_cal.json')
HDR_PATH = os.path.join(OUT_DIR, 'moisture_cal.h')
HEADERS = ['S1', 'S2', 'S3', 'S4', 'S5', 'S6']

WINDOW_S, HALF_S = 8.0, 4.0
MAX_SPREAD_MV, MAX_DRIFT_MV = 25, 6
MIN_SETTLE_S = {'dry': 15.0, 'wet': 30.0}
TIMEOUT_S = 180.0
OFF_GAP_S = 2.0               # no sample for this long = board off (or reset)
DRY_RANGE, WET_RANGE, MIN_SPAN = (1500, 3300), (400, 2300), 500
HOT_UNPLUG_JUMP_MV = 400      # reading jumps this much while powered = sensor pulled live?

CAL_RE = re.compile(r'CAL mv=(-?\d+) raw=(-?\d+)')

BAR = '=' * 62


class Node:
    """Serial reader thread: samples plus events (port_up, port_lost, boot, err)."""

    def __init__(self, port):
        self.port = port
        self.samples = collections.deque(maxlen=4000)   # (t, mv)
        self.events = collections.deque(maxlen=200)      # (t, kind)
        self.lock = threading.Lock()
        self.connected = False
        threading.Thread(target=self._run, daemon=True).start()

    def _event(self, kind):
        with self.lock:
            self.events.append((time.time(), kind))

    def _run(self):
        while True:
            try:
                s = serial.Serial(self.port, 115200, timeout=0.3)
            except (serial.SerialException, OSError):
                time.sleep(0.5)
                continue
            self.connected = True
            self._event('port_up')
            try:
                buf = b''
                while True:
                    buf += s.read(256)
                    while b'\n' in buf:
                        line, buf = buf.split(b'\n', 1)
                        self._line(line.decode('utf-8', 'replace').strip())
            except (serial.SerialException, OSError):
                pass
            self.connected = False
            self._event('port_lost')
            try:
                s.close()
            except Exception:
                pass
            time.sleep(0.5)

    def _line(self, line):
        m = CAL_RE.search(line)
        if m:
            with self.lock:
                self.samples.append((time.time(), int(m.group(1))))
        elif 'CAL BOOT' in line:
            self._event('boot')
        elif 'CAL err' in line:
            self._event('err')

    def sample_age(self):
        with self.lock:
            return time.time() - self.samples[-1][0] if self.samples else 1e9

    def last_mv(self):
        with self.lock:
            return self.samples[-1][1] if self.samples else None

    def window(self, seconds):
        now = time.time()
        with self.lock:
            return [(t, mv) for t, mv in self.samples if t >= now - seconds]

    def events_since(self, t0):
        with self.lock:
            return [k for t, k in self.events if t >= t0]

    def is_on(self):
        return self.connected and self.sample_age() < OFF_GAP_S


def wait_on(node, why=''):
    """Block until the DK streams samples."""
    if node.is_on():
        return
    print('  Waiting for the DK to stream samples%s (power ON, moisture_calibration firmware) ...'
          % why, flush=True)
    while not node.is_on():
        time.sleep(0.2)
    print('  DK is on.', flush=True)


def measure(node, phase):
    """Collect until stable; restart if the power goes off. Returns the median mV."""
    wait_on(node)
    t0 = time.time()
    last_print = 0
    while True:
        time.sleep(0.25)
        now = time.time()
        if not node.is_on():
            print('\n  ! The DK stopped (power off/reset) during the %s phase.' % phase, flush=True)
            print('    Make sure the sensor is in place, power the DK on; the %s phase restarts.' % phase)
            wait_on(node)
            t0 = time.time()
            continue
        w = node.window(WINDOW_S)
        mvs = [mv for t, mv in w if t >= t0]
        a = [mv for t, mv in w if t0 <= t < now - HALF_S]
        b = [mv for t, mv in w if t >= now - HALF_S]
        el = now - t0
        spread = (max(mvs) - min(mvs)) if mvs else 0
        drift = abs(statistics.mean(b) - statistics.mean(a)) if a and b else 999
        if now - last_print >= 1.0 and mvs:
            print('\r  %s: %5d mV   spread %3d mV  drift %5.1f mV  %3.0f s   '
                  % (phase, mvs[-1], spread, min(drift, 999), el), end='', flush=True)
            last_print = now
        full = el >= WINDOW_S and len(mvs) >= WINDOW_S * 3
        if el >= MIN_SETTLE_S[phase] and full and spread <= MAX_SPREAD_MV and drift <= MAX_DRIFT_MV:
            v = int(statistics.median(mvs))
            print('\n  %s reading stable: %d mV' % (phase, v), flush=True)
            return v
        if el >= TIMEOUT_S and mvs:
            v = int(statistics.median(mvs))
            print('\n  ! %s did not settle within %d s (spread %d mV); using the median %d mV'
                  % (phase, TIMEOUT_S, spread, v), flush=True)
            return v


def power_cycle(node, hot_swap):
    """Between sensors: wait for DK off, then on again (sensor swapped while unpowered)."""
    if hot_swap:
        input('\n>>> Swap the sensor now (board powered - risky), then press Enter ... ')
        wait_on(node)
        return
    print('\n>>> Now: 1) switch the DK OFF (POWER switch, or unplug its USB cable)')
    print('         2) swap the sensor (AOUT -> P1.13, GND -> GND, VCC -> VDD 3.3 V)')
    print('         3) switch the DK back ON. The script follows by itself.', flush=True)
    ref = node.last_mv()
    warned = False
    while node.is_on():
        mv = node.last_mv()
        if not warned and ref is not None and mv is not None and abs(mv - ref) > HOT_UNPLUG_JUMP_MV:
            print('  ! The reading jumped %d -> %d mV while the DK is ON: was the sensor pulled live?'
                  % (ref, mv))
            print('    Switch the DK OFF before touching the sensor.', flush=True)
            warned = True
        time.sleep(0.2)
    t_off = time.time()
    print('  DK is OFF - swap the sensor now.', flush=True)
    while not node.is_on():
        time.sleep(0.2)
    off_s = time.time() - t_off
    booted = 'boot' in node.events_since(t_off) or 'port_up' in node.events_since(t_off)
    print('  DK is ON again (off for %.0f s%s).' % (off_s, '' if booted else ', no boot line seen'), flush=True)
    if off_s < 1.0:
        print('  ! That was very short - was it really switched off? Continuing anyway.')
    time.sleep(1.5)   # let the new sensor's output settle a little


def load():
    if os.path.exists(JSON_PATH):
        with open(JSON_PATH) as fh:
            return json.load(fh)
    return {}


def save(cal):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(JSON_PATH, 'w') as fh:
        json.dump(cal, fh, indent=2, sort_keys=True)
    dry = [cal.get(h, {}).get('dry_mv', 0) for h in HEADERS]
    wet = [cal.get(h, {}).get('wet_mv', 0) for h in HEADERS]
    txt = ('/*\n'
           ' * Per-header soil-moisture calibration (AOUT millivolts), plant-tracker headers S1..S6.\n'
           ' * Generated by applications/moisture_calibration/tools/moisture_calib.py (%s).\n'
           ' * 0 = not calibrated: use the defaults MOIST_DRY_MV / MOIST_WET_MV.\n'
           ' */\n'
           '#ifndef MOISTURE_CAL_H_\n#define MOISTURE_CAL_H_\n\n'
           '#define MOIST_CAL_DRY_MV { %s }\n#define MOIST_CAL_WET_MV { %s }\n\n#endif\n'
           % (datetime.date.today().isoformat(), ', '.join(map(str, dry)), ', '.join(map(str, wet))))
    with open(HDR_PATH, 'w', newline='\n') as fh:
        fh.write(txt)


def ask_header(cal):
    while True:
        h = input('\nWhich plant-tracker header will THIS sensor go on (S1..S6, Enter = finish)? ').strip().upper()
        if h in ('', *HEADERS):
            if h in cal:
                print('  (replaces the old %s calibration: dry %d, wet %d mV)' % (h, cal[h]['dry_mv'], cal[h]['wet_mv']))
            return h
        print('  Please type S1, S2, S3, S4, S5 or S6.')


def calibrate_one(node):
    while True:
        input('\n[1/2] DRY: wipe the sensor dry and hold it in the AIR (do not touch the sensing part).\n'
              '      Press Enter to start ... ')
        dry = measure(node, 'dry')
        input('\n[2/2] WET: put it in a glass of WATER up to the line (the electronics stay dry).\n'
              '      Press Enter to start ... ')
        wet = measure(node, 'wet')
        problems = []
        if not DRY_RANGE[0] <= dry <= DRY_RANGE[1]:
            problems.append('dry %d mV outside %d..%d' % ((dry,) + DRY_RANGE))
        if not WET_RANGE[0] <= wet <= WET_RANGE[1]:
            problems.append('wet %d mV outside %d..%d' % ((wet,) + WET_RANGE))
        if dry - wet < MIN_SPAN:
            problems.append('dry-wet span only %d mV (< %d)' % (dry - wet, MIN_SPAN))
        if not problems:
            return dry, wet
        print('\n  ! Implausible: %s. Check the wiring / the sensor.' % '; '.join(problems))
        if input('  Enter = repeat this sensor, s = save anyway: ').strip().lower() == 's':
            return dry, wet


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('port', nargs='?', default='COM24')
    ap.add_argument('--hot-swap', action='store_true', help='swap sensors without powering the DK off (risky)')
    ap.add_argument('--probe', action='store_true', help='measure the attached sensor once (dry rules), print, exit')
    args = ap.parse_args()

    node = Node(args.port)
    if args.probe:
        v = measure(node, 'dry')
        print('PROBE %d mV' % v)
        return

    cal = load()
    print(BAR)
    print(' Soil-moisture sensor calibration on %s (sensor AOUT on P1.13)' % args.port)
    print(' Power-off aware: %s' % ('NO (--hot-swap)' if args.hot_swap else 'yes - switch the DK off for every swap'))
    print(BAR)
    if cal:
        print('Already calibrated: ' + ', '.join('%s (dry %d, wet %d mV)' % (h, v['dry_mv'], v['wet_mv'])
                                              for h, v in sorted(cal.items())))
    wait_on(node)
    first = True
    while True:
        if not first:
            power_cycle(node, args.hot_swap)
        first = False
        h = ask_header(cal)
        if not h:
            break
        t0 = time.time()
        dry, wet = calibrate_one(node)
        cal[h] = {'dry_mv': dry, 'wet_mv': wet, 'date': datetime.datetime.now().isoformat(timespec='seconds')}
        save(cal)
        print('\n' + BAR)
        print('   SENSOR CALIBRATED!   header %s: dry %d mV, wet %d mV  (%.0f s)' % (h, dry, wet, time.time() - t0))
        print('   Label it "%s". You can switch to the next sensor.' % h)
        print(BAR, flush=True)
        if input('\nCalibrate another sensor? (Enter = yes, n = finish) ').strip().lower() == 'n':
            break
    print('\nDone. Calibrated: %s' % (', '.join(sorted(cal)) or 'none'))
    print('Results: %s\n         %s' % (JSON_PATH, HDR_PATH))


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nAborted (results of finished sensors are saved).')
