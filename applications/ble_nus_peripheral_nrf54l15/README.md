# ble_nus_peripheral_nrf54l15

BLE peripheral for the **nRF54L15 DK** (`nrf54l15dk/nrf54l15/cpuapp`). It
advertises as `nRF54L15-BLE` and exposes the Nordic UART Service (NUS), so any
BLE central (an ESP32-C6-DevKitC, nRF Connect for Mobile, ...) can talk to it.

## GATT interface for the central

| Item            | UUID                                   | Properties                 |
|-----------------|----------------------------------------|----------------------------|
| NUS service     | `6E400001-B5A3-F393-E0A9-E50E24DCCA9E` | in advertising data        |
| NUS RX          | `6E400002-B5A3-F393-E0A9-E50E24DCCA9E` | write, write w/o response  |
| NUS TX          | `6E400003-B5A3-F393-E0A9-E50E24DCCA9E` | notify (enable via CCCD)   |

## Messages (plain ASCII)

| Direction        | Payload                                          |
|------------------|--------------------------------------------------|
| central → nRF    | `ping <n>` (anything else is echoed back)        |
| nRF → central    | `pong <n>` / `echo <text>`                       |
| nRF → central    | `button <0-3> pressed` / `button <0-3> released` |

LEDs: LED0 = running (blink), LED1 = connected, LED2 = toggles on every RX.

## Build / flash / console (from the repo root)

```sh
make build
make flash
make monitor          # PORT=/dev/ttyACM1 by default (DK VCOM1)
```
