# ============================================================
# nRF54L15 DK BLE Workspace (nRF Connect SDK) - Makefile
# Target host: Linux / WSL2 (Ubuntu)
#
# Select the application below (or pass APP=... on the command line), then:
#   make setup          -> one-time: venv, west update, Python deps, Zephyr SDK
#   make                -> build
#   make flash          -> flash the nRF54L15 DK via its on-board J-Link
#   make monitor        -> serial console
#   make flashmonitor-auto
#
# WSL2 USB: attach the DK from Windows with usbipd-win first, e.g.
#   make usb-list
#   make usb-attach BUSID=2-3
# ...or skip usbipd and use the Windows J-Link install + Windows COM port:
#   make flash-win monitor-win
# ============================================================

# --- Select application to build (uncomment one) ---
COMPILE_DIR ?= applications/ble_plant_tracker
#COMPILE_DIR ?= applications/basak-plant-world-BLE
#COMPILE_DIR ?= applications/ble_heartbeat
#COMPILE_DIR ?= applications/ble_nus_peripheral_nrf54l15
#COMPILE_DIR ?= applications/Intr_Btn_LED_Blink

# APP=<name> is a shortcut for COMPILE_DIR=applications/<name>
ifdef APP
COMPILE_DIR := applications/$(APP)
endif

BOARD       ?= nrf54l15dk/nrf54l15/cpuapp

BUILD_DIR   ?= $(COMPILE_DIR)/build
BAUD        ?= 115200

# The DK's J-Link exposes two VCOMs; the app console (UART20) is VCOM1,
# usually /dev/ttyACM1 in WSL. Check with `make ports`.
PORT        ?= /dev/ttyACM1

# west flash runner: jlink (SEGGER J-Link in WSL) or nrfutil (if installed)
FLASH_RUNNER ?= jlink
FLASH_ARGS  ?= --runner $(FLASH_RUNNER)

# Fallback without usbipd: drive the J-Link through its Windows install and read
# the console from the Windows COM port (VCOM1 of the DK, see Device Manager).
JLINK_DEVICE ?= nRF54L15_M33
WIN_JLINK   ?= $(shell ls -d "/mnt/c/Program Files/SEGGER"/JLink_V*/JLink.exe 2>/dev/null | sort -V | tail -1)
WIN_COM     ?= COM24

# Extra args, e.g. WEST_BUILD_ARGS="-- -DCONFIG_DEBUG_OPTIMIZATIONS=y"
WEST_BUILD_ARGS ?=

# MCUboot signing key (apps with a sysbuild.conf, e.g. ble_plant_tracker): kept
# off NTFS and out of git. Override with SIGN_KEY=... or in the git-ignored
# local.mk. Falls back to <app>/keys/ (git-ignored backup) if the default is absent.
-include local.mk
SIGN_KEY ?= $(firstword $(wildcard /root/.secrets/nrf-node/node-signing-key.pem $(COMPILE_DIR)/keys/node-signing-key.pem))
SYSBUILD_ON := $(wildcard $(COMPILE_DIR)/sysbuild.conf)
SIGN_ARGS = $(if $(and $(SYSBUILD_ON),$(SIGN_KEY)),-- -DSB_CONFIG_BOOT_SIGNATURE_KEY_FILE=\"$(abspath $(SIGN_KEY))\")

# --- Toolchain / Python ---
SDK_VERSION ?= 1.0.1
ZEPHYR_SDK_INSTALL_DIR ?= $(HOME)/zephyr-sdk-$(SDK_VERSION)
SDK_TOOLCHAINS ?= arm-zephyr-eabi
export ZEPHYR_SDK_INSTALL_DIR
export ZEPHYR_TOOLCHAIN_VARIANT := zephyr

# Zephyr 4.4 / NCS 3.4 need Python >= 3.12 (Ubuntu 22.04's default python3 is older).
HOST_PYTHON ?= $(firstword $(shell command -v python3.14 python3.13 python3.12 python3 2>/dev/null))

VENV        := .venv
PYTHON      := $(VENV)/bin/python
WEST        := $(PYTHON) -m west
VENV_MARKER := $(VENV)/.deps-installed

# Put the workspace venv first on PATH so CMake finds its Python (and not e.g. an
# activated venv from another project), and so west and its tools are found.
export PATH := $(CURDIR)/$(VENV)/bin:$(PATH)
unexport VIRTUAL_ENV

# ============================================================
.DEFAULT_GOAL := build
.PHONY: help setup sdk prebuild-clean-stale build flash clean pristine \
        build-flash update debug monitor flashmonitor-auto menuconfig \
        usb-list usb-attach usb-detach ports print-vars _gen-debug-context \
        flash-win monitor-win flashmonitor-win ble-test ota-win \
        usb-autoattach-on usb-autoattach-off usb-autoattach-status

help:
	@echo "Usage: make [target] [APP=<name>|COMPILE_DIR=...] [BOARD=...] [PORT=...]"
	@echo "  setup             - venv (Python >= 3.12), west update, Python deps, Zephyr SDK"
	@echo "  sdk               - install Zephyr SDK $(SDK_VERSION) ($(SDK_TOOLCHAINS))"
	@echo "  build             - build the selected application"
	@echo "  flash             - flash the DK (west flash --runner $(FLASH_RUNNER))"
	@echo "  build-flash       - build then flash"
	@echo "  monitor           - picocom on PORT=$(PORT) (Ctrl+A Ctrl+X to exit, MONITOR_LOG=file to save)"
	@echo "  flashmonitor-auto - build, flash, then monitor"
	@echo "  clean / pristine  - delete build dir / force a pristine rebuild"
	@echo "  menuconfig        - Kconfig menuconfig for the selected app"
	@echo "  update            - west update (re-sync nRF Connect SDK)"
	@echo "  debug             - clean build, then press F5 in VS Code (J-Link)"
	@echo "  ports             - list serial ports visible in WSL"
	@echo "  usb-list          - list Windows USB devices (usbipd.exe list)"
	@echo "  usb-attach BUSID= - attach a Windows USB device to WSL (usbipd.exe attach --wsl)"
	@echo "  usb-detach BUSID= - detach it again"
	@echo "  usb-autoattach-on - keep the J-Link ($(USB_HWID)) attached to WSL automatically (survives replug/reboot)"
	@echo "  usb-autoattach-off / usb-autoattach-status"
	@echo "  flash-win         - flash via the Windows J-Link install (no usbipd needed)"
	@echo "  monitor-win       - serial console on Windows port WIN_COM=$(WIN_COM) (Ctrl+C to exit)"
	@echo "  flashmonitor-win  - build, flash-win, monitor-win"
	@echo "  ble-test          - BLE ping/pong test from the PC (BLE_TEST_ARGS='--count 10 --listen 15')"
	@echo "  ota-win           - firmware update over BLE from the Windows PC (passkey pairing + mcumgr SMP)"
	@echo ""
	@echo "COMPILE_DIR=$(COMPILE_DIR)"
	@echo "BOARD=$(BOARD)"
	@echo "PORT=$(PORT)"

print-vars:
	@echo "COMPILE_DIR=$(COMPILE_DIR)"
	@echo "BOARD=$(BOARD)"
	@echo "BUILD_DIR=$(BUILD_DIR)"
	@echo "PORT=$(PORT)"
	@echo "ZEPHYR_SDK_INSTALL_DIR=$(ZEPHYR_SDK_INSTALL_DIR)"

# ------------------------------------------------------------ bootstrap
$(PYTHON):
	@test -n "$(HOST_PYTHON)" || { echo "ERROR: no python3 found"; exit 1; }
	@$(HOST_PYTHON) -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' || \
		{ echo "ERROR: $(HOST_PYTHON) is too old; nRF Connect SDK v3.4 needs Python >= 3.12"; \
		  echo "       sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt install python3.12-venv"; exit 1; }
	$(HOST_PYTHON) -m venv $(VENV)
	$(PYTHON) -m pip install --upgrade pip west

# west update + Python requirements (re-run when the manifest changes)
$(VENV_MARKER): $(PYTHON) manifest-local/west.yml
	@test -d .west || $(WEST) init -l manifest-local
	$(WEST) update --narrow -o=--depth=1
	$(PYTHON) -m pip install -r requirements.txt
	@touch $@

$(ZEPHYR_SDK_INSTALL_DIR)/sdk_version:
	$(WEST) sdk install --version $(SDK_VERSION) --install-dir $(ZEPHYR_SDK_INSTALL_DIR) \
		--gnu-toolchains $(SDK_TOOLCHAINS)

setup: $(VENV_MARKER) sdk

sdk: $(VENV_MARKER) $(ZEPHYR_SDK_INSTALL_DIR)/sdk_version
	@for t in $(SDK_TOOLCHAINS); do \
		test -d "$(ZEPHYR_SDK_INSTALL_DIR)/gnu/$$t" -o -d "$(ZEPHYR_SDK_INSTALL_DIR)/$$t" || \
		  { echo ">>> Installing missing toolchain $$t"; \
		    "$(ZEPHYR_SDK_INSTALL_DIR)/setup.sh" -t $$t -c || exit 1; }; \
	done

update: $(PYTHON)
	$(PYTHON) -m pip install --upgrade pip west
	$(WEST) update --narrow -o=--depth=1
	$(PYTHON) -m pip install -r requirements.txt
	@touch $(VENV_MARKER)

# ------------------------------------------------------------ build / flash
prebuild-clean-stale: $(VENV_MARKER)
	$(PYTHON) tools/prepare_build_dir.py --build-dir "$(BUILD_DIR)" --source-dir "$(COMPILE_DIR)"

build: $(VENV_MARKER) prebuild-clean-stale
	$(WEST) build -b $(BOARD) $(COMPILE_DIR) -d $(BUILD_DIR) --pristine=auto $(WEST_BUILD_ARGS) $(SIGN_ARGS)

pristine: $(VENV_MARKER) prebuild-clean-stale
	$(WEST) build -b $(BOARD) $(COMPILE_DIR) -d $(BUILD_DIR) --pristine=always $(WEST_BUILD_ARGS) $(SIGN_ARGS)

menuconfig: $(VENV_MARKER)
	$(WEST) build -d $(BUILD_DIR) -t menuconfig

flash: $(VENV_MARKER)
	@$(WEST) flash -d $(BUILD_DIR) $(FLASH_ARGS) || { \
		echo ""; \
		echo ">>> Flash failed. Is the DK's J-Link attached to WSL? Check 'make ports'."; \
		echo "    Attach it:   make usb-list ; make usb-attach BUSID=<x-y>"; \
		echo "    Or use the Windows J-Link instead:   make flash-win"; \
		exit 1; }

# Hex files to flash: with MCUboot (sysbuild.conf), the bootloader plus the
# signed app; otherwise the app (<build>/<app>/zephyr with sysbuild, <build>/zephyr plain).
# With MCUboot, the range up to the settings partition (0x174000, bonds) is
# erased first so no stale image/swap state is left in slot 0/1.
APP_HEX = $(if $(SYSBUILD_ON),$(wildcard $(BUILD_DIR)/mcuboot/zephyr/zephyr.hex $(BUILD_DIR)/$(notdir $(COMPILE_DIR))/zephyr/zephyr.signed.hex),$(firstword $(wildcard $(BUILD_DIR)/$(notdir $(COMPILE_DIR))/zephyr/zephyr.hex $(BUILD_DIR)/zephyr/zephyr.hex)))
FLASH_ERASE ?= $(if $(SYSBUILD_ON),erase 0x0 0x174000)
WIN_JLINK_SCRIPT = $(BUILD_DIR)/flash-win.jlink

flash-win:
	@test -n "$(WIN_JLINK)" -a -f "$(WIN_JLINK)" || { echo "ERROR: Windows J-Link not found; set WIN_JLINK=/mnt/c/.../JLink.exe"; exit 1; }
	@test -n "$(APP_HEX)" || { echo "ERROR: no hex in $(BUILD_DIR) - run 'make build' first"; exit 1; }
	@test -z "$(SYSBUILD_ON)" -o $(words $(APP_HEX)) -eq 2 || { echo "ERROR: need mcuboot + signed app hex in $(BUILD_DIR) - run 'make build'"; exit 1; }
	@echo ">>> Flashing $(APP_HEX) via $(WIN_JLINK)"
	@{ printf 'r\n'; $(if $(FLASH_ERASE),printf '%s\n' "$(FLASH_ERASE)";) \
	   for f in $(APP_HEX); do printf 'loadfile "%s"\n' "$$(wslpath -w "$$f")"; done; \
	   printf 'r\ng\nq\n'; } > "$(WIN_JLINK_SCRIPT)"
	"$(WIN_JLINK)" -nogui 1 -if swd -speed 4000 -device $(JLINK_DEVICE) -autoconnect 1 \
		-ExitOnError 1 -CommanderScript "$$(wslpath -w "$(WIN_JLINK_SCRIPT)")"

monitor-win:
	@echo ">>> Windows serial monitor on $(WIN_COM) @ $(BAUD) (Ctrl+C to exit)"
	powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$$(wslpath -w tools/monitor.ps1)" -ComPort $(WIN_COM) -Baud $(BAUD)

flashmonitor-win: build flash-win monitor-win

# ------------------------------------------------------------ BLE test central
# tools/ble_nus_test.py acts as the BLE central (ping/pong against the DK).
# WSL2 has no Bluetooth, so it runs on Windows Python using the PC's adapter;
# a venv with `bleak` is created in %LOCALAPPDATA%\nus-ble-test-venv on first use.
WIN_PY        ?= py.exe
SMPCLIENT_VER ?= 7.4.0
BLE_TEST_ARGS ?=
BLE_TEST_SCRIPT ?= tools/ble_nus_test.py

ble-test:
	@venv_win="$$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')\\nus-ble-test-venv"; \
	 py="$$(wslpath "$$venv_win")/Scripts/python.exe"; \
	 if [ ! -x "$$py" ]; then \
	   printf ">>> Creating Windows venv %s (bleak)\n" "$$venv_win"; \
	   $(WIN_PY) -3 -m venv "$$venv_win" && "$$py" -m pip install -q bleak || exit 1; \
	 fi; \
	 "$$py" "$$(wslpath -w $(BLE_TEST_SCRIPT))" $(BLE_TEST_ARGS)

# ------------------------------------------------------------ OTA over BLE
# Firmware update of a running node over BLE (mcumgr SMP), from Windows
# (WSL2 has no Bluetooth). tools/ble_ota.py pairs with the passkey from
# <app>/passkey.conf (read from the file, never on a command line), uploads
# the signed image, marks it for test, resets the node and waits until it
# runs and has confirmed the new image. Venv %USERPROFILE%\.nrf-ota-venv
# (not under AppData: the Claude desktop app redirects AppData writes).
#   make ota-win APP=ble_plant_tracker [OTA_ARGS="--name living-room-node"]
OTA_IMAGE ?= $(BUILD_DIR)/$(notdir $(COMPILE_DIR))/zephyr/zephyr.signed.bin
OTA_ARGS  ?=

ota-win:
	@test -f "$(OTA_IMAGE)" || { echo "ERROR: no $(OTA_IMAGE) - run 'make build' first"; exit 1; }
	@venv_win="$$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')\\.nrf-ota-venv"; \
	 py="$$(wslpath "$$venv_win")/Scripts/python.exe"; \
	 if [ ! -x "$$py" ]; then \
	   printf ">>> Creating Windows venv %s (smpclient, bleak)\n" "$$venv_win"; \
	   $(WIN_PY) -3 -m venv "$$venv_win" && "$$py" -m pip install -q "smpclient[ble]==$(SMPCLIENT_VER)" || exit 1; \
	 fi; \
	 "$$py" "$$(wslpath -w tools/ble_ota.py)" --passkey-file "$$(wslpath -w $(COMPILE_DIR)/passkey.conf)" \
	   "$$(wslpath -w $(OTA_IMAGE))" $(OTA_ARGS)

# Firmware update of the node THROUGH THE HUB over Wi-Fi + BLE (no Bluetooth on
# the PC needed), see tools/hub_ota.py. The hub is the ESP32 repo's web_app
# (fw >= 1.3.19, node passkey in its wifi.conf); HUB_IP defaults to the home hub.
#   make ota-node APP=basak-plant-world-BLE [HUB_IP=192.168.178.172] [OTA_IMAGE=...]
ota-node:
	@test -f "$(OTA_IMAGE)" || { echo "ERROR: no $(OTA_IMAGE) - run 'make build' first"; exit 1; }
	$(HOST_PYTHON) tools/hub_ota.py $(if $(HUB_IP),--hub-ip $(HUB_IP),) $(OTA_IMAGE)

clean:
	$(HOST_PYTHON) tools/clean_build_dir.py --build-dir "$(BUILD_DIR)"

build-flash: build flash

flashmonitor-auto: build flash monitor

debug: clean build
	@echo ""
	@echo ">>> Build ready. Press F5 in VS Code to start the debug session."

# ------------------------------------------------------------ serial / USB
# Serial console with picocom (exit: Ctrl+A Ctrl+X).
# MONITOR_LOG=file.log also saves the session to a file.
MONITOR_LOG ?=

monitor:
	@command -v picocom >/dev/null || { echo "ERROR: picocom not installed: sudo apt install picocom"; exit 1; }
	@test -e "$(PORT)" || { echo "ERROR: $(PORT) not found. Attach the board to WSL (make usb-autoattach-on / usb-attach) or pass PORT=..."; $(MAKE) --no-print-directory ports; exit 1; }
	@echo ">>> picocom on $(PORT) @ $(BAUD) (exit: Ctrl+A Ctrl+X)"
	picocom -b $(BAUD) $(if $(MONITOR_LOG),--logfile $(MONITOR_LOG)) $(PORT)

ports:
	@echo "Serial ports visible in WSL:"
	@ls -l /dev/serial/by-id/ 2>/dev/null || ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null || echo "  (none - attach the board with: make usb-attach BUSID=<x-y>)"

usb-list:
	usbipd.exe list

usb-attach:
	@test -n "$(BUSID)" || { echo "Usage: make usb-attach BUSID=<x-y>  (see make usb-list)"; exit 1; }
	@echo ">>> If this fails with 'not shared', run once in an *admin* Windows terminal:"
	@echo "      usbipd bind --busid $(BUSID)"
	usbipd.exe attach --wsl --busid $(BUSID)

usb-detach:
	@test -n "$(BUSID)" || { echo "Usage: make usb-detach BUSID=<x-y>"; exit 1; }
	usbipd.exe detach --busid $(BUSID)

# Auto-attach: a per-user Windows scheduled task runs
# `usbipd attach --wsl --hardware-id $(USB_HWID) --auto-attach` hidden at logon,
# so the DK is re-attached to WSL after every replug (no admin rights needed).
USB_HWID ?= 1366:1069
USB_AUTOATTACH_PS = powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$$(wslpath -w tools/usb-autoattach.ps1)" -HardwareId $(USB_HWID)

usb-autoattach-on:
	@$(USB_AUTOATTACH_PS) -Action Enable

usb-autoattach-off:
	@$(USB_AUTOATTACH_PS) -Action Disable

usb-autoattach-status:
	@$(USB_AUTOATTACH_PS) -Action Status

_gen-debug-context:
	$(PYTHON) .vscode/gen_debug_context.py
