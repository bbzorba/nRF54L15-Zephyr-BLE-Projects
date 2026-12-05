/*
 * nRF54L15 DK - "living-room-node" BLE peripheral.
 *
 * Central: ESP32-C6 home hub (ESP32 repo, applications/ble_central).
 * GATT: see living_room_svc.h. Every 5 s the TSL2591 (light.c, I2C22) is
 * read and heartbeat + light_lux (milli-lux, 0 if no sensor) are notified.
 *
 * Firmware updates: mcumgr SMP over BLE (ota.c, prj.conf). Up to two
 * connections (hub + PC/phone). The SMP characteristic needs an authenticated
 * link: passkey pairing with CONFIG_APP_BLE_PASSKEY (passkey.conf).
 *
 * LEDs: LED0 blinks (running), LED1 on while connected, LED2 on while encrypted.
 */

#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/settings/settings.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>

#include <dk_buttons_and_leds.h>

#include "living_room_svc.h"
#include "light.h"
#include "moisture.h"
#include "ota.h"

BUILD_ASSERT(CONFIG_APP_BLE_PASSKEY >= 100000,
	     "Set a 6-digit CONFIG_APP_BLE_PASSKEY in passkey.conf (see passkey.conf.example)");

static bool light_err_logged;

LOG_MODULE_REGISTER(ble_heartbeat, LOG_LEVEL_INF);

#define DEVICE_NAME     CONFIG_BT_DEVICE_NAME
#define DEVICE_NAME_LEN (sizeof(DEVICE_NAME) - 1)
#define HEARTBEAT_EVERY K_SECONDS(5)

#define RUN_LED  DK_LED1
#define CONN_LED DK_LED2
#define SEC_LED  DK_LED3

/* Service UUID in the advertisement, name in the scan response. */
static const struct bt_data ad[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
	BT_DATA_BYTES(BT_DATA_UUID128_ALL, LR_UUID_SVC_VAL),
};
static const struct bt_data sd[] = {
	BT_DATA(BT_DATA_NAME_COMPLETE, DEVICE_NAME, DEVICE_NAME_LEN),
};

static struct k_work adv_work;
static uint32_t heartbeat;

static void adv_work_handler(struct k_work *work)
{
	int err = bt_le_adv_start(BT_LE_ADV_CONN_FAST_2, ad, ARRAY_SIZE(ad), sd, ARRAY_SIZE(sd));

	if (err == -ENOMEM) {
		/* All CONFIG_BT_MAX_CONN links in use; restarted on disconnect */
		LOG_INF("Connection slots full, advertising paused");
		return;
	}
	if (err && err != -EALREADY) {
		LOG_ERR("adv start failed (%d)", err);
		return;
	}
	LOG_INF("Advertising as \"%s\"", DEVICE_NAME);
	ota_ble_up(); /* BLE works: keep this firmware */
}

static void connected(struct bt_conn *conn, uint8_t err)
{
	char addr[BT_ADDR_LE_STR_LEN];

	bt_addr_le_to_str(bt_conn_get_dst(conn), addr, sizeof(addr));
	if (err) {
		LOG_WRN("Connect to %s failed (0x%02x)", addr, err);
		return;
	}
	LOG_INF("Connected %s", addr);
	dk_set_led_on(CONN_LED);
	/* Keep advertising so a second central (PC/phone) can connect */
	k_work_submit(&adv_work);
}

static void count_conn(struct bt_conn *conn, void *data)
{
	(*(int *)data)++;
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	int n = 0;

	LOG_INF("Disconnected (reason 0x%02x)", reason);
	bt_conn_foreach(BT_CONN_TYPE_LE, count_conn, &n);
	if (n <= 1) { /* the one going away is still counted */
		dk_set_led_off(CONN_LED);
		dk_set_led_off(SEC_LED);
	}
}

static void recycled(void)
{
	k_work_submit(&adv_work);
}

static void security_changed(struct bt_conn *conn, bt_security_t level, enum bt_security_err err)
{
	if (err) {
		LOG_WRN("Security failed: level %u err %d", level, err);
		return;
	}
	LOG_INF("Security level %u", level);
	if (level >= BT_SECURITY_L2) {
		dk_set_led_on(SEC_LED);
	}
}

BT_CONN_CB_DEFINE(conn_callbacks) = {
	.connected = connected,
	.disconnected = disconnected,
	.recycled = recycled,
	.security_changed = security_changed,
};

static void pairing_complete(struct bt_conn *conn, bool bonded)
{
	LOG_INF("Pairing complete, bonded=%d", bonded);
}

static void pairing_failed(struct bt_conn *conn, enum bt_security_err reason)
{
	LOG_WRN("Pairing failed (%d)", reason);
}

/*
 * IO capability DisplayOnly with a fixed passkey: a PC/phone (keyboard) pairs
 * with passkey entry -> authenticated (level 4 with LE Secure Connections).
 * The hub has no IO -> Just Works -> encrypted only (level 2): it can read the
 * sensors but not use the SMP (firmware update) characteristic.
 * The passkey is never logged.
 */
static uint32_t app_passkey(struct bt_conn *conn)
{
	return CONFIG_APP_BLE_PASSKEY;
}

static void passkey_display(struct bt_conn *conn, unsigned int passkey)
{
	LOG_INF("Passkey pairing requested: enter the passkey from passkey.conf");
}

static void auth_cancel(struct bt_conn *conn)
{
	LOG_WRN("Pairing cancelled");
}

static struct bt_conn_auth_cb auth_cb = {
	.app_passkey = app_passkey,
	.passkey_display = passkey_display,
	.cancel = auth_cancel,
};

static struct bt_conn_auth_info_cb auth_info_cb = {
	.pairing_complete = pairing_complete,
	.pairing_failed = pairing_failed,
};

int main(void)
{
	int err;
	bool led = false;
	int64_t next_hb;

	if (dk_leds_init()) {
		LOG_ERR("LED init failed");
	}

	ota_init();
	(void)light_probe();
	(void)moisture_init();

	bt_conn_auth_cb_register(&auth_cb);
	bt_conn_auth_info_cb_register(&auth_info_cb);

	err = bt_enable(NULL);
	if (err) {
		LOG_ERR("bt_enable failed (%d)", err);
		return 0;
	}
	settings_load(); /* restore bonds */

	k_work_init(&adv_work, adv_work_handler);
	k_work_submit(&adv_work);

	next_hb = k_uptime_get();
	for (;;) {
		if (k_uptime_get() >= next_hb) {
			next_hb += 5000;
			uint32_t mlux;
			int lerr = light_get_lux(&mlux);

			if (lerr) {
				mlux = 0; /* no sensor / read error: report 0 */
				if (!light_err_logged) {
					LOG_WRN("light sensor unavailable (%d), sending 0", lerr);
					light_err_logged = true;
				}
			}
			uint8_t mp[MOIST_N];

			for (int i = 0; i < MOIST_N; i++) {
				int32_t raw, mv;

				if (moisture_read(i, &raw, &mv, &mp[i])) {
					mp[i] = MOIST_INVALID;
					LOG_WRN("moisture %d: read failed", i);
				} else {
					LOG_INF("moisture %d: raw %d, %d mV, %u %%", i, raw, mv,
						mp[i]);
				}
			}
			lr_svc_moisture_update(mp, MOIST_N);
			lr_svc_lux_update(mlux);
			lr_svc_heartbeat_update(++heartbeat);
			LOG_INF("heartbeat %u, light %u.%03u lx", heartbeat, mlux / 1000, mlux % 1000);
		}
		ota_feed();
		dk_set_led(RUN_LED, led = !led);
		k_sleep(K_MSEC(500));
	}
}
