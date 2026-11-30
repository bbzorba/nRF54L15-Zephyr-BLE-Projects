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
| `Intr_Btn_LED_Blink` | Plain GPIO button/LED demo (`led0..3`, `sw0`). |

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

## Build / flash / monitor

```sh
make                 # build the app selected at the top of the Makefile
make flash           # west flash --runner jlink
make monitor         # serial console, PORT=/dev/ttyACM1 by default
make build APP=Intr_Btn_LED_Blink   # build another app
make help            # all targets
```

## Debugging

VS Code + Cortex-Debug + J-Link: press **F5** ("Debug: Active App on nRF54L15
DK"). The pre-launch task reads the active app from the Makefile, rebuilds,
and writes GDB/SVD/ELF paths into `.vscode/settings.json`.

## Notes

- `_old_stm32_workspace/` holds the previous STM32F4 / Zephyr 3.7 files
  (git-ignored). Delete it once you no longer need it.
