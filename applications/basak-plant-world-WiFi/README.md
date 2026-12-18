# basak-plant-world-WiFi (1.4.0)

Wi-Fi variant of `basak-plant-world-BLE` (same sensors and sensor code): the nRF54L15 DK node ("living room") reads a
TSL2591 lux sensor and up to six soil-moisture sensors every 60 s and publishes them **directly to an MQTT broker over
TLS** (station mode on the nRF7002 EB II). There is no BLE and no ESP32 hub in the data path any more; the home hub's
live page / website reads the same topics from the broker.

**Status: builds, NOT tested on hardware** (the EB II is not bought yet). Wi-Fi on the nRF54L15 is marked experimental
in nRF Connect SDK (v3.4.x, `WIFI_NRF70` experimental).

## Hardware

nRF54L15 DK + sensor shield v3 (`hw_design/`, Fritzing) + **nRF7002 EB II** on the DK's P1 expansion header
(NCS shield `nrf7002eb2`, selected in `CMakeLists.txt`, so a plain `make build` includes it).

| Function | Pins |
|---|---|
| nRF70 (EB II) SPI22 | SCK P1.11, MISO P1.07, MOSI P1.06, CS P1.10, BUCKEN P1.04, IOVDD P1.05, HOST_IRQ P1.14 |
| Sensor I2C (**I2C21**) | SDA P1.08, SCL P1.09: TSL2591 @0x29, ADS1115 @0x48 |
| S1 soil | P1.13 = AIN6 (SAADC) |
| S6 soil | P1.12 = AIN5 (SAADC) |
| S2..S5 soil | ADS1115 AIN0..AIN3 |
| Debug console | UART30 (shield overlay moved it off UART20, whose pins P1.04/P1.05 belong to the EB II) |

TWIM22 and SPIM22 are the same peripheral instance, and the EB II uses SPI22, so the sensors moved from I2C22 (BLE
variant) to I2C21. The DK push buttons (P1.13 / P1.09 / P1.08) and LED3 (P1.14 = HOST_IRQ) are removed from the
devicetree so nothing claims those pins. Pin overlay: `boards/nrf54l15dk_nrf54l15_cpuapp.overlay`.

## Setup

1. `cp wifi.conf.example wifi.conf` and set `CONFIG_APP_WIFI_SSID` / `CONFIG_APP_WIFI_PSK` (WPA2-Personal; add
   `CONFIG_APP_WIFI_SECURITY_SAE=y` for WPA3-only networks). `wifi.conf` is git-ignored, the credentials exist only in
   your local build. Without it the node still samples, logs "No Wi-Fi SSID configured" (debug build) and retries.
2. MCUboot signing key: as in the BLE app (`/root/.secrets/nrf-node/node-signing-key.pem` or `keys/`, git-ignored).
3. Build / flash: `make build APP=basak-plant-world-WiFi` (add `BUILD_DIR=/root/build/basak-plant-world-WiFi` to build
   outside the tree), `make flash APP=basak-plant-world-WiFi` or `make flash-win ...`.
4. Debug console (UART30, logs one line per sample, Wi-Fi/MQTT events): see `debug.conf` for the build command.
5. Firmware updates: over USB with `make flash`. OTA over Wi-Fi is out of scope (BLE mcumgr was removed). MCUboot and
   signed images stay; an image MCUboot starts on trial confirms itself after the first successful MQTT publish and is
   rolled back (watchdog 30 s / 10 min trial timer) otherwise.

## What it does

- **Wi-Fi**: station, WPA2/WPA3-Personal, DHCPv4, reconnect with backoff 5 s .. 5 min (`src/wifi.c`).
- **SNTP** (`pool.ntp.org`) for the `ts` field, retried every 30 s until synced, then every 6 h (`src/wallclock.c`).
- **MQTT 3.1.1 over TLS 1.2** to `CONFIG_APP_MQTT_BROKER` (default `broker.hivemq.com:8883`), CA pinned from
  `certs/amazon_root_ca1.der`, peer verification and host name check on, no plaintext fallback, keepalive 60 s, client id
  `bbz-plant-<device id>`; reconnect with backoff when Wi-Fi or the broker drops (`src/mqtt_pub.c`). The node opens one
  outgoing connection, no inbound services, no listening ports.
- **Sensors**: `light.c` / `moisture.c` unchanged in behaviour (only pins / bus instance differ).

### Topics (prefix `CONFIG_APP_MQTT_TOPIC_PREFIX`, default `bbzorba/home-hub/v1`, same as the ESP32 hub)

| Topic | Payload |
|---|---|
| `<prefix>/living_room/status` | retained `online` after connecting (repeated with every state); Last Will retained `offline` |
| `<prefix>/living_room/state` | retained JSON every `CONFIG_APP_MQTT_STATE_INTERVAL_S` (60 s) |

```json
{"ts":1766000000,"fw":"1.4.0","lux":123.456,"moisture":[40,55,-1],"rssi":-61,"uptime_s":3600}
```

`ts` Unix seconds, omitted until SNTP has synced. `lux` -1 = no reading. `moisture` = always 6 entries, percent for
S1..S6 by position; -1 = no reading or disabled (`CONFIG_APP_MOIST_ENABLED_MASK`, `prj.conf` currently 0x0E = S2..S4).
Same layout as the hub's `living_room.moisture`, so the website maps entries to plants the same way. `rssi` dBm of the AP.

**Security note:** the default broker is public: anyone who knows the topic can read it (and publish to it). Only sensor
values are sent (no network names, addresses or credentials). Use your own broker + CA (`certs/`) and credentials for
anything beyond that. No secrets are in the repo (`wifi.conf` is ignored).

## Build numbers (NCS v3.4.2, nrf54l15dk/nrf54l15/cpuapp, `make build`)

| | Used | Available |
|---|---|---|
| Flash (app image, slot0) | 595 868 B (83.6 %) | 712 560 B |
| RAM (static, incl. heaps and stacks) | 216 344 B (82.5 %) | 256 KB |
| MCUboot | 40 460 B | 62 KB |

(BLE variant for comparison: 182 768 B flash, 51 892 B RAM.) RAM is tight: settings follow
`nrf/samples/net/mqtt` (nRF54L15 + nRF70): `HEAP_MEM_POOL_SIZE` 30000, `NRF_WIFI_DATA_HEAP_SIZE` 40000, `NRF_WIFI_CTRL_HEAP_SIZE`
15000, `MBEDTLS_HEAP_SIZE` 48000, 6 RX/TX packet buffers. The TLS record buffers are trimmed (in 10752 as on the hub, out
2048 instead of 16384 each) to leave handshake headroom in the mbedTLS heap. Kconfig prints "deprecated/experimental"
notices for library symbols (mbedTLS, wpa_supplicant, nRF70); there are no compiler warnings in app code.

## Limitations

- Untested on hardware; heap/stack sizes and the TLS handshake with the broker are unverified until the EB II arrives
  (expect to tune `MBEDTLS_HEAP_SIZE`, the MQTT thread stack in `mqtt_pub.c`, net buffers).
- Wi-Fi support on nRF54L15 is experimental in NCS. No coexistence with BLE (BLE is removed).
- No OTA over Wi-Fi, 2.4 GHz and 5 GHz band selection is left to the AP (`WIFI_FREQ_BAND_UNKNOWN`).
- Shield pull-down caveat from the BLE app still applies: with unconnected inputs set `CONFIG_APP_MOIST_ENABLED_MASK`.
- Per-header calibration comes from `../moisture_calibration/calibration/moisture_cal.h` (as in the BLE app).
