# nRF54L15 DK sensor shield v2.4 (Fritzing)

> **BLE-only project.** Shield for the nRF54L15 DK plant node (no Wi-Fi module; the Wi-Fi variant of this app was
> deleted). v2.4 (2026-12-20) adds an MQ-2 gas sensor and puts the TSL2591 flat again; the section "v2.4" below
> describes it, "Wire it today on the existing v2.3 shield" shows how to add the MQ-2 to a v2.3 board without
> reprinting. Since the VDD fix (2026-12-20) the shield takes **both supplies from bottom sockets**: 3.3 V VDD from DK **P6**
> (1x3, the DK's P6 jumper comes off) and 5 V from DK **P31** (2x2); J7/J8 are test points only. The older sections (v2.3 and below) are kept as history; where they differ, v2.4 wins.

## Order these files (Gerber check 2026-12-20)

- **AISLER: upload `nRF54L15_DK_sensor_shield.fzz` directly** (AISLER runs Fritzing's own export on it). The .fzz is
  self-contained: all 20 custom parts (fzp + SVGs) are bundled; the only other modules are Fritzing core (rectangular
  2-layer PCB, holes, wires, breadboard). Its export was checked: `gerbers/` is exactly Fritzing 0.9.3b `-gerber` output
  of this file, and `tools/check_gerbers.py` passes on it (below). Compare AISLER's preview with
  `images/nRF54L15_DK_sensor_shield_pcb.png`: 2 copper layers, 0 vias, 117.0 x 63.5 mm, 6 non-plated 3.2 mm holes.
  `nRF54L15_DK_sensor_shield_gerbers.zip` is the same board as Gerbers (reference / other fabs).
- `tools/check_gerbers.py` checks these manufactured files independently: it rebuilds the copper netlist from the
  Gerber flashes/traces plus the drill file and compares it with the expected nets. Result: 124 plated holes, all with
  pads on both layers; 12/12 nets complete, no shorts; minimum copper clearance 0.496 mm; annular ring 0.35 mm; drills
  1.0 mm (pins) and 3.2 mm (mounting); copper >= 0.5 mm from every mounting hole. A mutation test (one trace removed,
  one short added) is caught.
- GND reaches the DK through **two** DK GND pins, P1 pin 2 (MQ-2, J7, J8) and P1 pin 19 (sensors, ADS1115, TSL2591,
  divider). The DK ground plane joins them, so this is one net; both P1 GND socket pins must be soldered.
- **Do not re-save the sketch in the Fritzing GUI before ordering.** Fritzing 0.9.3b drops the top-layer trace-to-pad
  links of these generated parts from its model when it saves (the copper it exports stays identical: checked on a
  GUI-saved copy). Order from the zip.
- **C1 (100 nF) is optional; leave it out if you have none.** It only filters noise on the P1.06 ADC node. Firmware
  1.4.2 waits 5 ms after the MQ-2 presence probe so readings are also correct with C1 fitted. R7 10k / R8 20k are
  **required**: the MQ-2 runs on 5 V and its AO can reach ~5 V, the nRF pin takes at most VDD + 0.3 V (3.6 V).
- Before ordering, open `images/nRF54L15_DK_sensor_shield_pcb.svg` (true size, 117 mm wide) in Chrome/Edge, print it at
  **scale 100 %** (not "fit to page"), check 117 mm with a ruler, and push the paper over the DK's P1, P31 and P6 pins. The two P6 pins the shield bridges (left and
  middle, seen from the top with the USB-C edge on the left) must be the two that carry the DK's factory jumper.

## Review 2026-12-20 (independent check before ordering)

Done with a separate checker, `tools/review_check.py`, which imports neither the generator nor `check_fritzing.py`. It
rebuilds connectivity from geometry only (pad centres from the part SVGs, trace and wire coordinates; the `<connects>`
records are ignored) and compares it with a netlist written from the firmware pin map. A mutation test (MQ-2 header moved
by one pitch) is caught (opens, 5V-GND short, DO connected).

**Verified OK**
- Netlist = firmware: S1 -> P1.13 (P1 pin 16, AIN6); S2..S5 -> ADS1115 A0..A3; ADS1115 + TSL2591 on P1.12 SDA (pin 15) /
  P1.11 SCL (pin 14) = I2C22; ADDR -> GND (0x48), TSL2591 0x29; MQ-2 AO -> R7 10k -> P1.06 (pin 9, AIN2) node with R8 20k
  + R6 1M + C1 to GND; MQ-2 VCC5 = DK P5V0 only; all grounds common; TSL VIN / ADS VDD / S VCC on the 3.3 V VDD rail;
  no 5 V net touches any nRF pin or 3.3 V part. TSL 3Vo, INT, ADS ALERT and MQ-2 DO not connected. 12/12 nets in
  breadboard, schematic and PCB view.
- P1 header numbering vs the Nordic pin map (figure "nRF54L15 DK GPIO headers": lower row VDD:IO 00 02 .. 14 GND, upper
  row GND 01 03 .. 13 VDD:IO): P1.06 = pin 9 (lower row, column 5), P1.11 = pin 14 (upper, col. 7), P1.12 = pin 15
  (lower, col. 8), P1.13 = pin 16 (upper, col. 8).
- Mounting holes and header rows agree with the scaled Nordic figure within ~0.5 mm (eyeballed from a 641 px image, so not
  a substitute for a test fit); P31 rows lie on the P1 rows and the P31 right column is 6.3 mm from the P1 pin-1 column.
- Footprints: ADS1115 = Adafruit order VDD GND SCL SDA ADDR ALRT A0..A3, transposed footprint (= face down, body left of the
  column) correct; TSL2591 = Adafruit order VIN 3Vo GND SCL SDA INT, flat, face up, unmirrored; HW390 headers AOUT/GND/VCC;
  MQ-2 header VCC5/GND/DO/AO (common FC-22 order VCC GND DO AO). Silkscreen labels match the pads.
- Divider: (10k + 20k||1M) -> pin = 0.662 x AO, 5 V -> 3.31 V (< VDD + 0.3 = 3.6 V at VDD 3.3 V); identical to Kconfig
  `APP_GAS_DIV_TOP_OHM=10000`, `APP_GAS_DIV_BOTTOM_OHM=20000`, `APP_GAS_PULLDOWN_OHM=1000000` and `gas_logic.c`; SAADC gain
  1/4 (3.6 V full scale) covers it. No firmware change needed.
- Placement: MQ-2 body 42.6 mm from the TSL2591, 53.8 mm from the ADS1115, 12.2 mm from the nearest soil header; no copper
  under the MQ-2 keep-out; TSL2591 has nothing above it; nothing collides with the screw heads.

**Findings and fixes**
- **Major (fixed): 5 V feed impossible to fit.** v2.4 fed J8 from the DK P5V0 pin with a flying lead, but that pin is under
  the shield (11 mm gap; a Dupont housing is ~14 mm). Fix: a 2x2 female socket on the shield bottom mates with the DK's P31
  header; its pin 1 (P5V0) feeds the 5 V rail by a 0.6 mm bottom trace; pins 2..4 are unconnected pads (the KiCad template
  numbers them differently from Nordic). The J7/J8 GND trace was rerouted (y = 20.5, x = 48.6) so no copper passes the new
  socket pads. J8 is now a 5 V test point / fallback input.
- **Major (fixed, 2026-12-20 VDD fix): 3.3 V VDD lead impossible to fit.** J7 was fed by a wire from DK P6 pin 2, which is
  under the shield (11 mm gap, Dupont housing ~14 mm) and, worse, covered by the DK's P6 jumper. Fix, same as the 5 V feed:
  a **1x3 female socket (8.5 mm) on the shield bottom plugs onto DK P6**. Nordic (nRF54L15 DK HW UG v1.0.0, fig. "External
  VDDM supply"; nPM1304 EK UG connection table): **pin 1 = GND (right), pin 2 = VDD = VDD_nRF/VDDM, the nRF54L15 supply
  (middle), pin 3 = PMIC buck output (left)**; the DK jumper sits on pins 3-2. With the shield on, **the jumper is removed
  and the shield bridges pin 3 to pin 2** (0.6 mm bottom trace, carries the nRF + sensor current); pin 2/3 feed the VDD rail
  (bottom trace down x = 25.83 and west along y = 5.54 to J7, then on as before). Pin 1 is a socket pad only. J7 is now a
  VDD test point / fallback input. P6 is VDD_nRF, not VDD:IO (the buffered follower that also feeds the debugger; it left
  the TSL2591 unpowered on 2026-12-04) and never P5V0 (5 V would reach the nRF I2C pins through the module pull-ups).
- **P6 position (confidence: good, +-0.15 mm; verify by paper print).** No Nordic CAD file was used: the pads are measured
  on the vector drawing of the UG figure rendered at 1200 dpi (51.0 px/mm; P1 pitch 2.54 mm = 129.5 px), referenced to P1
  pin 1. The same drawing reproduces P1 pin 1 at 51.66/26.66 mm from the board edges (template 51.62/26.67), the board
  height 63.45 mm (63.5) and P31 pin 1 at x 42.72 (template 42.76). Result: **P6 pins at y = 2.91 mm, x = 25.83 (pin 3),
  28.37 (pin 2 VDD), 30.91 (pin 1)** in DK coordinates (old estimate 26.1/28.6/31.1, y 3.1). `review_check.py` checks the
  row order, the 2.54 mm pitch and the VDD pad within 0.2 mm of that position.
- **Resolved: P5V0 position.** The drawn "placeholder" (lower-left pin of P31) is correct: Nordic UG figure "nRF54L15 DK GPIO
  headers" (https://docs.nordicsemi.com/r/bundle/ug_nrf54l15_dk/page/ug/nrf54l15_dk/hw_desription/connector_if.html) shows the pin-1 circle and the
  "P5V0" label at the lower-left pin of P30/P31/P32; the KiCad template robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole has
  its VBUS pad at the same spot (DK 42.76, 26.64 mm).
- **Minor (fixed):** pad labels of the TSL2591 (0.7 mm), ADS1115 (0.8 mm), MQ-2 header (0.9 mm) and R1..R8/C1 (0.9 mm)
  raised to 1.0 mm (fab minimum). Long notes stay at 0.7..0.9 mm (cosmetic). No silkscreen text lies on a pad.
- **Minor (docs fixed):** the "wire it today on v2.3" section now names the lower-left pin and says how to connect under the
  shield (bare crimp contact or solder, no Dupont housing).

**Numbers after the fixes (P31 + P6 sockets):** 124 pads, 94 trace segments (55 top, 39 bottom), 0 vias, min copper
clearance between nets 0.750 mm (>= 0.3), copper >= 0.70 mm from the edge, >= 3.43 mm from a hole centre, closest foreign
pad to a DK male pin 4.83 mm (J7 to P6 pin 3). Both checkers: 12/12 nets in breadboard, schematic and PCB view.

**Remaining risks (check before / at assembly)**
1. **Paper-print test (before ordering):** print `images/nRF54L15_DK_sensor_shield_pcb.svg` at 100 % (check the 117.0 mm
   board width with a ruler), pierce the pad centres and lay it on the DK: the P1, P31 and **P6** pins and the six holes
   must line up. P6 is the one position taken from a drawing only (+-0.15 mm); a 1x3 socket tolerates that.
2. DK male headers P6, P31 and P1 must be the same height (standard 2.54 mm headers on the DK figure); all three sockets
   are 8.5 mm. Test-fit the bare shield with the three sockets before soldering anything else. **Remove the DK's P6 jumper
   first** (keep it: refit it whenever the DK runs without the shield, or the nRF54L15 has no supply).
3. Check 5.0 V between J8 5V and GND, and that P1.06 never exceeds 3.4 V with the MQ-2 in gas (DK VDD must be 3.3 V, not the
   1.8 V default, or the 3.31 V on P1.06 exceeds VDD + 0.3 V).
4. MQ-2 modules differ: wire by the module's own pin labels (VCC GND DO AO). Never connect AO straight to an nRF pin.
5. Hole diameter (3.2 mm) and the P5 position are still approximate; Fritzing's GUI DRC has not been run.
6. First power-up: measure **3.3 V between J7 VDD and GND** (Board Configurator VDD = 3.3 V) and 5.0 V on J8. If J7 reads
   0 V, the P6 socket does not make contact (the nRF54L15 is then unpowered too; nothing is damaged).

## v2.4: MQ-2 gas sensor, TSL2591 flat again (2026-12-20)

![PCB v2.4](images/nRF54L15_DK_sensor_shield_pcb.png)

**What changed against v2.3** (v2.3 files backed up in `.claude-notes/backup-shield-v2.3-20261220/`):

- **S6 soil header removed** (S1..S5 stay). P1.06 (AIN2) is now the **MQ-2 analog input**. New parts:
  **MQ2** 1x4 header (top to bottom **VCC5, GND, DO, AO**; DO is not connected), **R7 10k** (AO to the P1.06 node), **R8 20k**
  (node to GND), **C1 100 nF** optional (node to GND, ceramic), and the old **R6 1 MOhm** stays as a pull-down on the node
  (so an unplugged MQ-2 reads ~0 V = N/A). R8 and R6 are in parallel: 20k || 1M = 19.6k, so the pin sees
  AO x 19.6 / 29.6 = 0.662 x AO: **5 V -> 3.31 V**, 2.0 V (alarm) -> 1.32 V. The firmware uses the same numbers (Kconfig `APP_GAS_*`).
- **5 V from the DK through a 2x2 socket on P31 (review 2026-12-20):** a 2x2 2.54 mm **female socket on the bottom** of the
  shield (same type and height as the P1 socket, 8.5 mm) plugs onto the DK's **P31** male header. Only its **pin 1 = P5V0**
  (lower-left pin, x 42.76 / y 26.64 mm) is used: a 0.6 mm bottom trace carries the 5 V to J8 and on (top) to MQ2 VCC5
  (heater ~150 mA). Pins 2..4 are socket pads only (not connected on the shield). 5 V reaches nothing else on the board.
  The former flying lead to the P5V0 pin is gone: that pin sits under the shield, where a Dupont housing (~14 mm) does not fit
  into the 11 mm gap between the boards.
- **3.3 V VDD from the DK through a 1x3 socket on P6 (VDD fix 2026-12-20):** a 1x3 2.54 mm **female socket on the bottom**
  (8.5 mm, like the P1/P31 sockets) plugs onto DK **P6** at x 25.83 / 28.37 / 30.91, y 2.91 mm. Pin 2 (middle) = DK VDD
  (VDD_nRF), pin 3 (left, PMIC buck) is bridged to pin 2 on the shield, which replaces the DK's P6 jumper (**take the
  jumper off before plugging the shield on; refit it when the shield is off**). Pin 1 (right, GND) is not connected.
  **J7 "VDD TEST"** (1x2: GND, VDD) is the VDD test point; fallback only if the P6 socket is not fitted: keep the DK jumper
  on and solder a wire from the **P6 pin 2 solder joint on the DK underside** to J7 pin 1 (no Dupont housing fits).
- **J8 "5V TEST"** (1x2: 5V, GND) next to the MQ-2 header: test point of the 5 V rail (measure 5.0 V here after plugging the
  shield on). Fallback only if the P31 socket is not fitted: wire J8 pin 1 to the DK P5V0 pin. Never feed an external 5 V
  into J8 while the DK is powered (it would back-feed the DK's 5 V rail).
- **DK P5V0 pin (resolved 2026-12-20):** the Nordic nRF54L15 DK User Guide (Connector interface, table for P30, P31, P32) gives
  **pin 1 = P5V0 from the PMIC, pins 2 and 4 = GND, pin 3 = do not connect**, and its figure "nRF54L15 DK GPIO headers" shows the
  pin-1 circle and the **"P5V0" silkscreen label at the lower-left pin** of each 2x2 header ("GND" at the top left), the same
  convention as P0..P2 (pin 1 VDD:IO lower left). The community KiCad template (robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole)
  has its VBUS pad at the same position. Still: before the first power-up, check 5.0 V between J8 5V and GND.
- **TSL2591 flat again** (parallel to the board, component side **up**, sensor chip facing away from the board, nothing above
  it): 1x6 header pads at y = 17.0 mm, x = 88.0 .. 100.7 mm; top view, **left to right VIN 3Vo GND SCL SDA INT** (silkscreen
  labels above the pads, the module outline 25.4 x 17.78 mm lies north of the pads: x 81.7..107.1, y 1.8..19.5 mm). Solder it
  on a straight 1x6 header (module resting on the plastic, ~2.5 mm above the board); the pins go down through the shield.
- **Sensors placed apart.** Distances between module bodies (keep-out rectangles; checked by `check_fritzing.py`):

| Pair | Distance |
|---|---|
| MQ-2 (heater, can ~18 mm high) <-> TSL2591 | **42.6 mm** (MQ-2 far left, TSL2591 top right) |
| MQ-2 <-> ADS1115 body | **53.8 mm** |
| MQ-2 <-> nearest soil header pad (S1) | **12.2 mm** |
| TSL2591 <-> ADS1115 body | 6.6 mm (TSL2591 moved up by 2 mm; only its own pads under it) |

- **MQ-2 keep-out:** a 32 x 22 mm rectangle (x 7.5..39.5, y 26..48 mm, dashed on the silkscreen) is reserved for the typical
  MQ-2 breakout (32 x 22 mm, sensor can ~18 mm high, heater hot: 150 mA x 5 V = 0.75 W). No pad or trace lies under it. The
  header is on its left; connect module and header with jumper wires or plug the module in with a right-angle header.
  The divider R7/R8/R6/C1 stands below the keep-out (y 52..55 mm), so the hot can does not sit above the resistors.
- **Routing (still 0 vias):** VDD: P6 pin 2 -> pin 3 (bridge, y = 2.91) -> down x = 25.83 -> west along y = 5.54 to J7
  (bottom), then J7 VDD runs along y = 8.9 mm and the left edge (x = 2.0 mm) to S1 VCC (instead of x = 21);
  the P1.06 node leaves the divider on the top layer along y = 52.2 mm, up x = 47.5 mm and along y = 30.5 mm into P1 pin 9;
  the divider GND joins S1's GND pad; J8 GND / MQ-2 GND join the J7 GND trace, which runs along y = 20.5 mm and down
  x = 48.6 mm into P1 pin 2 (clear of the P31 socket); 5 V: P31 pin 1 -> x = 40.8 -> y = 23.04 (bottom) -> J8 -> MQ2 VCC5 (top);
  VDD for the TSL2591/ADS1115 runs up the right edge (x = 114.5) and along y = 14.5 mm. TSL2591 SCL on the top layer
  (y = 19.5), SDA on the bottom layer.
- **Checks:** `python3 gen_fritzing.py && python3 check_fritzing.py && python3 review_check.py && python3 render_previews.py`
  (in `tools/`): **12/12 nets complete in breadboard, schematic and PCB view** (both checkers), 94 trace segments (55 top,
  39 bottom), **0 vias**, min copper clearance between nets 0.750 mm, copper >= 0.70 mm from the board edge, closest DK male
  pin under a foreign shield pad 4.83 mm, closest copper to a mounting-hole centre 3.43 mm (keep-out 3.3), all module-spacing
  and keep-out checks pass, 0 dangling wire ends. Fritzing's interactive DRC is not run.
- **Breadboard view:** the MQ-2 is drawn as the real module (22 x 32 mm blue board, metal sensor can, standing on its 4-pin
  header, pins VCC5 GND DO AO; `mq2_module_bb()` in `tools/gen_fritzing.py`), top right above S5/J8. MQ2 header on strips 53..56, R8 / R6 / C1 flat from GND strip 54 to the node strip 59, R7 flat from the
  AO strip 56 to the node strip 59, J8 on strips 61/62; leads DK P5V0 (P31 pin 1; the P31 socket on the PCB) -> J8 and
  DK P1.06 -> node strip.
- **BOM changes:** minus 1x S6 header; plus 1x **2x2 2.54 mm female socket, 8.5 mm (P31, bottom)**, 1x **1x3 2.54 mm
  female socket, 8.5 mm (P6, bottom; VDD fix)**, 1x 1x4 header (MQ-2),
  1x 1x2 header (J8), 1x 10k, 1x 20k, 1x 100 nF (optional), 1x MQ-2 module. Resistors 1/4 W or 1/8 W axial, mounted standing.

**Never connect AO directly to P1.06 or to any nRF pin.** AO swings up to 5 V; the nRF54L15 pin tolerates only VDD + 0.3 V
(3.6 V max) and would be damaged. Always through R7 10k with R8 20k to GND. VCC5 must never touch VDD, the S headers' VCC
pins or the ADS1115/TSL2591 supply (3.3 V parts).

## Wire it today on the existing v2.3 shield (no reprint)

**VDD on a v2.3 board (no P6 socket):** J7 still needs a lead to DK P6 pin 2 (middle pin of the 1x3 "VDDM CURRENT
MEASURE" header at the top edge). That pin is under the shield and under the DK's P6 jumper, so a Dupont lead cannot be
plugged on: keep the jumper on and **solder the wire to the P6 pin 2 solder joint on the DK underside**, lead it round the
board edge to J7 pin 1 and measure 3.3 V on J7 before connecting sensors. Never VDD:IO, never P5V0.

On the v2.3 board the former **S6 header** (pins top to bottom AOUT, GND, VCC at x = 81.25 mm) feeds P1.06 and already has the
**1 MOhm R6** pull-down from its AOUT pad to GND. Use that header, but **leave its VCC pin empty (it is 3.3 V VDD)**:

| From | To |
|---|---|
| MQ-2 **VCC** | DK **P5V0** = the **lower-left pin** of one of the 2x2 headers P30 / P31 / P32 (labelled "P5V0" on the DK silkscreen; 5.0 V, check with a multimeter against GND first; the other three pins are GND, GND and "do not connect"). The pins are **under the shield** and the gap is only ~11 mm, so a Dupont housing (~14 mm) does not fit: use a bare female crimp contact with heat-shrink (no housing) or solder the wire to the pin base, fit it **before** the shield goes on and lead the wire out sideways; it must not touch anything else. |
| MQ-2 **GND** | S6 header **GND** pin (middle pin) |
| MQ-2 **AO** | one end of a **10k** resistor |
| other end of the 10k | S6 header **AOUT** pin (top pin, = P1.06) |
| **20k** resistor | between the S6 **AOUT** pin and the S6 **GND** pin |
| 100 nF (optional) | between the S6 AOUT pin and the S6 GND pin |
| MQ-2 **DO** | not connected |

Both resistor ends meeting the S6 AOUT pin: twist/solder them together with the jumper to the pin, or use a mini breadboard
node. Check before powering: **S6 AOUT to GND = 19.6k (20k || 1M)** with the module unplugged, and with
a multimeter that the S6 AOUT pin is **never above 3.4 V** when the module is powered (AO 5 V -> 3.31 V). The firmware needs
the P1.06 flow-control note below (RTS/CTS switch off in the Board Configurator). Firmware 1.4.0 reads it as the gas sensor.

**v2** (this file, `nRF54L15_DK_sensor_shield.fzz`): board outline = DK outline, **117.0 x 63.5 mm**, 6 mounting
holes, 6x 1 MOhm pull-downs. The old v1 design files (62.5 x 35.5 mm) were removed on 2026-12-20 (user decision; they
remain in git history); the v1 text below still applies to pin choices, assumptions and sources unless this section says
otherwise.

![PCB v2](images/nRF54L15_DK_sensor_shield_pcb.png)

## v2.3: TSL2591 upright on the top edge (2026-12-12; replaced by the flat TSL2591 in v2.4)

- **TSL2591 stands upright** on the top board edge, top right (pads at y = 4.5 mm, x = 86.0..98.7 mm), sensor face
  **towards the top edge** (outwards). Solder it with a right-angle header or bend the straight header 90 degrees.
  Top view, **left to right: INT SDA SCL GND 3Vo VIN** (silkscreen labels under the pads). The silkscreen bar
  between the pads and the edge is where the standing module goes (a short tick marks the sensor-chip side); the
  module body (25.4 mm wide, x 79.7..105.1) stays clear of the screw at (113.1, 5).
- **Routing, still no vias:** SCL (top) and SDA (bottom) drop straight down to the same P1 / ADS1115 lanes as
  before; TSL GND (top) runs along y = 12 into the ADS GND strap (x = 111). VDD no longer runs along y = 9 from
  J7: J7 feeds S1..S6 as before and the S6 VCC continues along the bottom edge and up the right edge
  (x = 114.5, bottom) to y = 9, into TSL VIN and down to the ADS VDD.
- Breadboard and schematic unchanged. Checks: 10/10 nets in all three views, 72 trace segments, 0 vias,
  min clearance 0.851 mm, copper 3.7 mm from the nearest hole centre, all pass.
- v2.2 files (fzz, parts, tools, images) backed up in `.claude-notes/backup-shield-v2.2-20261212/`.

## v2.2: ADS1115 below the light sensor, P0/P2 kept free (2026-12-10)

- **ADS1115, face down** (its header is soldered on the component side): a vertical pad column at x = 108.5 mm,
  right of and below the TSL2591. Top view, **top to bottom: VDD GND SCL SDA ADDR ALERT A0 A1 A2 A3** (labels on the
  silkscreen next to each pad). The module body lies left of the column (x 93.3..110.4, y 26.1..54.0 mm): clear of
  P0/P2, of the TSL2591 (gap 1.8 mm) and of the screw at (106, 58.5). The footprint is the Adafruit one transposed
  (x'' = y, y'' = x), i.e. a mirror image turned 90 degrees, because Fritzing 0.9.3b cannot put a THT part on the bottom.
- **P0 and P2: 2x10 pass-through pads, not connected** to anything on the shield (no traces). Fit stacking headers
  (female on the bottom onto the DK, long pins up) to reach the DK pins from a board on top later. The DK ties all
  header GND (pins 2/19) and VDD:IO (pins 1/20) together, so those pads are DK GND / VDD:IO through the DK itself.
  Note for later: P2.00..P2.05 are the DK's external flash and P0.00..P0.03 the VCOM0 UART.
- Nothing stands over P0/P2: the TSL2591, ADS1115, headers and resistors are all elsewhere; traces only pass between
  the headers (y = 9, 19.8, 21.6, 30.5, 31.5 mm), never over a P0/P2 pad.
- **Routing, no vias:** A0..A3 leave the column straight to the left on the bottom layer and drop to S2..S5 (top pad to
  leftmost header), so no two analog traces cross. SCL/SDA to the ADS branch off the TSL2591 pads; ADS VDD is fed from the
  y = 9 VDD line down the right edge; ADS GND + ADDR use a strap right of the column into the x = 88 GND riser. J7 GND
  goes to P1 pin 2 (DK GND).
- Breadboard and schematic views unchanged (checked identical to v2.1). Checks: 10/10 nets in all three views,
  69 trace segments, 0 vias, min clearance 0.851 mm, all pads at the DK header positions, all pass.

### Where each sensor plugs in

Each HW390 sensor has a 3-wire cable: **AOUT, GND, VCC**. Header S1..S6 (bottom edge, left to right) has its pins
top to bottom **AOUT, GND, VCC** (VCC is the pin nearest the board edge; silkscreen "AOUT/GND/VCC" next to S1).

| Header | Sensor AOUT goes to | Read as |
|---|---|---|
| S1 | P1.13 (AIN6), direct | sensor 1 |
| S2 | ADS1115 A0 | sensor 2 |
| S3 | ADS1115 A1 | sensor 3 |
| S4 | ADS1115 A2 | sensor 4 |
| S5 | ADS1115 A3 | sensor 5 |
| S6 | P1.06 (AIN2), direct (VCOM1 flow control must be off); **v2.4: removed, P1.06 is the MQ-2 input** | sensor 6 (v2.3 only) |

Every AOUT also has its 1 MOhm pull-down (R1..R6) to GND, so an empty header reads N/A.

### Hand wiring (same nets as the PCB)

| From | To |
|---|---|
| ADS1115 VDD | DK **VDD** (3.3 V, the same rail as the sensors' VCC) - never 5 V |
| ADS1115 GND | DK GND |
| ADS1115 SCL | **P1.11** (shared with TSL2591 SCL) |
| ADS1115 SDA | **P1.12** (shared with TSL2591 SDA) |
| ADS1115 ADDR | GND (address 0x48) |
| ADS1115 ALERT | not connected |
| ADS1115 A0 / A1 / A2 / A3 | S2 / S3 / S4 / S5 AOUT, each also 1 MOhm to GND |
| Each HW390 sensor | VCC to VDD 3.3 V, GND to GND, AOUT as in the table above |

## v2 changes

- **Outline** 117.0 x 63.5 mm at the DK origin (the DK part outline, see "Part and dimension sources"). P1 pads sit at
  the exact DK positions, so the shield plugs on 1:1.
- **Mounting holes** (6, 3.2 mm, copper keep-out radius 3.3 mm), in DK coordinates (x from left/USB edge, y from top):
  (12.6, 5.0) (44.0, 5.0) (113.1, 5.0) (8.0, 58.5) (44.0, 58.5) (106.0, 58.5).
  Source: values transcribed from the figure "nRF54L15 DK dimensions in mm" in the Nordic nRF54L15 DK User Guide
  (Hardware description). **Not verified**: the figure could not be fetched from this environment, and the hole diameter is
  not dimensioned there (3.2 mm / M3 is an assumption). Measure the real DK before printing the box.
- **Pull-downs** R1..R6, 1 MOhm, from each S1..S6 AOUT to GND (axial, standing, 2.54 mm pad pitch, placed between the
  sensor headers). An unplugged sensor now reads ~0 V instead of floating. Load on a sensor output: 3.3 V / 1 MOhm = 3.3 uA
  max; HW390 outputs are low impedance, so no reading error is expected (verify the S1 AOUT level).
- **Layout**: TSL2591 top right, far from the sensor headers; ADS1115 above S2..S5; S1..S6 along the bottom edge on a
  6.35 mm pitch; J7 "VDD IN" top left. Mounting holes, DK P0/P2/P5V0 pin footprints and P5/P6 pins are copper keep-outs.
- **Pins unchanged**: P1.07 and P1.14 are not used.

## v2 BOM

| Qty | Part |
|---|---|
| 1 | nRF54L15 DK (PCA10156) host |
| 1 | 2x10 2.54 mm female socket (P1), bottom |
| 1 | TSL2591 breakout (Adafruit) on a 1x6 header |
| 1 | ADS1115 breakout (Adafruit) on 1x10 header |
| 6 | 1x3 2.54 mm headers S1..S6 |
| 1 | 1x2 2.54 mm header J7 VDD IN |
| 6 | **1 MOhm resistors R1..R6**, 1/4 W or 1/8 W axial, mounted standing |
| 6 | M3 screws + spacers/standoffs for the box |

## v2 pin table (unchanged from v1)

| Signal | Pin |
|---|---|
| I2C SCL / SDA (TSL2591 0x29, ADS1115 0x48, ADDR to GND) | P1.11 / P1.12 (I2C22) |
| S1 AOUT | P1.13 / AIN6 (+R1 to GND) |
| S6 AOUT | P1.06 / AIN2 (+R6 to GND) |
| S2..S5 AOUT | ADS1115 A0..A3 (+R2..R5 to GND) |
| VCC of S1..S6, TSL, ADS | J7 VDD IN, always on |

## v2 checks (all pass)

`python3 gen_fritzing.py && python3 check_fritzing.py && python3 render_previews.py` (in `tools/`):
10/10 nets complete in all three views, 78 trace segments, 0 vias, min clearance 0.375 mm (limit 0.254), closest DK pin
5.10 mm, closest copper to a hole centre 3.70 mm (keep-out 3.3). Fritzing's interactive DRC is not run.

## v2 values to measure / verify

1. Mounting hole positions and diameter on the real DK (above).
2. DK VDD pin / P5 / P6 positions (approximate, used for keep-outs and J7 placement).
3. Standing-resistor height vs. the box lid.

---

# Part below: v1 text (still valid unless overridden above)

# nRF54L15 DK sensor shield (Fritzing)

A 2-layer shield, 62.5 x 35.5 mm, that plugs onto the **port P1** header of the nRF54L15 DK
(PCA10156). It carries a TSL2591 light sensor, an ADS1115 ADC and six 1x3 headers (S1..S6) for
capacitive soil-moisture sensors (HW390 type). No firmware was changed for this design.

![PCB](images/nRF54L15_DK_sensor_shield_pcb.png)

| File | What |
|---|---|
| `nRF54L15_DK_sensor_shield.fzz` | Fritzing 0.9.3b sketch: breadboard, schematic and PCB views, all routed |
| `parts/*.fzpz` | parts used (they are also embedded in the .fzz) |
| `parts/src/` | unmodified source parts (Adafruit) |
| `images/` | PNG and SVG exports of the three views (made by Fritzing itself) |
| `tools/gen_fritzing.py` | generates the parts and the .fzz |
| `tools/check_fritzing.py` | connectivity check + DRC |
| `tools/render_previews.py` | Fritzing batch export + headless Edge PNGs |

Regenerate (from `hw_design/tools`): `python3 gen_fritzing.py && python3 check_fritzing.py && python3 render_previews.py`.

## Pin table

| Shield signal | Shield part pin | DK pin (P1 header pin) | Notes |
|---|---|---|---|
| I2C SCL | TSL2591 SCL, ADS1115 SCL | **P1.11** (pin 14) | I2C22 |
| I2C SDA | TSL2591 SDA, ADS1115 SDA | **P1.12** (pin 15) | I2C22 |
| S1 AOUT | S1 pin 3 | **P1.13** (pin 16), AIN6 | Button 0 is on this pin (to GND when pressed) |
| S6 AOUT | S6 pin 3 | **P1.06** (pin 9), AIN2 | see "P1.06" below |
| S2..S5 AOUT | S2..S5 pin 3 | ADS1115 A0..A3 | short traces on the top layer |
| GND | all GND pins, ADS ADDR | P1 pins 2 and 19 (GND), J7 pin 2 | |
| VDD | TSL VIN, ADS VDD, S1..S6 VCC (pin 1) | **J7 pin 1 "VDD IN"**, wired to the DK VDD pin | always on |
| - | TSL 3Vo, TSL INT, ADS ALERT | not connected | |

I2C addresses: TSL2591 **0x29**, ADS1115 **0x48** (ADDR tied to GND).
P1 pins 1 and 20 (VDD:IO) are **not** used.

## Maximum number of sensors: 6

The nRF54L15 has analog inputs only on port P1: AIN0..7 = P1.04, P1.05, P1.06, P1.07, P1.11, P1.12,
P1.13, P1.14. On the DK and in this app:

- P1.04/P1.05 are the console UART (VCOM1).
- P1.07 is UART CTS. The debugger drives it and has a 100 kOhm pull-down on it.
- P1.11/P1.12 are I2C.
- P1.14 is LED3, which `dk_leds_init()` drives.

That leaves P1.13 and P1.06, so 2 sensors go direct and 4 go through the ADS1115, which makes 6.
Each additional ADS1115 (ADDR to VDD/SDA/SCL gives 0x49..0x4B) would add 4 more channels, but it does
not fit this outline.

## P1.06 (AIN2) check

The nRF54L15 DK user guide (v1.0.0, "Virtual serial ports" and "Dynamic hardware flow control")
says:

- P1.06 is RTS and P1.07 is CTS of the UART that goes through the debugger.
- When a terminal sends DTR, the debugger drives CTS and reads RTS. If RTS is high, it assumes no
  hardware flow control (HWFC).
- When HWFC is not detected, "P1.07 (CTS) and P1.06 (RTS) are free for the nRF application to use".
- The lines pass through analog switches. RTS and CTS can be disconnected from the debugger together
  in the **Board Configurator**.

Result: usable, with three conditions.

1. **Firmware (later, not done here):** the current build still assigns uart20 RTS = P1.06 and
   CTS = P1.07 (board pinctrl, see `build/.../zephyr.dts`). Override `uart20_default`/`uart20_sleep`
   in the overlay with TX/RX only, then add an ADC channel with `NRF_SAADC_AIN2`.
2. **Board Configurator:** disconnect the RTS/CTS analog switch of that UART. Otherwise the sensor
   voltage on P1.06 can make the debugger detect HWFC, which only affects console RX.
3. Never use P1.07 or P1.14.

## Assumptions

- **Supply.** (Superseded by the v2.4 VDD fix: VDD now comes through the P6 bottom socket, J7 is a test point.)
  The shield takes VDD from **J7 "VDD IN"** with a short wire from the DK VDD pin. This
  is the pin the TSL2591 VIN uses today; Nordic's nPM1304 EK guide names it P6 pin 2. The P1
  header carries only VDD:IO, which gives the TSL2591 no power.
  - VDD must be **3.3 V**. The board default is 1.8 V; see `DEPLOYMENT.md`.
  - Connect J7 to only one source.
- **S1 VCC changes.** All S1..S6 VCC pins are on one always-on VDD rail. Today S1 VCC is not on
  that rail: the overlay switches it through `moisture-power-gpios` = P2.01, and the brief describes
  the VDD:IO pin.
  - P2.01 is not connected on the shield, so the power-switch GPIO becomes a no-op.
  - Six HW390 sensors draw about 30 mA continuously.
- **Pull-ups.** Both breakouts have 10 kOhm pull-ups on SCL/SDA, and the overlay also enables the
  internal ~13 kOhm ones. In parallel that is about 3.6 kOhm, or about 0.9 mA at 3.3 V. This is fine
  for 100/400 kHz, so no changes are needed.
- **Analog levels.** ADS1115 at VDD = 3.3 V: inputs must stay at or below VDD + 0.3 V. HW390 outputs
  are about 1-2.5 V. Use PGA ±4.096 V in firmware.
- **Stacking.**
  - Mount the 2x10 2.54 mm **female socket (8.5 mm) on the bottom** of the shield. With the DK's male
    pins (2.5 mm plastic + 6 mm), the shield underside sits about 11 mm above the DK.
  - The DK P0/P2 and P30-P32 pin tips are at about 8.5 mm. No shield pad is closer than 3.55 mm
    horizontally to any of them.
  - The TSL2591, ADS1115 and S headers go on top.
  - The ADS1115 board overhangs the P1 socket's top-side solder joints. Mount it on standard male
    headers (2.5 mm spacer) and keep those joints low.

### Part and dimension sources

- **DK part** (`parts/nRF54L15_DK_PCA10156.fzpz`), drawn for this project.
  - Outline 117.0 x 63.5 mm.
  - P0/P1/P2 positions are from the community KiCad template
    github.com/robbsabolovic/nRF54L15_Rebble_Shield_ThroughHole (MIT).
  - Pin order (pin n = P1.(n-3), pins 1/20 = VDD:IO, 2/19 = GND) is from the Nordic nRF54L15 DK user
    guide v0.9.1/v1.0.0 (docs.nordicsemi.com, distributor PDFs).
  - The VDD pin position is from the nPM1304 EK guide (P6 table) and is **approximate**.
  - The breadboard art is schematic-style, not a photo.
  - On the PCB only the P1 pads are real; P0, P2 and VDD are "hybrid" (no copper).
- **TSL2591** and **ADS1115**: Adafruit Fritzing-Library (github.com/adafruit/Fritzing-Library,
  CC BY-SA 3.0).
  - The TSL2591 footprint keeps only the 1x6 header pads.
  - The ADS1115 has its own module id, so the user-library copy cannot shadow it. Its silkscreen is
    recoloured for the export.
- **S1..S6 and J7**: simple 1x3 / 1x2 2.54 mm headers drawn by the generator.

## Checks (all pass)

- **Connectivity** (`check_fritzing.py`): 10/10 nets complete in breadboard, schematic and PCB views,
  with 0 dangling wire ends and no shorts.
- **DRC** (`check_fritzing.py`):
  - 52 trace segments (32 top, 20 bottom), **0 vias**.
  - Signal traces 0.3 mm, VDD/GND 0.6 mm.
  - Minimum clearance 0.430 mm (limit 0.254).
  - Every trace end lands on a pad, nothing crosses the board-edge keepout, and the outline is inside
    the DK.
  - The P1 pads are at the exact DK positions.
- **Fritzing 0.9.3b batch export** (`Fritzing.exe -svg`) loads and exports all three views. Its
  `debug.txt` shows only expected notes: "svgidlayer fail" for the hybrid DK pins, and core-bin
  "module id not found" lines.
- Fritzing's interactive DRC (Routing > Design Rules Check) has not been run; it needs the GUI.

## Verify before soldering

1. **P1 position.** With a caliper, P1 pin 1 should be centred 51.62 mm from the DK's left (USB-C)
   edge and 26.67 mm from its top (LED/NFC) edge, and the rows should be 2.54 mm apart. On the
   shield, pin 1 is 31.62 mm from the left edge and 10.17 mm from the top edge. Print the PCB at 1:1
   and test-fit it.
2. **VDD.** Find the DK VDD pin (P6 pin 2, near the top edge; it may sit under the current-measure
   jumper). Measure **3.3 V**. It must not be VDD:IO, and it must never be P5V0 (5 V on P30-P32):
   the ADS1115 pull-ups would put 5 V on the nRF's I2C pins. (v2.4 VDD fix: P6 = 1x3 header, pin 1 GND right, pin 2 VDD
   middle, pin 3 PMIC left; the shield's bottom socket takes it and replaces the jumper, see "Review 2026-12-20".)
3. **Height.** The socket height must clear the DK P0/P2/P30-P32 pins: trim all shield leads on the
   bottom flush.
4. **Before P1.06 (S6 / MQ-2) is used:** the uart20 RTS/CTS overlay change (done in firmware since 1.3) and the Board Configurator switch (see
   "P1.06" above).
5. **Button 0** shorts S1 AOUT to GND while pressed; don't press it during a measurement.
6. Open the .fzz in Fritzing once and run Routing > Design Rules Check (0.254 mm keepout) before
   ordering.
