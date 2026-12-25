# Architecture

This repository is a west workspace with Zephyr / nRF Connect SDK v3.4.2 applications for the nRF54L15 DK.
The main one is `basak-plant-world-BLE`: a living-room plant node that sends sensor values over BLE to an ESP32-C6 home hub
and can be updated over the air. How to set up, build and use the repo is in the [README](README.md).

| App (`applications/`) | What it is | MCUboot |
|---|---|---|
| [`basak-plant-world-BLE`](#basak-plant-world-ble) | Plant node: light, soil moisture, MQ-2 gas, BLE GATT, OTA | yes |
| [`ble_plant_tracker`](#ble_plant_tracker) | Predecessor of the plant node | yes |
| [`moisture_calibration`](#moisture_calibration) | Streams one soil sensor voltage to a PC script | no |
| [`ble_heartbeat`](#ble_heartbeat) | Heartbeat and light over BLE | no |
| [`ble_nus_peripheral_nrf54l15`](#ble_nus_peripheral_nrf54l15) | Nordic UART Service demo | no |
| [`Intr_Btn_LED_Blink`](#intr_btn_led_blink) | Button interrupt toggles the LEDs | no |
| [`light_sensor_tsl2591`](#light_sensor_tsl2591) | TSL2591 readings on the console | no |

The sections up to [Other apps](#other-apps) describe the plant node. The build and debug notes apply to all apps.

The hub side (scanning, pairing, relaying, the OTA relay) is in the ESP32C6-Zephyr-IoT-Projects repo:
[web_app/ARCHITECTURE.md](https://github.com/bbzorba/ESP32C6-Zephyr-IoT-Projects/blob/main/applications/web_app/ARCHITECTURE.md).

## basak-plant-world-BLE

Details of the sensors, GATT values and power settings are in the [app README](applications/basak-plant-world-BLE/README.md).

### Block diagram

```mermaid
flowchart LR
    subgraph HW["Sensors"]
        SOIL1["Soil sensor S1"]
        SOIL25["Soil sensors S2..S5"]
        ADS["ADS1115 ADC<br/>0x48"]
        TSL["TSL2591 light<br/>0x29"]
        MQ2["MQ-2 module<br/>+ 10k/20k divider"]
    end
    subgraph NRF["nRF54L15 application"]
        MAIN["main.c<br/>sample loop"]
        DRV["moisture.c, gas.c,<br/>light.c"]
        SVC["living_room_svc.c<br/>GATT service"]
        SMP["mcumgr SMP<br/>img + os groups"]
        OTA["ota.c<br/>watchdog, confirm"]
        BT["Zephyr BT host +<br/>SoftDevice Controller"]
        RRAM[("RRAM<br/>slots, bonds")]
    end
    HUB["ESP32-C6 home hub"]
    UPD["PC or phone"]

    SOIL1 -- "analog, P1.13" --> DRV
    SOIL25 -- "analog" --> ADS
    ADS -- "I2C22, P1.12/P1.11" --> DRV
    TSL -- "I2C22, P1.12/P1.11" --> DRV
    MQ2 -- "analog, P1.06" --> DRV
    DRV --> MAIN
    MAIN --> SVC
    MAIN --> OTA
    SVC --> BT
    BT --> SMP
    SMP --> RRAM
    OTA --> RRAM
    BT <-- "BLE, encrypted GATT + SMP" --> HUB
    BT <-. "BLE, passkey, SMP" .-> UPD
```

| File (`src/`) | Job |
|---|---|
| `main.c` | Start-up, advertising, connection and pairing callbacks, sample loop |
| `living_room_svc.c` | GATT service: heartbeat, light (milli-lux), moisture (6 bytes), gas (4 bytes) |
| `moisture.c` | S1 on the SAADC, S2..S5 on the ADS1115; millivolts to percent |
| `gas.c`, `gas_logic.c` | MQ-2 read and presence probe; pure maths, warm-up, alarm hysteresis |
| `light.c`, `light_logic.h` | TSL2591, powered only while sampling |
| `ota.c` | Watchdog, trial timer, confirm of a new image |

S6 no longer exists as a soil input (its pin is the gas input); its byte is always 255 (not available).
The committed `prj.conf` enables only S2..S4 (`CONFIG_APP_MOIST_ENABLED_MASK=0x0E`).

### Build

`make build APP=basak-plant-world-BLE` runs `west build` with sysbuild, which builds two images.

```mermaid
flowchart LR
    SRC["src/*.c, prj.conf,<br/>Kconfig, overlay"] --> APP["app image"]
    PASS["passkey.conf<br/>(not in git)"] --> APP
    CAL["moisture_cal.h<br/>(calibration)"] --> APP
    SB["sysbuild.conf"] --> BOOT["MCUboot image"]
    KEY["ED25519 signing key<br/>(not in git)"] --> BOOT
    KEY --> SIGN["imgtool signing"]
    APP --> SIGN
    BOOT --> HEX["build/mcuboot/zephyr/<br/>zephyr.hex"]
    SIGN --> OUT["build/basak-plant-world-BLE/zephyr/<br/>zephyr.signed.bin and .hex"]
    SIGN --> ZIP["build/dfu_application.zip"]
```

- The build stops if the passkey is not set (a `BUILD_ASSERT` in `main.c`).
- The Makefile passes the signing key path (`SIGN_KEY`) to sysbuild.
- `tools/prepare_build_dir.py` removes a build directory that was made from another source path.
- Add `WEST_BUILD_ARGS="-- -DEXTRA_CONF_FILE=debug.conf"` for a build with console and logs.
- Host test of the gas and light logic: see the app README.

### Flash layout

RRAM partitions come from the SDK's nRF54L15 partition file (seen in the built devicetree).

| Start | Size | Partition | Content |
|---|---|---|---|
| `0x0` | `0xF800` (62 KB) | `mcuboot` | Bootloader |
| `0x10000` | `0xB2000` (712 KB) | `image-0` (slot 0) | Running application (MCUboot header `0x800`, then code) |
| `0xC2000` | `0xB2000` (712 KB) | `image-1` (slot 1) | Uploaded update |
| `0x174000` | `0x9000` (36 KB) | `storage` | Settings: BLE bonds |

### Flash over USB

| Command | Interface | What it does |
|---|---|---|
| `make flash APP=basak-plant-world-BLE` | J-Link attached to WSL | `west flash --runner jlink` |
| `make flash-win APP=basak-plant-world-BLE` | Windows J-Link, SWD 4 MHz | Erases `0x0`-`0x174000`, loads MCUboot and the signed app, resets |

`flash-win` leaves the `storage` partition alone, so the bonds stay.

### Start sequence

1. Reset. The CPU starts MCUboot at `0x0`.
2. MCUboot looks for a pending update in slot 1. If one is marked for test, it swaps the slots (swap using move).
3. If the image booted last time was on trial and was not confirmed, MCUboot swaps the previous image back.
4. MCUboot checks the ED25519 signature of slot 0 and jumps to the application.
5. Zephyr start-up code sets up the vector table, memory, kernel and drivers. The TSL2591 driver is deferred.
6. `main()`:
   1. `ota_init()`: start the 120 s trial timer if the image is unconfirmed; start watchdog WDT31 (30 s).
   2. Put the unused external flash of the DK into deep power-down.
   3. `light_probe()` (I2C scan, TSL2591 init), `moisture_init()`, `gas_init()`.
   4. Register pairing callbacks, `bt_enable()`, `settings_load()` (bonds).
   5. Submit the advertising work, then enter the sample loop.
7. When advertising has started, `ota_ble_up()` confirms a trial image and stops the trial timer.

A failed sensor does not stop the start. If `bt_enable()` fails, `main()` returns. An unconfirmed image is then rebooted by the
trial timer, so MCUboot restores the old one.

### Threads and activity

| Context | Runs |
|---|---|
| Main thread | Sampling, gas check, heartbeat, watchdog feed |
| System work queue | `adv_work` (advertising), `param_work` (connection parameters), trial timeout |
| Bluetooth stack | Connection, security and pairing callbacks, GATT reads, CCC writes |
| mcumgr work queue | SMP requests (stack 3072 bytes) |

The app has no interrupt handlers of its own.

Main thread:

```mermaid
flowchart TD
    A["init, bt_enable"] --> B{"new subscriber?"}
    B -- "yes" --> C["heartbeat and sample due now"]
    B -- "no" --> D{"sample due?<br/>every 60 s"}
    C --> D
    D -- "yes" --> E["read light, moisture, gas<br/>notify all three"]
    D -- "no" --> F{"gas check due?<br/>every 10 s"}
    F -- "yes" --> G["read MQ-2"]
    G --> H{"alarm changed?"}
    H -- "yes" --> I["notify gas now"]
    H -- "no" --> J
    I --> J
    F -- "no" --> J{"heartbeat due?<br/>every 60 s"}
    E --> J
    J -- "yes" --> K["notify counter"]
    J -- "no" --> L["feed watchdog"]
    K --> L
    L --> M["sleep on semaphore until next deadline,<br/>20 s at most"]
    M --> B
```

If no MQ-2 is found three times in a row, the fast gas check stops and the pin is only probed with each sample.

Gas read (`gas_check`):

```mermaid
flowchart TD
    A["P1.06 as GPIO with pull-down, 2 ms"] --> B["ADC probe, then release pin"]
    B --> C{"at least 30 mV?"}
    C -- "no" --> NA["not available, no alarm"]
    C -- "yes" --> D["wait 5 ms, read ADC"]
    D --> E{"pin below 50 mV<br/>or ADC error?"}
    E -- "yes" --> NA
    E -- "no" --> F["convert to AO millivolts"]
    F --> G{"first 180 s?"}
    G -- "yes" --> W["warm-up flag, no alarm"]
    G -- "no" --> H["alarm on at 2000 mV,<br/>off below 1800 mV"]
```

Bluetooth events and work items:

```mermaid
flowchart TD
    CONN["connected / disconnected /<br/>recycled"] --> ADV["submit adv_work"]
    CCC["central enables moisture or gas notify"] --> SUB["lr_svc_subscribed:<br/>set sample_now, wake main"]
    SUB --> ADV
    ADV --> Q{"a subscribed central<br/>(the hub) connected?"}
    Q -- "yes" --> SLOW["advertise every 1-1.2 s"]
    Q -- "no" --> FAST["advertise every 100-150 ms"]
    SLOW --> UP["ota_ble_up: confirm trial image"]
    FAST --> UP
    SEC["security changed to level 2"] --> WAIT["param_work in 10 s"]
    WAIT --> REQ["request 400-500 ms interval,<br/>latency 0, timeout 20 s"]
```

If both connection slots (`CONFIG_BT_MAX_CONN=2`) are in use, advertising pauses until a disconnect.
The parameter request is made only for a level 2 link (Just Works). For a passkey link the hub sets the parameters itself.

### Pairing and access

| What | Needs |
|---|---|
| Sensor characteristics and their notifications | Encrypted link (Just Works is enough) |
| SMP characteristic (firmware update) | Encrypted and authenticated link (passkey) |

Pairing is LE Secure Connections only. The node is DisplayOnly with a fixed passkey from `passkey.conf`. It keeps up to 4 bonds.
A central that lost its keys may pair again and replace its old bond (`CONFIG_BT_SMP_ALLOW_UNAUTH_OVERWRITE=y`).

### Power saving

The CPU sleeps between deadlines and the BLE link stays up (no System OFF). I2C22 is off between transfers, the TSL2591 is
powered only while sampling, LEDs, console and logging are off in the normal build. TX power is +8 dBm because the link is weak.
The numbers and measurements are in the [app README](applications/basak-plant-world-BLE/README.md).

### Over-the-air update

| Path | Command | Tool |
|---|---|---|
| Through the hub (no Bluetooth on the PC) | `make ota-node APP=basak-plant-world-BLE` | `tools/hub_ota.py`, HTTP to the hub |
| PC Bluetooth (Windows) | `make ota-win APP=basak-plant-world-BLE` | `tools/ble_ota.py`, smpclient |
| Phone | nRF Connect Device Manager | Signed image or `dfu_application.zip` |

All three use mcumgr SMP and write slot 1. Bump `VERSION` for each release. Path through the hub:

```mermaid
sequenceDiagram
    participant PC as PC (hub_ota.py)
    participant HUB as Hub
    participant APP as Node app
    participant MCB as MCUboot
    PC->>HUB: open OTA window (HTTP with token)
    PC->>HUB: begin (size, image hash)
    HUB->>APP: pair with passkey, read image state
    loop 496-byte chunks
        PC->>HUB: chunk at offset
        HUB->>APP: SMP image upload to slot 1
        APP-->>HUB: next offset
        HUB-->>PC: next offset
    end
    PC->>HUB: finish
    HUB->>APP: mark slot 1 for test, reset
    APP->>MCB: reset
    MCB->>MCB: swap slots, check signature
    MCB->>APP: boot new image on trial
    APP->>APP: advertising up, confirm image
    HUB->>APP: read image state
    PC->>HUB: poll status
    HUB-->>PC: done, new version confirmed
```

The hub stores nothing of the image. After a dropped link the upload resumes at the node's offset.

Rollback: an unconfirmed image is reverted by MCUboot at the next reset. The reset comes from the watchdog (the main loop hangs)
or from the trial timer (not confirmed within 120 s).

### Debug

| Topic | How |
|---|---|
| Console | Only in the `debug.conf` build: UART20, J-Link VCOM1, 115200 8N1, TX P1.04, no RX |
| Serial monitor | `make monitor` (WSL) or `make monitor-win` (Windows) |
| Debugger | VS Code, Cortex-Debug with J-Link; "Debug: Active App" or "Attach" |
| Active app for F5 | `COMPILE_DIR` in the Makefile (the committed default is `ble_plant_tracker`) |
| Watchdog | Pauses while the debugger halts the CPU |

`.vscode/gen_debug_context.py` writes the ELF, GDB and SVD paths into `.vscode/settings.json` before a debug session.
The "Debug" configuration first does a clean rebuild (`make debug`).

Common faults noted in the repo:

| Symptom | Cause |
|---|---|
| Unconnected soil inputs show random values | No pull-downs without the shield PCB; clear their bit in the enable mask |
| Gas shows not available | No module, AO below about 70-90 mV (cold module), or wiring |
| Light shows not available | TSL2591 missing or read failed; a missing sensor is probed again every 10 min |
| `ota-node` cannot start | Hub without the node passkey, node not connected, unconfirmed image, or same image |

Wiring and shield design: [hw_design/README.md](applications/basak-plant-world-BLE/hw_design/README.md).

## Other apps

All of them use the same workspace, board and Makefile (`make build APP=<name>`, then `make flash` or `make flash-win`).
Apps without `sysbuild.conf` have no MCUboot and no over-the-air update.

### ble_plant_tracker

The predecessor, with the same BLE name, service UUIDs, signing, passkey and flash layout. The differences:

| | `ble_plant_tracker` (1.2.2) | `basak-plant-world-BLE` (1.5.0) |
|---|---|---|
| Soil sensors | S1..S6 | S1..S5 |
| MQ-2 gas and gas characteristic | no | yes |
| Console and logging | on | off (on with `debug.conf`) |
| Hub link request | latency 3, timeout 8 s | latency 0, timeout 20 s |

Start, update path and main loop are similar, without the gas part. See its [README](applications/ble_plant_tracker/README.md).

### moisture_calibration

Reads P1.13 four times a second and prints `CAL mv=... raw=...` on UART20. `tools/moisture_calib.py` on the PC waits for stable
dry and wet readings and writes `calibration/moisture_cal.json` and `moisture_cal.h`. Both plant apps include that header at
build time. Guide: [README](applications/moisture_calibration/README.md).

```mermaid
flowchart TD
    A["print CAL BOOT"] --> B["set up ADC"]
    B --> C{"ok?"}
    C -- "no" --> E["print error every 1 s"]
    E --> E
    C -- "yes" --> R["read ADC"]
    R --> P["print mV and raw, or error"]
    P --> S["sleep 250 ms"]
    S --> R
```

### ble_heartbeat

A first version of the living-room service with heartbeat and light. One connection, Just Works pairing, encrypted
characteristics. The main loop wakes every 500 ms to blink an LED and sends both values every 5 s. A light error is sent as 0.
`tools/ble_heartbeat_test.py` checks it from the PC.

### ble_nus_peripheral_nrf54l15

Advertises the Nordic UART Service. It answers `ping n` with `pong n`, echoes other text and sends button events.
GATT and message details are in its [README](applications/ble_nus_peripheral_nrf54l15/README.md). Test: `make ble-test`.

```mermaid
flowchart TD
    RX["NUS data received"] --> Q["message queue (8 entries)"]
    BTN["button changed"] --> Q
    M["main: wait on queue, 1 s timeout"] --> D{"message?"}
    Q --> M
    D -- "yes" --> S["send in MTU-sized notifications<br/>if connected"]
    D -- "no" --> L["toggle run LED"]
    S --> M
    L --> M
```

### Intr_Btn_LED_Blink

A GPIO interrupt on `sw0` gives a semaphore. The main thread waits on it, debounces for 30 ms, toggles four LEDs on a press and
then waits for the release. Bluetooth is enabled but does not advertise or scan.

### light_sensor_tsl2591

Reads the TSL2591 on I2C22 once a second and logs lux. Wiring: [hw_design](applications/light_sensor_tsl2591/hw_design/README.md).

## PC tests

`make ble-test` runs a PC test script on Windows Python with `bleak`, because WSL has no Bluetooth.
