#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/bluetooth/gatt.h>

#include "living_room_svc.h"

static struct bt_uuid_128 svc_uuid = BT_UUID_INIT_128(LR_UUID_SVC_VAL);
static struct bt_uuid_128 hb_uuid = BT_UUID_INIT_128(LR_UUID_HEARTBEAT_VAL);
static struct bt_uuid_128 lux_uuid = BT_UUID_INIT_128(LR_UUID_LUX_VAL);

static struct bt_uuid_128 moist_uuid = BT_UUID_INIT_128(LR_UUID_MOIST_VAL);

static struct bt_uuid_128 gas_uuid = BT_UUID_INIT_128(LR_UUID_GAS_VAL);

static uint8_t gas_value[4] = {0xFF, 0xFF, 0x02, 0}; /* N/A, warm-up */
static uint8_t moist_value[8];
static uint8_t moist_len;
static uint32_t hb_value;
static uint32_t lux_value;

static ssize_t read_u32(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf,
			uint16_t len, uint16_t offset)
{
	uint8_t le[4];

	sys_put_le32(*(const uint32_t *)attr->user_data, le);
	return bt_gatt_attr_read(conn, attr, buf, len, offset, le, sizeof(le));
}

static ssize_t read_moist(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf,
			  uint16_t len, uint16_t offset)
{
	return bt_gatt_attr_read(conn, attr, buf, len, offset, moist_value, moist_len);
}

static ssize_t read_gas(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf,
			uint16_t len, uint16_t offset)
{
	return bt_gatt_attr_read(conn, attr, buf, len, offset, gas_value, sizeof(gas_value));
}

/* CCC write needs encryption, so subscribing triggers pairing on the central. */
#define LR_CCC BT_GATT_CCC(NULL, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE_ENCRYPT)

/* A central wrote the moisture CCC (the hub subscribes heartbeat, lux, then
 * moisture on every connection): send fresh values now instead of after up
 * to CONFIG_APP_SAMPLE_INTERVAL_S. cfg_write runs on every CCC write; the
 * cfg_changed callback would not do, a bonded peer's CCC is already restored
 * at encryption, before the hub has subscribed.
 */
static ssize_t moist_ccc_write(struct bt_conn *conn, const struct bt_gatt_attr *attr,
			       uint16_t value)
{
	if (value & BT_GATT_CCC_NOTIFY) {
		lr_svc_subscribed();
	}
	return sizeof(value);
}

static struct bt_gatt_ccc_managed_user_data moist_ccc =
	BT_GATT_CCC_MANAGED_USER_DATA_INIT(NULL, moist_ccc_write, NULL);

static struct bt_gatt_ccc_managed_user_data gas_ccc =
	BT_GATT_CCC_MANAGED_USER_DATA_INIT(NULL, moist_ccc_write, NULL);

/* Attribute indices (notify uses them): 0 service, 1/2/3 heartbeat decl/value/CCC,
 * 4/5/6 lux, 7/8/9 moisture, 10/11/12 gas. Append new characteristics at the end.
 */
BT_GATT_SERVICE_DEFINE(lr_svc,
	BT_GATT_PRIMARY_SERVICE(&svc_uuid),
	BT_GATT_CHARACTERISTIC(&hb_uuid.uuid, BT_GATT_CHRC_READ | BT_GATT_CHRC_NOTIFY,
			       BT_GATT_PERM_READ_ENCRYPT, read_u32, NULL, &hb_value),
	LR_CCC,
	BT_GATT_CHARACTERISTIC(&lux_uuid.uuid, BT_GATT_CHRC_READ | BT_GATT_CHRC_NOTIFY,
			       BT_GATT_PERM_READ_ENCRYPT, read_u32, NULL, &lux_value),
	LR_CCC,
	BT_GATT_CHARACTERISTIC(&moist_uuid.uuid, BT_GATT_CHRC_READ | BT_GATT_CHRC_NOTIFY,
			       BT_GATT_PERM_READ_ENCRYPT, read_moist, NULL, NULL),
	BT_GATT_CCC_MANAGED(&moist_ccc, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE_ENCRYPT),
	BT_GATT_CHARACTERISTIC(&gas_uuid.uuid, BT_GATT_CHRC_READ | BT_GATT_CHRC_NOTIFY,
			       BT_GATT_PERM_READ_ENCRYPT, read_gas, NULL, NULL),
	BT_GATT_CCC_MANAGED(&gas_ccc, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE_ENCRYPT),
);

static void notify_u32(const struct bt_gatt_attr *attr, uint32_t v)
{
	uint8_t le[4];

	sys_put_le32(v, le);
	/* NULL conn: notifies every connection that enabled the CCC. */
	(void)bt_gatt_notify(NULL, attr, le, sizeof(le));
}

bool lr_svc_is_subscribed(struct bt_conn *conn)
{
	return bt_gatt_is_subscribed(conn, &lr_svc.attrs[2], BT_GATT_CCC_NOTIFY);
}

void lr_svc_heartbeat_update(uint32_t counter)
{
	hb_value = counter;
	notify_u32(&lr_svc.attrs[2], counter);
}

void lr_svc_lux_update(uint32_t milli_lux)
{
	lux_value = milli_lux;
	notify_u32(&lr_svc.attrs[5], milli_lux);
}

void lr_svc_moisture_update(const uint8_t *pct, uint8_t n)
{
	if (n > sizeof(moist_value)) {
		n = sizeof(moist_value);
	}
	memcpy(moist_value, pct, n);
	moist_len = n;
	(void)bt_gatt_notify(NULL, &lr_svc.attrs[8], moist_value, moist_len);
}

void lr_svc_gas_update(const uint8_t val[4])
{
	memcpy(gas_value, val, sizeof(gas_value));
	(void)bt_gatt_notify(NULL, &lr_svc.attrs[11], gas_value, sizeof(gas_value));
}
