# nRF54L15-Zephyr-BLE-Projects

Zephyr / nRF Connect SDK workspace for the **nRF54L15 DK**, developed on
**WSL2 (Ubuntu 22.04)**.

| | |
|---|---|
| SDK | nRF Connect SDK **v3.4.2** (Zephyr 4.4.2), via `manifest-local/west.yml` |
| Toolchain | Zephyr SDK **1.0.1** (`arm-zephyr-eabi`) in `~/zephyr-sdk-1.0.1` |
| Board | `nrf54l15dk/nrf54l15/cpuapp`, flashed/debugged via the on-board J-Link |
| Python | 3.12+ (workspace venv in `.venv`) |

## Applications

| App | What it does |
|---|---|
| `ble_nus_peripheral_nrf54l15` | BLE peripheral with the Nordic UART Service. A central (e.g. ESP32-C6-DevKitC) sends `ping n`, the DK answers `pong n` and notifies button presses. See its README for the GATT/message spec. |
| `ble_plant_tracker` | "living-room-node" for the ESP32-C6 home hub: TSL2591 lux + 6 soil-moisture sensors (S1 P1.13/AIN6, S6 P1.06/AIN2, S2..S5 via ADS1115 @0x48 on I2C22; 255 = N/A) over encrypted BLE GATT, sampled every 60 s, low power, MCUboot + firmware updates over BLE (see "Firmware updates over BLE"). Shield design moved to `applications/basak-plant-world-BLE/hw_design/`. |
| `basak-plant-world-BLE` | Successor of `ble_plant_tracker` (1.3.0, same BLE identity/services, hub unchanged): same firmware plus the sensor-shield hardware design in `hw_design/` (Fritzing v2.2, tools). Build/flash/OTA exactly like the plant tracker (`make build APP=basak-plant-world-BLE`). |
| `basak-plant-world-WiFi` | Wi-Fi variant of `basak-plant-world-BLE` (1.5.0): same sensors and v2.3 sensor wiring plus an ESP-01S (ESP8266, Espressif AT 1.7.x firmware over UART, Zephyr `esp_at` driver); no BLE, publishes straight to an MQTT broker over TLS 1.2 (TLS runs on the nRF, `<prefix>/living_room/status` + `/state`, same topics as the ESP32 hub). Builds, untested on hardware. See its README. |
| `moisture_calibration` | Tool app (no BLE, no MCUboot): streams the soil-moisture voltage on P1.13 for `tools/moisture_calib.py`, which calibrates the plant tracker's sensors one after another (dry/wet, power-off-aware swaps). Step-by-step guide in its README. Flash `ble_plant_tracker` back afterwards. |
| `ble_heartbeat` | Original simple demo: "living-room-node" BLE peripheral with an encrypted heartbeat counter (every 5 s) + TSL2591 light_lux service. Test: `make ble-test BLE_TEST_SCRIPT=tools/ble_heartbeat_test.py`. |
| `Intr_Btn_LED_Blink` | Interrupt-driven button/LED demo (`led0..3`, `sw0`). BLE stack is enabled and initialised for future use but idle (no advertising/connections). |

## First-time setup (WSL2)

```sh
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt install python3.12-venv git cmake ninja-build gperf ccache device-tree-compiler wget xz-utils file make
make setup        # venv, west update (NCS v3.4.2), pip deps, Zephyr SDK 1.0.1
```

Flashing needs SEGGER J-Link installed in WSL (`JLinkExe`).

### USB in WSL2

WSL cannot see the DK until it is attached with
[usbipd-win](https://github.com/dorssel/usbipd-win) (install on Windows):

```sh
make usb-list                 # find the BUSID of the J-Link (VID 1366)
# once, in an *admin* Windows terminal: usbipd bind --busid <x-y>
make usb-attach BUSID=<x-y>   # repeat after every replug / reboot
make ports                    # should show two ttyACM ports
```

**Automatic attach (recommended):** `make usb-autoattach-on` registers a
per-user Windows scheduled task (`usbipd-autoattach-1366-1069`, no admin
needed) that runs `usbipd attach --wsl --hardware-id 1366:1069 --auto-attach`
hidden at every logon, so the DK is re-attached to WSL within a few seconds
of every replug or reboot. `make usb-autoattach-status` shows the state;
`make usb-autoattach-off` removes it. Other USB devices: `USB_HWID=<vid:pid>`.
The device still has to be shared once with `usbipd bind` (admin); plugging the
DK into a *different* USB port may need another bind
(`usbipd bind --hardware-id 1366:1069` covers it).

**Without usbipd:** `make flash-win` flashes through the Windows J-Link install
and `make monitor-win` reads the console from the Windows COM port
(`WIN_COM=COM24` by default: the DK's *second* "JLink CDC UART Port" in Device
Manager carries the app console).

## Build / flash / monitor

```sh
make                 # build the app selected at the top of the Makefile
make flash           # west flash --runner jlink
make monitor         # picocom on /dev/ttyACM1 (exit Ctrl+A Ctrl+X)
make build APP=Intr_Btn_LED_Blink   # build another app
make help            # all targets
```

## Monitoring

### UART console (logs from the DK)

The app logs over **UART20 → J-Link VCOM1**, **115200 8N1, no flow control**.
The DK shows up as two ports; the app console is the *second* one:

| Where   | Port (J-Link interface 02)                                   |
|---------|--------------------------------------------------------------|
| WSL     | `/dev/ttyACM1` = `/dev/serial/by-id/usb-SEGGER_J-Link_*-if02` |
| Windows | `COM24` (second "JLink CDC UART Port" in Device Manager)     |

Any terminal works (only one program can hold the port at a time):

```sh
make monitor                                   # = picocom -b 115200 /dev/ttyACM1, exit Ctrl+A Ctrl+X
make monitor MONITOR_LOG=ble.log               # ...and save the session to a file
minicom -D /dev/ttyACM1 -b 115200              # exit Ctrl+A X
screen /dev/ttyACM1 115200                     # exit Ctrl+A K
make monitor-win                               # Windows side (COM24), if not attached to WSL
```

The console is output-only for this app (logging, no shell). Logs only print
on events, so reset the board (or `make flash`) with the terminal open to see
the boot banner:

```
*** Booting nRF Connect SDK v3.4.2 ***
<inf> nus_peripheral: Bluetooth initialized
<inf> nus_peripheral: Advertising as "nRF54L15-BLE"
<inf> nus_peripheral: Connected: 8C:68:8B:E1:75:17 (public)
<inf> nus_peripheral: RX from central: "ping 0"
<inf> nus_peripheral: TX to central: "pong 0"
```

### BLE test from the PC (no ESP32 needed)

`tools/ble_nus_test.py` acts as the central (like the ESP32-C6 will): it
connects, sends `ping n`, checks each `pong n` and prints PASS/FAIL. WSL has
no Bluetooth, so `make ble-test` runs it with Windows Python (it creates a
venv with `bleak` in `%LOCALAPPDATA%\nus-ble-test-venv` on first use).
Run it with a UART monitor open in a second terminal to see both sides:

```sh
make ble-test
make ble-test BLE_TEST_ARGS="--count 20 --interval 0.2"
make ble-test BLE_TEST_ARGS="--listen 15"      # then press DK buttons
```

Phone alternative: *nRF Connect for Mobile* → connect to `nRF54L15-BLE` →
Nordic UART Service → enable TX notifications, write text to RX.

## Firmware updates over BLE (`ble_plant_tracker`)

The living-room node can be updated after it is mounted, over Bluetooth, from
the PC or a phone. Pieces (mirrors the hub's MCUboot + mcumgr OTA):

| | |
|---|---|
| Bootloader | MCUboot via sysbuild (`sysbuild.conf`), swap using move, **ED25519-signed** images only |
| Signing key | `/root/.secrets/nrf-node/node-signing-key.pem` (mode 600, not in git). `Makefile`: `SIGN_KEY ?=`, override in git-ignored `local.mk`. Backup: `applications/ble_plant_tracker/keys/` (git-ignored). Lose it and no update can be installed (only a USB flash with a new MCUboot). |
| Version | `applications/ble_plant_tracker/VERSION` (bump it for every release) |
| Update service | mcumgr SMP over BLE, image + os groups only (`prj.conf`) |
| Confirm / rollback | a new image boots on trial and confirms itself once Bluetooth is up and advertising (`src/ota.c`). Not confirmed within 120 s, or hung (watchdog WDT31, 30 s) -> reset -> MCUboot restores the previous image. |
| Connections | 2: the hub stays connected while the PC/phone updates |
| Size (v1.1.x) | app 212.6 KB of 712 KB slot (30 %), RAM 52.8 KB of 256 KB (20 %); MCUboot 40.5 KB of 62 KB. Layout: MCUboot 0x0, slot 0 0x10000, slot 1 0xC2000 (712 KB each), settings/bonds 0x174000 (36 KB) |

### Security model

- The sensor characteristics (heartbeat, lux `a7c10003`, moisture `a7c10004`)
  need an **encrypted** link (level 2). The hub pairs with LESC Just Works (it
  has no display/keyboard); this is unchanged.
- The SMP characteristic needs an **encrypted and authenticated** link
  (`CONFIG_MCUMGR_TRANSPORT_BT_PERM_RW_AUTHEN`): only a central that paired with
  **LE Secure Connections passkey entry** may update. The node acts as
  DisplayOnly with a fixed passkey, `CONFIG_APP_BLE_PASSKEY`, in
  `applications/ble_plant_tracker/passkey.conf` (git-ignored; template
  `passkey.conf.example`; the build fails without it). The passkey is never logged.
- Bonds are kept (up to 4: hub, PC, phone, spare). An unpaired or Just Works
  client (like the hub) gets "insufficient authentication" on the SMP characteristic.
- Only images signed with the node key boot; a broken image rolls back.

### Update from the PC (Windows owns the Bluetooth adapter)

```sh
make build APP=ble_plant_tracker        # after bumping VERSION
make ota-win APP=ble_plant_tracker      # pair (passkey from passkey.conf), upload, test, reset, wait for confirm
make ota-win APP=ble_plant_tracker OTA_ARGS=--check          # pair + echo + list image slots
make ota-win APP=ble_plant_tracker OTA_ARGS=--unpaired-test  # drop the PC bond, prove SMP is refused
make ota-win APP=ble_plant_tracker OTA_ARGS=--repair         # forget the bond and pair again
```

`tools/ble_ota.py` runs on Windows Python in `%USERPROFILE%\.nrf-ota-venv`
(created on first use: `smpclient[ble]`, bleak, WinRT). It reads the passkey from
the file itself (not on a command line), pairs through Windows' custom pairing
(passkey entry only, Just Works is not accepted), uploads
`build/ble_plant_tracker/zephyr/zephyr.signed.bin`, marks it for test by hash,
resets the node and waits until slot 0 runs that hash and is confirmed.

### Update from a phone (nRF Connect Device Manager)

1. Copy `applications/ble_plant_tracker/build/ble_plant_tracker/zephyr/zephyr.signed.bin`
   or `build/dfu_application.zip` to the phone.
2. *nRF Connect Device Manager* (Android/iOS) -> scan -> `living-room-node`.
3. Image tab -> Firmware Upgrade -> select the file -> mode **Test and confirm**
   -> Start. The phone asks to pair: enter the passkey from `passkey.conf`.
4. The node resets, MCUboot swaps, the new image confirms itself once BLE is up.
   Image tab -> Read state: slot 0 shows the new version, `confirmed`.

Verified on the DK (2026-12-05): USB flash 1.1.0, passkey pairing from
Windows, OTA 1.1.0 -> 1.1.1 -> 1.1.2 (~95 s upload, swap, confirm after BLE up)
while the hub stayed connected (hub link level 2, PC level 4); an unpaired
client gets "Insufficient Encryption" on the SMP characteristic.

### Flash over USB (first time, or recovery)

`make flash-win APP=ble_plant_tracker` erases 0x0-0x174000 (keeps the bonds),
then writes `build/mcuboot/zephyr/zephyr.hex` and
`build/ble_plant_tracker/zephyr/zephyr.signed.hex`. Back up the RRAM first, e.g.
J-Link `savebin <file> 0x0 0x17D000`.

## Devicetree and how BLE is enabled

Hardware is described by devicetree. For `nrf54l15dk/nrf54l15/cpuapp` the
layers are (lowest first):

| File | Contents |
|---|---|
| `zephyr/dts/vendor/nordic/nrf54l_05_10_15.dtsi` | SoC peripherals: `radio` with `bt_hci_sdc` / `bt_hci_controller`, UARTs, GPIO |
| `zephyr/dts/arm/nordic/nrf54l_05_10_15_cpuapp.dtsi` | App core: enables `bt_hci_sdc`, `chosen zephyr,bt-hci` |
| `zephyr/boards/nordic/nrf54l15dk/nrf54l15dk_common.dtsi` | DK LEDs, buttons, aliases (`led0..3`, `sw0..3`) |
| `zephyr/boards/nordic/nrf54l15dk/nrf54l_05_10_15_cpuapp_common.dtsi` | DK console (`uart20`), radio enabled |
| `applications/<app>/boards/nrf54l15dk_nrf54l15_cpuapp.overlay` | **This repo:** per-app overrides, picked up automatically by name |

The merged result of a build is `build/<app>/zephyr/zephyr.dts` (each property
is annotated with the file that set it); the final Kconfig is
`build/<app>/zephyr/.config`.

BLE needs both halves:

- **Devicetree** (`boards/*.overlay`): `&radio` and `&bt_hci_sdc` okay,
  `chosen { zephyr,bt-hci = &bt_hci_sdc; }`, Zephyr's own link layer
  (`&bt_hci_controller`) disabled.
- **Kconfig** (`prj.conf`): `CONFIG_BT=y` (host stack) and
  `CONFIG_BT_LL_SOFTDEVICE=y` (Nordic SoftDevice Controller), plus the role
  (`CONFIG_BT_PERIPHERAL` / `CONFIG_BT_CENTRAL`) and services (e.g. `CONFIG_BT_NUS`).
- **Code**: `bt_enable()`, then `bt_le_adv_start()` (peripheral) or
  `bt_le_scan_start()` (central).

## Debugging

VS Code + Cortex-Debug + J-Link: press **F5** ("Debug: Active App on nRF54L15
DK"). The pre-launch task reads the active app from the Makefile, rebuilds,
and writes GDB/SVD/ELF paths into `.vscode/settings.json`.

## Notes

- `_old_stm32_workspace/` holds the previous STM32F4 / Zephyr 3.7 files
  (git-ignored). Delete it once you no longer need it.
