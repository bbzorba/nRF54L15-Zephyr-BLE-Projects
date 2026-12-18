# basak-plant-world-WiFi (1.5.0)

Wi-Fi variant of `basak-plant-world-BLE` (same sensors and sensor code): the nRF54L15 DK node ("living room") reads a
TSL2591 lux sensor and up to six soil-moisture sensors every 60 s and publishes them **directly to an MQTT broker over
TLS**. Wi-Fi comes from an **ESP-01S (ESP8266, 1 MB flash) running Espressif AT firmware** on shield v4, driven over a
UART by Zephyr's `esp_at` driver. There is no BLE and no ESP32 hub in the data path; the home hub's live page / website
reads the same topics from the broker.

**Status: builds, NOT tested on hardware** (the ESP-01S is not connected yet). 1.5.0 replaces the nRF7002 EB II of 1.4.0.

## Hardware

nRF54L15 DK + sensor shield v4 (`hw_design/`, Fritzing) with the ESP-01S module. The module is powered from the shield's
own 3.3 V LDO (not from a DK pin: the ESP8266 draws ~170 mA peaks when transmitting); EN/CH_PD is pulled up on the board.

| Function | Pins |
|---|---|
| ESP-01S UART (UARTE00, 115200 8N1, no flow control) | nRF TX **P2.08** -> ESP RXD; ESP TXD -> 1 k -> nRF RX **P2.10** |
| ESP-01S reset | nRF **P2.06** -> ESP RST, open drain, active low |
| Sensor I2C (I2C22, same as the BLE app) | SDA P1.12, SCL P1.11: TSL2591 @0x29, ADS1115 @0x48 |
| S1 soil | P1.13 = AIN6 (SAADC) |
| S6 soil | P1.06 = AIN2 (SAADC) |
| S2..S5 soil | ADS1115 AIN0..AIN3 |
| Debug console (debug.conf only) | UART20 (P1.04/P1.05, J-Link VCOM1), like the BLE app |

P2.06 / P2.08 / P2.10 are DK trace pins and unused by the board devicetree. UARTE00 and SPIM00 are the same peripheral
instance, so the DK's external flash (`spi00`) is disabled (as in the BLE app). Pin overlay:
`boards/nrf54l15dk_nrf54l15_cpuapp.overlay`.

## ESP-01S AT firmware (required: AT 1.7.x)

The 1 MB ESP8266 cannot run ESP-AT 2.x, so the app uses the **NonOS AT 1.7.x** command set
(`CONFIG_WIFI_ESP_AT_VERSION_1_7`). Many ESP-01S modules ship with an older AT firmware (0.2x / 1.2 / 1.3), which lacks
`AT+CIPRECVMODE`/`AT+CIPRECVDATA` and `AT+CWJAP_CUR` behaviour the driver needs.

**Check:** connect the module to a USB-UART adapter (3.3 V logic, 115200 8N1, CR+LF), send `AT+GMR`. The first line must
read `AT version:1.7.x...`. Older: flash it.

**Flash (esptool):** download the "ESP8266 NonOS AT bin" 1.7.x (1.7.5 is the last) from Espressif
(<https://www.espressif.com/en/support/download/at>, archived sources/wiki: <https://github.com/espressif/ESP8266_AT>).
Put GPIO0 low while the module powers up/resets (flash mode), then, with the 8 Mbit / 1 MB package
(`esptool.py --chip esp8266 --port <port> --baud 115200 write_flash --flash_size 1MB --flash_mode dio ...`):

| File (1024 KB, 512+512 layout) | Offset |
|---|---|
| `boot_v1.7.bin` | 0x00000 |
| `user1.1024.new.2.bin` | 0x01000 |
| `esp_init_data_default_v08.bin` | 0xFC000 |
| `blank.bin` | 0x7E000 and 0xFE000 |

These offsets are from memory of the 1.7.x package layout and **must be checked against the `download.config` /
`readme.txt` inside the package you download** before flashing. Release GPIO0 and reset afterwards, then verify with
`AT+GMR`.

## Setup

1. `cp wifi.conf.example wifi.conf` and set `CONFIG_APP_WIFI_SSID` / `CONFIG_APP_WIFI_PSK` (open or WPA/WPA2-PSK; the
   AT 1.7 station mode has no WPA3). `wifi.conf` is git-ignored, the credentials exist only in your local build. Without
   it the node still samples, logs "No Wi-Fi SSID configured" (debug build) and retries.
2. MCUboot signing key: as in the BLE app (`/root/.secrets/nrf-node/node-signing-key.pem` or `keys/`, git-ignored).
3. Build / flash: `make build APP=basak-plant-world-WiFi` (add `BUILD_DIR=/root/build/basak-plant-world-WiFi` to build
   outside the tree), `make flash APP=basak-plant-world-WiFi` or `make flash-win ...`.
4. Debug console (UART20, logs one line per sample, Wi-Fi/MQTT events, ESP AT version): see `debug.conf` for the build
   command.
5. Firmware updates: over USB with `make flash`. No OTA over Wi-Fi. MCUboot and signed images stay; an image MCUboot starts
   on trial confirms itself after the first successful MQTT publish and is rolled back otherwise.

## TLS over the module (how it is wired)

The `esp_at` driver offloads at the **net_context level** (`CONFIG_NET_OFFLOAD`, selected by `WIFI_ESP_AT`), not as a
socket-offload implementation. Consequences:

- Zephyr's normal socket layer, DNS resolver (servers fetched from the module, `WIFI_ESP_AT_DNS_USE`), SNTP and MQTT
  library run unchanged on the offloaded interface; `CONFIG_NET_SOCKETS_OFFLOAD` stays **off**.
- The native TLS socket implementation (`CONFIG_NET_SOCKETS_SOCKOPT_TLS`, mbedTLS on the nRF54L15, registered at
  `CONFIG_NET_SOCKETS_TLS_PRIORITY`) captures `IPPROTO_TLS_1_2` sockets first, does the handshake itself and opens an
  ordinary TCP socket underneath, which the offload layer maps to `AT+CIPSTART/CIPSEND/CIPRECVDATA`. So the ESP8266 only
  ever sees TCP bytes: certificates are verified on the nRF side against the pinned CA, with host name check; there is no
  plaintext fallback anywhere. No socket priorities need tuning (that would matter only with `NET_SOCKETS_OFFLOAD` and a
  module doing TLS itself, which AT 1.7 does not do verifiably).
- DHCP runs inside the module; the driver adds the leased address to the interface (and removes it on disconnect), so
  `NET_DHCPV4` is off and `wifi.c` treats "IPv4 address added" as online.

## ## What it does

- **Wi-Fi**: station through the ESP-01S (open, WPA/WPA2-PSK), DHCP in the module, reconnect with backoff 5 s .. 5 min (`src/wifi.c`).
- **SNTP** (`pool.ntp.org`) for the `ts` field, retried every 30 s until synced, then every 6 h (`src/wallclock.c`).
- **MQTT 3.1.1 over TLS 1.2** to `CONFIG_APP_MQTT_BROKER` (default `broker.hivemq.com:8883`), CA pinned from
  `certs/amazon_root_ca1.der`, peer verification and host name check on, no plaintext fallback, keepalive 60 s, client id
  `bbz-plant-<device id>`; reconnect with backoff when Wi-Fi or the broker drops (`src/mqtt_pub.c`). The node opens one
  outgoing connection, no inbound services, no listening ports.
- **Sensors**: `light.c` / `moisture.c` identical to the BLE app.

### Topics (prefix `CONFIG_APP_MQTT_TOPIC_PREFIX`, default `bbzorba/home-hub/v1`, same as the ESP32 hub)

| Topic | Payload |
|---|---|
| `<prefix>/living_room/status` | retained `online` after connecting (repeated with every state); Last Will retained `offline` |
| `<prefix>/living_room/state` | retained JSON every `CONFIG_APP_MQTT_STATE_INTERVAL_S` (60 s) |

```json
{"ts":1766000000,"fw":"1.5.0","lux":123.456,"moisture":[40,55,-1],"rssi":-61,"uptime_s":3600}
```

`ts` Unix seconds, omitted until SNTP has synced. `lux` -1 = no reading. `moisture` = always 6 entries, percent for
S1..S6 by position; -1 = no reading or disabled (`CONFIG_APP_MOIST_ENABLED_MASK`, `prj.conf` currently 0x0E = S2..S4).
Same layout as the hub's `living_room.moisture`, so the website maps entries to plants the same way. `rssi` dBm of the AP.

**Security note:** the default broker is public: anyone who knows the topic can read it (and publish to it). Only sensor
values are sent (no network names, addresses or credentials). Use your own broker + CA (`certs/`) and credentials for
anything beyond that. No secrets are in the repo (`wifi.conf` is ignored).

## Build numbers (NCS v3.4.2, nrf54l15dk/nrf54l15/cpuapp, `make build`)

| | 1.5.0 (ESP-01S) | 1.4.0 (nRF7002 EB II) | Available |
|---|---|---|---|
| Flash (app image, slot0) | 200 712 B (28.2 %) | 595 868 B | 712 560 B |
| RAM (static, incl. heaps and stacks) | 98 696 B (37.7 %) | 216 344 B | 256 KB |
| Debug build (`debug.conf`) flash / RAM | 218 388 B / 100 872 B | | |
| MCUboot | 40 460 B | 40 460 B | 62 KB |

Tuning: `MBEDTLS_HEAP_SIZE` 36000, `HEAP_MEM_POOL_SIZE` 8192, TLS record buffers in 10752 (as on the hub) / out 2048,
24+24 net buffers of 128 B (the driver hands data over in chunks up to 2048 B), net/event stacks 1.5-2 KB. No compiler
warnings in app code; Kconfig prints deprecation notices for mbedTLS library symbols.

## Limitations

- **Untested on hardware**: UART pins, AT 1.7 handshake, heap/stack sizes and the TLS handshake over the module are
  unverified (expect to tune `MBEDTLS_HEAP_SIZE`, the MQTT thread stack in `mqtt_pub.c`, `WIFI_ESP_AT_*` buffers). If the
  module's AT firmware lacks passive receive, remove `CONFIG_WIFI_ESP_AT_PASSIVE_MODE`.
- ESP8266 is 2.4 GHz, WPA/WPA2-PSK or open only (no WPA3, no enterprise). Throughput is a few kB/s at 115200 baud: enough
  for one ~200 B message per minute; the TLS handshake (about 5-6 kB of certificates from the broker) takes seconds.
- RSSI comes from `AT+CWJAP?` through the Wi-Fi iface status; if the query fails `rssi` is reported as 0.
- No OTA over Wi-Fi.
- Shield pull-down caveat from the BLE app still applies: with unconnected inputs set `CONFIG_APP_MOIST_ENABLED_MASK`.
- Per-header calibration comes from `../moisture_calibration/calibration/moisture_cal.h` (as in the BLE app).
