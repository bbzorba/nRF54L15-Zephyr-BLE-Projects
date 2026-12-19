# basak-plant-world-BLE (1.3.0)

Copy of `ble_plant_tracker` 1.2.2 (same BLE identity "living-room-node", services, UUIDs, MCUboot signing, passkey
handling) for the ESP32-C6 home hub (node `living_room`): TSL2591 lux (optional, may be absent) + up to 6 soil-moisture
sensors (S1 P1.13, S6 P1.06, S2..S5 = ADS1115 AIN0..3 @0x48 on I2C22). Per-header calibration comes from
`../moisture_calibration/calibration/moisture_cal.h`.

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

## Link tuning (2026-12-19, measured from the hub's MQTT/status)

Node in the living room, hub about -90 dBm away. 30-minute windows, node 100 % online and no offline episode in all of them:

| Step | Node / hub | Hub-side RSSI (mean, min) |
|---|---|---|
| Baseline | node 1.3.2 (0 dBm), hub 1.3.18 | -90.1, -96 dBm |
| Control (hub relay code) | node 1.3.3, hub 1.3.20 | -89.5, -93 dBm |
| **Node TX +8 dBm** (`CONFIG_BT_CTLR_TX_PWR_PLUS_8`, 1.3.4) | node 1.3.4, hub 1.3.22 | **-82.5, -89 dBm** (kept) |
| + hub TX +9 dBm (`CONFIG_APP_BLE_TX_PWR_DBM=9`) | node 1.3.4, hub 1.3.23 | -85.0, -95 dBm (not better: the hub's RSSI is set by the node's TX; reverted to the +3 dBm default, hub 1.3.24) |

The hub (central) applies the connection parameters itself (500 ms interval, latency 3, 8 s supervision timeout);
the node's own request only covers Just Works links and never fires for the hub's authenticated link.

## Enabled sensors (`CONFIG_APP_MOIST_ENABLED_MASK`)

Hex mask, bit0 = S1 .. bit5 = S6 (default 0x3F). A cleared bit means the sensor is not sampled and reports N/A (-1 at the hub). `prj.conf` sets 0x02 (only S2 on ADS A0) because unconnected inputs float without the shield's pull-downs; set it back to 0x3F when the shield PCB is used.
