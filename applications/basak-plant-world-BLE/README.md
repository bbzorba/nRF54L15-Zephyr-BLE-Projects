# basak-plant-world-BLE (1.5.0)

Copy of `ble_plant_tracker` 1.2.2 (same BLE identity "living-room-node", services, UUIDs, MCUboot signing, passkey
handling) for the ESP32-C6 home hub (node `living_room`): TSL2591 lux (optional, may be absent), up to 5 soil-moisture
sensors (S1 P1.13, S2..S5 = ADS1115 AIN0..3 @0x48 on I2C22) and, since 1.4.0, an MQ-2 gas sensor module on P1.06
(the former S6 input). Per-header calibration comes from `../moisture_calibration/calibration/moisture_cal.h`.

- Build/flash: `make build APP=basak-plant-world-BLE`, `make flash-win APP=basak-plant-world-BLE`, OTA `make ota-win APP=basak-plant-world-BLE`.
- OTA through the hub (no Bluetooth on the PC): `make build APP=basak-plant-world-BLE`, then
  `make ota-node APP=basak-plant-world-BLE [HUB_IP=...]` (see below).
- Git-ignored (copied from `ble_plant_tracker`): `passkey.conf`, `keys/node-signing-key.pem`.
- Shield hardware design (Fritzing, tools): `hw_design/` (see its README).
- Full protocol/OTA details: root README and `ble_plant_tracker` sources.

## Firmware update through the hub (`make ota-node`)

Needs hub fw >= 1.3.19 (ESP32 repo `applications/web_app`) with this node's passkey as `CONFIG_APP_NODE_PASSKEY` in
the hub's git-ignored `wifi.conf` (same value as `passkey.conf` here). Path:

    PC --HTTP, X-Hub-Token, OTA window--> hub --mcumgr SMP over the existing BLE link--> node

`tools/hub_ota.py` (stdlib only, token read from the hub's `wifi.conf`, never printed) opens the hub's OTA window,
streams the signed image in 496-byte chunks (the hub forwards each chunk and answers after the node acknowledged it;
nothing is stored on the hub), then the hub marks the image for a trial boot and resets the node. The node confirms
the trial image itself once its BLE is up (`ota.c`); MCUboot reverts at the next reset otherwise. The script waits
until the hub reads back "slot 0 = new image, confirmed". The hub pairs with the node by passkey entry (LESC, level
4) so it may use the SMP characteristic; sensor notifications keep running on the same connection.
`make ota-win` (PC Bluetooth, needs a close node) still works.
Duration: ~200 s for the 184 KB image with hub >= 1.4.3 (ATT MTU 247; ~320 s with the older 65-byte MTU). Needs hub >= 1.4.2 for node 1.4.0 (gas characteristic).


## Link tuning (2026-12-19, measured from the hub's MQTT/status)

Node in the living room, hub about -90 dBm away. 30-minute windows, node 100 % online and no offline episode in all of them:

| Step | Node / hub | Hub-side RSSI (mean, min) |
|---|---|---|
| Baseline | node 1.3.2 (0 dBm), hub 1.3.18 | -90.1, -96 dBm |
| Control (hub relay code) | node 1.3.3, hub 1.3.20 | -89.5, -93 dBm |
| **Node TX +8 dBm** (`CONFIG_BT_CTLR_TX_PWR_PLUS_8`, 1.3.4) | node 1.3.4, hub 1.3.22 | **-82.5, -89 dBm** (kept) |
| + hub TX +9 dBm (`CONFIG_APP_BLE_TX_PWR_DBM=9`) | node 1.3.4, hub 1.3.23 | -85.0, -95 dBm (not better: the hub's RSSI is set by the node's TX; reverted to the +3 dBm default, hub 1.3.24) |

The hub (central) applies the connection parameters itself; the node's own request only covers Just Works links and
never fires for the hub's authenticated link. Since hub 1.5.0 / node 1.5.0: 400-500 ms interval, no latency, 20 s
supervision timeout. Before (latency 3, 8 s) the link had about 4 chances to survive; on 2026-12-24, at -85 to -95 dBm, it
dropped every one to two minutes. The node now listens at every event (2 per second), the price for the stable link.

## Power saving (1.5.0)

| Part | Setting |
|---|---|
| Advertising | hub subscribed: every 1-1.2 s (only a PC/phone still needs it); hub gone: every 100-150 ms at once |
| CPU | sleeps between events; ADC settling uses sleeps, no busy waits |
| I2C22 | off between transfers (`CONFIG_PM_DEVICE_RUNTIME`, `zephyr,pm-device-runtime-auto`) |
| TSL2591, ADS1115 | powered down between samples |
| MQ-2 check | without an MQ-2 only with each sample; with one, every `CONFIG_APP_GAS_CHECK_INTERVAL_S` as before |
| DK flash (MX25R64) | deep power-down at boot |
| LEDs, console, log | not driven / off |

TX power stays at +8 dBm (weak link). Not switchable by firmware: the soil sensors and the MQ-2 heater (wired to the
supply) and the LEDs of the DK's debugger.

## Enabled sensors (`CONFIG_APP_MOIST_ENABLED_MASK`)

Hex mask, bit0 = S1 .. bit4 = S5 (bit5 = S6 is ignored: P1.06 is the MQ-2 input, S6 is always N/A; default 0x3F). A cleared bit means the sensor is not sampled and reports N/A (-1 at the hub). `prj.conf` sets 0x0E (S2..S4 wired on the breadboard) because unconnected inputs float without the shield's pull-downs; set it back to 0x3F when the shield PCB is used.

## MQ-2 gas sensor (1.4.0)

| Item | Value |
|---|---|
| Module | MQ-2 breakout, 4 pins VCC (5 V, heater ~150 mA), GND, DO (not used), AO (analog, 0..5 V) |
| Input | P1.06 (AIN2), SAADC channel@2 (gain 1/4, internal ref, 12 bit, oversampling 4), reuses the old S6 channel |
| Divider | AO - R1 10k - P1.06 node - R2 20k (in parallel with the shield's 1 MOhm R6) - GND, optional 100 nF at the node. Pin = AO x 19.6k / 29.6k, so 5 V -> 3.31 V (VDD is 3.3 V) |
| Supply | 5 V from the DK **P5V0** pin (P30/P31/P32 pin 1, 5 V from the USB/PMIC) |
| Sampling | one SAADC read every 10 s (`APP_GAS_CHECK_INTERVAL_S`) and with every 60 s sample; the value is notified with every sample and **immediately when the alarm flag changes** |
| Warm-up | 180 s after boot (`APP_GAS_WARMUP_S`): value reported, flag bit1 set, no alarm |
| Alarm | AO >= 2000 mV (`APP_GAS_ALARM_MV`), clears below 1800 mV (`APP_GAS_HYST_MV`) |
| N/A | pin voltage < 50 mV or ADC error: `gas_mv = 0xFFFF`. Since 1.4.1 also when the **presence probe** fails (below) |
| Presence probe (1.4.1) | before each read P1.06 is a GPIO input with the internal pull-down (~13 kOhm) for 2 ms and one SAADC sample is taken; < `APP_GAS_DETECT_MV` (30 mV) = nothing drives the pin -> N/A (a floating input otherwise reads ~110 mV = bogus ~165). Then the pull is removed (`GPIO_DISCONNECTED`) for the real read, so the value is unchanged. Connected: pin ~ 0.44 x AO with the pull-down (Rb' ~ 7.8k), a heated MQ-2 (AO >= 0.3 V) gives >= 100 mV. Trade-off: AO below ~70-90 mV (module cold, first seconds) also shows N/A. The nRF54L15 SAADC has no internal resistor (RESP) so the GPIO pull is used. Kconfig `APP_GAS_DETECT`, `APP_GAS_DETECT_MV`; host test in `tests/gas_logic_test.c` |
| Kconfig | `APP_GAS_DIV_TOP_OHM=10000`, `APP_GAS_DIV_BOTTOM_OHM=20000`, `APP_GAS_PULLDOWN_OHM=1000000` (used for the mV conversion) |

The S6 soil channel is removed: the moisture array keeps 6 bytes, S6 is always 255 (N/A), so the hub/website stay compatible.
The AO level is read under the divider load (about 30 kOhm on the module's load resistor), so absolute ppm values are not
calibrated; the alarm level is a relative threshold (check it in clean air after the warm-up and adjust `APP_GAS_ALARM_MV`).
**Never connect AO directly to P1.06**: AO swings up to 5 V, the nRF54L15 pin tolerates only VDD + 0.3 V.

### GATT (living-room service `a7c10001-1b2c-4d3e-8f90-6c6976696e67`)

| Characteristic | UUID | Properties | Value |
|---|---|---|---|
| heartbeat | `a7c10002-...` | read, notify | uint32 LE counter |
| light_lux | `a7c10003-...` | read, notify | uint32 LE milli-lux; **0xFFFFFFFF = N/A** (TSL2591 absent / probe or read failed; a missing sensor is re-probed every 10 min, silently) |
| moisture | `a7c10004-...` | read, notify | 6 x uint8 percent (255 = N/A; S6 always 255) |
| **gas** | `a7c10005-...` | read, notify (encrypted link) | 4 bytes: uint16 LE `gas_mv` (AO millivolts, 0xFFFF = N/A), uint8 `flags` (bit0 alarm, bit1 warm-up), uint8 reserved = 0 |

Attribute order in the service (existing indices unchanged, the new characteristic is appended): 0 service, 1/2/3 heartbeat,
4/5/6 lux, 7/8/9 moisture, 10/11/12 gas.

### Host test

`gcc -Wall -Wextra -Isrc tests/gas_logic_test.c src/gas_logic.c -o /tmp/gas_test && /tmp/gas_test` (divider maths, gas N/A,
warm-up, hysteresis, encoding, lux N/A mapping).
