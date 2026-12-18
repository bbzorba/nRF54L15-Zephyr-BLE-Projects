# basak-plant-world-WiFi (1.3.0)

Copy of `ble_plant_tracker` 1.2.2 (same BLE identity "living-room-node", services, UUIDs, MCUboot signing, passkey
handling) for the ESP32-C6 home hub (node `living_room`): TSL2591 lux (optional, may be absent) + up to 6 soil-moisture
sensors (S1 P1.13, S6 P1.06, S2..S5 = ADS1115 AIN0..3 @0x48 on I2C22). Per-header calibration comes from
`../moisture_calibration/calibration/moisture_cal.h`.

- Build/flash: `make build APP=basak-plant-world-BLE`, `make flash-win APP=basak-plant-world-BLE`, OTA `make ota-win APP=basak-plant-world-BLE`.
- Git-ignored (copied from `ble_plant_tracker`): `passkey.conf`, `keys/node-signing-key.pem`.
- Shield hardware design (Fritzing, tools): `hw_design/` (see its README).
- Full protocol/OTA details: root README and `ble_plant_tracker` sources.

## Enabled sensors (`CONFIG_APP_MOIST_ENABLED_MASK`)

Hex mask, bit0 = S1 .. bit5 = S6 (default 0x3F). A cleared bit means the sensor is not sampled and reports N/A (-1 at the hub). `prj.conf` sets 0x02 (only S2 on ADS A0) because unconnected inputs float without the shield's pull-downs; set it back to 0x3F when the shield PCB is used.
