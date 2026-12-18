# nRF54L15 DK sensor shield v3 (Fritzing)

**v2** (this file, `nRF54L15_DK_sensor_shield.fzz`): board outline = DK outline, **117.0 x 63.5 mm**, 6 mounting
holes, 6x 1 MOhm pull-downs. v1 (62.5 x 35.5 mm, no pull-downs) is kept as `*_v1` files (`README_v1.md`,
`nRF54L15_DK_sensor_shield_v1.fzz`, `tools/*_v1.py`, `parts/v1/`, `images/*_v1.*`); the v1 text below
still applies to pin choices, assumptions and sources unless this section says otherwise.

![PCB v2](images/nRF54L15_DK_sensor_shield_pcb.png)

## v3: room for the nRF7002 EB II Wi-Fi board on P1 (2026-12-13)

The [nRF7002 EB II](https://www.nordicsemi.com/Products/Development-hardware/nRF7002-EBII) (Wi-Fi 6, ~EUR 10-13)
mounts on the DK's P1 header. On the shield it plugs onto P1 from the top:

- **P1 becomes a stacking header**: 2x10 female socket on the bottom (onto the DK) with long pins through the
  shield, the EB II plugs onto those long pins exactly as it would on the DK.
- **Pins the EB II uses** (NCS `nrf7002eb2` shield, SPI22): SCK P1.11, MISO P1.07, MOSI P1.06, CS P1.10, BUCKEN P1.04,
  IOVDD_CTRL P1.05, HOST_IRQ P1.14, plus VDD:IO and GND. None of them is used by the shield any more.
- **Shield signals moved** (only the P1 pin changes, the routing is the same):

  | Signal | v2.3 | v3 |
  |---|---|---|
  | I2C22 SCL (TSL2591, ADS1115) | P1.11 (pin 14) | **P1.09** (pin 12, DK button 1) |
  | I2C22 SDA | P1.12 (pin 15) | **P1.08** (pin 11, DK button 2) |
  | S6 AOUT | P1.06 (pin 9, AIN2) | **P1.12** (pin 15, AIN5) |
  | S1 AOUT | P1.13 (pin 16, AIN6) | P1.13 (unchanged) |

- **Cut the long pins 11, 12, 15, 16 above the shield** (marked X on the silkscreen) so the EB II never touches
  I2C, S6 or S1: its optional BLE/Wi-Fi coexistence lines are P1.08/P1.09/P1.12 (GRANT is driven by the nRF7002).
  Without coex, use Wi-Fi on **5 GHz** (EB II is dual band) to stay off the 2.4 GHz BLE link.
- **Firmware needed when v3 is built** (not done yet; the breadboard still uses P1.11/P1.12): overlay I2C22 SDA P1.08 /
  SCL P1.09, S6 on AIN5 (P1.12), `--shield nrf7002eb2`, console on UART30 (VCOM0) for debug builds, and VCOM1 disabled
  in the Board Configurator (the EB II sits on the UART20 pins). Pressing DK buttons 1/2 disturbs one I2C transfer.
- **Not verified:** the EB II connector drawing and how far the board sticks out from P1 (not in the docs found);
  check it does not hit the TSL2591/ADS1115 before soldering. Wi-Fi on the nRF54L15 is experimental in NCS
  (low throughput); 256 KB RAM is tight for Wi-Fi + BLE.
- Checks: 10/10 nets in all three views, 0 vias, all pass. Plan details: `.claude-notes/wifi-eb2-plan.md`.

## v2.3: TSL2591 upright on the top edge (2026-12-12)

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
| S6 | P1.06 (AIN2), direct (VCOM1 flow control must be off) | sensor 6 |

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
| 1 | 2x10 2.54 mm female **stacking** socket (P1, long pins; v3: cut pins 11 12 15 16 on top) |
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

- **Supply.** The shield takes VDD from **J7 "VDD IN"** with a short wire from the DK VDD pin. This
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
   the ADS1115 pull-ups would put 5 V on the nRF's I2C pins.
3. **Height.** The socket height must clear the DK P0/P2/P30-P32 pins: trim all shield leads on the
   bottom flush.
4. **Before S6 is used:** the uart20 RTS/CTS overlay change and the Board Configurator switch (see
   "P1.06" above).
5. **Button 0** shorts S1 AOUT to GND while pressed; don't press it during a measurement.
6. Open the .fzz in Fritzing once and run Routing > Design Rules Check (0.254 mm keepout) before
   ordering.
