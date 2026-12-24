/*
 * "Living room" GATT service (custom 128-bit UUIDs, shared with the ESP32-C6
 * hub's ble_central app - keep both in sync).
 *
 *   service    a7c10001-1b2c-4d3e-8f90-6c6976696e67
 *   heartbeat  a7c10002-...  uint32 LE counter, read + notify, every 5 s
 *   light_lux  a7c10003-...  uint32 LE milli-lux, read + notify
 *   moisture   a7c10004-...  N x uint8 soil moisture % (0..100, 255 = no reading),
 *                         one byte per sensor in order, read + notify
 *
 *   gas        a7c10005-...  MQ-2 gas, 4 bytes, read + notify:
 *                         uint16 LE gas_mv (AO millivolts, 0xFFFF = N/A),
 *                         uint8 flags (bit0 = alarm, bit1 = warm-up), uint8 reserved = 0
 *
 * All values need an encrypted link (LESC Just Works bond is enough).
 */
#ifndef LIVING_ROOM_SVC_H_
#define LIVING_ROOM_SVC_H_

#include <stdbool.h>
#include <stdint.h>

#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/uuid.h>

#define LR_UUID_BASE(n) BT_UUID_128_ENCODE(0xa7c10000 | (n), 0x1b2c, 0x4d3e, 0x8f90, 0x6c6976696e67)
#define LR_UUID_SVC_VAL       LR_UUID_BASE(1)
#define LR_UUID_HEARTBEAT_VAL LR_UUID_BASE(2)
#define LR_UUID_LUX_VAL       LR_UUID_BASE(3)
#define LR_UUID_MOIST_VAL     LR_UUID_BASE(4)
#define LR_UUID_GAS_VAL       LR_UUID_BASE(5)

/* True for the hub: this central has the heartbeat notifications on. */
bool lr_svc_is_subscribed(struct bt_conn *conn);

/* Notify subscribed centrals (no-op when nobody is subscribed). */
void lr_svc_heartbeat_update(uint32_t counter);

/* Hook for a light-sensor module: value in milli-lux. */
void lr_svc_lux_update(uint32_t milli_lux);

/* Soil moisture percent per sensor (n bytes, 255 = invalid). */
void lr_svc_moisture_update(const uint8_t *pct, uint8_t n);

/* MQ-2 gas: 4-byte value (see above), notified to subscribers. */
void lr_svc_gas_update(const uint8_t val[4]);

/* Implemented by the application: a central enabled moisture notifications
 * (called from the BT stack: only wake a thread). */
void lr_svc_subscribed(void);

#endif
