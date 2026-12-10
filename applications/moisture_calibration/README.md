# moisture_calibration (nRF54L15 DK)

A separate tool application for calibrating the HW390 capacitive soil-moisture sensors used by
`applications/ble_plant_tracker`. It is **not** part of the plant tracker: flash it for a
calibration session, then flash the plant tracker back.

- Firmware (`src/main.c`): reads the sensor AOUT on **P1.13 (AIN6)** 4x per second, with exactly the
  plant tracker's SAADC settings (gain 1/4, internal ref, 12 bit, 4x oversampling), and prints
  `CAL mv=<mV> raw=<counts>` on the console (UART20 -> J-Link VCOM1, **COM24**, 115200).
  After every power-on it prints `CAL BOOT ...`. No BLE, no MCUboot, no LEDs.
- PC script (`tools/moisture_calib.py`): guides you through every sensor (dry in air, wet in water),
  waits until each reading is stable, prints **SENSOR CALIBRATED!**, and saves the values to
  `calibration/moisture_cal.json` and `calibration/moisture_cal.h` (per plant-tracker header S1..S6).

## Wiring

Sensor VCC -> DK **VDD** (3.3 V), GND -> DK GND, AOUT -> **P1.13**. Do not press DK Button 0 while
measuring: it is also on P1.13.

## Is it safe to swap a sensor while the DK is on?

**No, power the DK off for every swap.** The sensor would usually survive a live swap, but it is not
safe:
- the three pins of a hand-plugged connector touch in a random order, and a plug that slips by one pin
  puts 3.3 V or GND on the wrong sensor pin (or on P1.13) while the board is live;
- the new sensor's capacitors pull a current spike out of VDD. This can brown-out or reset the
  board, and it gives a bad first reading.

With the power off, the swap is harmless. Check the plug before switching back on.
The script is **power-off aware**:
- Between sensors it waits until the DK stops streaming (POWER switch off, or USB unplugged, which
  removes COM24) and comes back on. Only then does it ask for the next sensor.
- If the power drops during a measurement, that phase starts again.
- It warns if the reading jumps while the board is on, which suggests a live unplug.

`--hot-swap` turns this off; it is not recommended.

## How long does it take

About **1.5-2.5 min per sensor**:
- **dry**: at least 15 s, usually 15-25 s;
- **wet**: at least 30 s, often 30-90 s, because capacitive sensors keep creeping after they go into
  water;
- power off, swap and power on: about 30 s.

Each phase is done when the last 8 s are within 25 mV and the mean has stopped moving (< 6 mV between
the two halves). A phase gives up after 3 min and uses the median.

## Step by step

There is **no button to press**. The firmware streams all the time, and the script follows the board
by itself. Do not press DK Button 0: it is on P1.13 too.

**One time, before you start**
1. Flash the calibration app. The DK is on USB; this replaces the plant tracker and keeps the bonds:
   ```
   make build APP=moisture_calibration
   make flash-win APP=moisture_calibration
   ```
2. Have ready: a glass of water and a cloth. Keep the sensors clean and dry.

**For every sensor**
1. **DK OFF**: POWER switch off, or unplug the USB.
2. **Plug the sensor in**: VCC -> DK VDD (3.3 V), GND -> DK GND, AOUT -> **P1.13**. Check the pins.
3. **DK ON**: the script sees the stream come back.
4. The script asks **which plant-tracker header** (S1..S6) this sensor will go on. Type it, e.g. `S3`,
   and press Enter.
5. **Dry**: wipe the sensor, hold it in the air without touching the sensing part, press Enter. Wait
   until it prints "dry reading stable" (15-25 s).
6. **Wet**: put it in the water up to the line (the electronics stay dry), press Enter. Wait until it
   prints "wet reading stable" (30-90 s).
7. The script prints **SENSOR CALIBRATED!** and saves the values. Label the sensor (e.g. "S3"),
   press Enter for the next one and start again at step 1. The script waits for the off/on itself.
8. After the last sensor, answer `n`. The results are in `calibration/moisture_cal.json` and
   `calibration/moisture_cal.h`.

Start the script, from WSL or a Windows terminal (Windows Python with pyserial):
```
cmd.exe /c py -3 "F:\dev\nordic\nRF54L15-Zephyr-BLE-Projects\applications\moisture_calibration\tools\moisture_calib.py" COM24
```
For the first sensor, the board can already be on with the sensor plugged in. Run the script again
at any time: sensors you already calibrated are kept, and redoing a header replaces it.
`--probe` measures the attached sensor once, prints `PROBE <mV>` and exits (used for testing).

**Afterwards: back to the plant tracker** (from the repo root)
```
make flash-win APP=ble_plant_tracker
```
`flash-win` writes MCUboot + the signed plant-tracker image and erases only up to the settings
partition (0x174000), so the hub's BLE bond is kept. This app is 35 KB at 0x0 and never touches the
settings partition. If the DK's J-Link is attached to WSL (usbipd), `make flash APP=...` works too.

## Using the results

`calibration/moisture_cal.h` holds `MOIST_CAL_DRY_MV` / `MOIST_CAL_WET_MV` arrays for headers
S1..S6, where 0 means not calibrated. The plant tracker still uses one global pair (`MOIST_DRY_MV` /
`MOIST_WET_MV` in `ble_plant_tracker/src/moisture.h`). To use per-header values, include this file
there and pick the pair by sensor index.
