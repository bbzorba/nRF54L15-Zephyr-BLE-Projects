/*
 * nRF54L15 DK - "living-room-node" BLE peripheral.
 *
 * Central: ESP32-C6 home hub (ESP32 repo, applications/ble_central).
 * GATT: see living_room_svc.h. Every CONFIG_APP_SAMPLE_INTERVAL_S (60 s) the
 * TSL2591 (light.c, I2C22, powered down in between) and the soil-moisture
 * sensor are read and light_lux (milli-lux, 0xFFFFFFFF if no sensor) + moisture are
 * notified; the heartbeat counter every CONFIG_APP_HEARTBEAT_INTERVAL_S.
 *
 * Low power: between samples the main thread sleeps and Zephyr idles the CPU
 * (System ON, WFI; System OFF is not used, it would drop the BLE link). The
 * hub's link gets low-power connection parameters (HUB_CONN_PARAM below), and
 * while the hub is connected the node advertises only once per second (the
 * advertising is then only needed by a PC/phone for an update). The I2C
 * peripheral is off between transfers, the DK's flash chip in deep power-down.
 * No LEDs are driven (TODO: dry-plant LED alert, see main()).
 *
 * Console: in normal operation the app writes to the console (UART20 ->
 * debugger VCOM) only once per sample, when the readings are notified to the
 * hub; connection/advertising/pairing events are LOG_DBG, warnings and errors
 * are still logged. Deployed builds have no console at all (prj.conf); debug.conf
 * turns it on. Each console write flashes the debugger LED (LD1), so a sample is
 * logged as one line.
 *
 * Firmware updates: mcumgr SMP over BLE (ota.c, prj.conf). Up to two
 * connections (hub + PC/phone). The SMP characteristic needs an authenticated
 * link: passkey pairing with CONFIG_APP_BLE_PASSKEY (passkey.conf).
 */

#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/settings/settings.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>
#include <hal/nrf_gpio.h>

#include "living_room_svc.h"
#include "light.h"
#include "moisture.h"
#include "gas.h"
#include "ota.h"

BUILD_ASSERT(CONFIG_APP_BLE_PASSKEY >= 100000,
	     "Set a 6-digit CONFIG_APP_BLE_PASSKEY in passkey.conf (see passkey.conf.example)");


LOG_MODULE_REGISTER(basak_plant_world, LOG_LEVEL_INF);

#define DEVICE_NAME     CONFIG_BT_DEVICE_NAME
#define DEVICE_NAME_LEN (sizeof(DEVICE_NAME) - 1)
#define SAMPLE_MS    (CONFIG_APP_SAMPLE_INTERVAL_S * 1000LL)
#define GAS_MS       (CONFIG_APP_GAS_CHECK_INTERVAL_S * 1000LL)
#define HEARTBEAT_MS (CONFIG_APP_HEARTBEAT_INTERVAL_S * 1000LL)
/* Wake at least this often to feed the 30 s hardware watchdog (ota.c). */
#define WDT_FEED_MS  20000LL

/*
 * Connection parameters requested for the hub's link (the one that is only
 * encrypted, Just Works = security level 2; a PC/phone doing an update is
 * passkey-authenticated and keeps its fast parameters).
 * Interval 400-500 ms, no peripheral latency, 20 s supervision timeout: 40
 * chances to keep a weak link. Up to 1.4.x it was latency 3 / 8 s (the node
 * listened every 1.6-2 s, 4 chances): on 2026-12-24 a link at about -85 to
 * -95 dBm dropped every one to two minutes with it.
 * Sent 10 s after encryption so the hub's GATT discovery runs fast first.
 */
#define HUB_CONN_PARAM BT_LE_CONN_PARAM(320, 400, 0, 2000)
#define HUB_PARAM_DELAY K_SECONDS(10)

/* Service UUID in the advertisement, name in the scan response. */
static const struct bt_data ad[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
	BT_DATA_BYTES(BT_DATA_UUID128_ALL, LR_UUID_SVC_VAL),
};
static const struct bt_data sd[] = {
	BT_DATA(BT_DATA_NAME_COMPLETE, DEVICE_NAME, DEVICE_NAME_LEN),
};

/* Hub not connected: 100-150 ms, so it finds the node quickly. Hub connected:
 * 1-1.2 s, only a PC/phone still needs to find the node.
 */
#define ADV_FAST BT_LE_ADV_CONN_FAST_2
#define ADV_SLOW BT_LE_ADV_PARAM(BT_LE_ADV_OPT_CONN, BT_GAP_ADV_SLOW_INT_MIN, \
				 BT_GAP_ADV_SLOW_INT_MAX, NULL)

static struct k_work adv_work;
static uint32_t heartbeat;
static K_SEM_DEFINE(wake_sem, 0, 1);
static atomic_t sample_now;

static struct k_work_delayable param_work;
static struct bt_conn *param_conn; /* ref held while an update is pending */

void lr_svc_subscribed(void)
{
	/* Called from the BT stack: let the main thread sample and notify now */
	atomic_set(&sample_now, 1);
	k_sem_give(&wake_sem);
	k_work_submit(&adv_work); /* the hub is connected: advertise slowly */
}

static void conn_is_hub(struct bt_conn *conn, void *user)
{
	if (lr_svc_is_subscribed(conn)) {
		*(bool *)user = true;
	}
}

static void param_work_handler(struct k_work *work)
{
	struct bt_conn *c = param_conn;
	int err;

	param_conn = NULL;
	if (!c) {
		return;
	}
	err = bt_conn_le_param_update(c, HUB_CONN_PARAM);
	if (err && err != -EALREADY) {
		LOG_WRN("conn param update request failed (%d)", err);
	}
	bt_conn_unref(c);
}

static void adv_work_handler(struct k_work *work)
{
	static bool slow_now;
	bool slow = false;
	int err;

	bt_conn_foreach(BT_CONN_TYPE_LE, conn_is_hub, &slow);
	if (slow != slow_now) {
		(void)bt_le_adv_stop();
		slow_now = slow;
	}
	err = bt_le_adv_start(slow ? ADV_SLOW : ADV_FAST, ad, ARRAY_SIZE(ad), sd, ARRAY_SIZE(sd));
	if (err == -ENOMEM) {
		/* All CONFIG_BT_MAX_CONN links in use; restarted on disconnect */
		LOG_DBG("Connection slots full, advertising paused");
		return;
	}
	if (err && err != -EALREADY) {
		LOG_ERR("adv start failed (%d)", err);
		return;
	}
	LOG_DBG("Advertising as \"%s\"", DEVICE_NAME);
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
	LOG_DBG("Connected %s", addr);
	/* Keep advertising so a second central (PC/phone) can connect */
	k_work_submit(&adv_work);
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	LOG_DBG("Disconnected (reason 0x%02x)", reason);
	if (param_conn == conn && k_work_cancel_delayable(&param_work) == 0) {
		param_conn = NULL;
		bt_conn_unref(conn);
	}
	k_work_submit(&adv_work); /* the hub is gone: back to fast advertising at once */
}

static void le_param_updated(struct bt_conn *conn, uint16_t interval, uint16_t latency,
			     uint16_t timeout)
{
	LOG_DBG("Conn params: interval %u.%02u ms, latency %u, timeout %u ms",
		interval * 125 / 100, (interval * 125) % 100, latency, timeout * 10);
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
	LOG_DBG("Security level %u", level);
	/* Encrypted but not authenticated: the hub (Just Works). */
	if (level == BT_SECURITY_L2 && !param_conn) {
		param_conn = bt_conn_ref(conn);
		k_work_reschedule(&param_work, HUB_PARAM_DELAY);
	}
}

BT_CONN_CB_DEFINE(conn_callbacks) = {
	.connected = connected,
	.disconnected = disconnected,
	.recycled = recycled,
	.security_changed = security_changed,
	.le_param_updated = le_param_updated,
};

static void pairing_complete(struct bt_conn *conn, bool bonded)
{
	LOG_DBG("Pairing complete, bonded=%d", bonded);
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
	LOG_DBG("Passkey pairing requested: enter the passkey from passkey.conf");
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

/* Notify the MQ-2 value (4 bytes, see living_room_svc.h). */
static void gas_notify(const struct gas_result *g)
{
	uint8_t v[4];

	gas_encode(g, v);
	lr_svc_gas_update(v);
}

/* No MQ-2 found at the last 3 reads: look again only with the next sample. One
 * failed probe of a connected MQ-2 doesn't pause the fast alarm check.
 */
#define GAS_ABSENT_READS 3
static uint8_t gas_misses;

static void gas_count_misses(const struct gas_result *g)
{
	if (g->ao_mv != GAS_MV_NA) {
		gas_misses = 0;
	} else if (gas_misses < GAS_ABSENT_READS) {
		gas_misses++;
	}
}

/* Fast gas check: one SAADC read; notifies at once when the alarm flag changes. */
static void gas_fast_check(void)
{
	struct gas_result g;

	gas_check(&g);
	gas_count_misses(&g);
	if (g.alarm_changed) {
		gas_notify(&g);
		LOG_WRN("gas alarm %s (AO %u mV)", (g.flags & GAS_FLAG_ALARM) ? "ON" : "off", g.ao_mv);
	}
}

/* Read all sensors and notify light_lux + moisture. The console gets ONE line
 * per sample (each console write flashes the debugger LED LD1, so it flashes
 * once a minute, when the values are sent); warnings are folded into it too.
 */
static void sample_and_notify(void)
{
	uint32_t mlux = 0;
	int lerr = light_get_lux(&mlux);
	uint8_t mp[MOIST_N];
	char line[192];
	int n = IS_ENABLED(CONFIG_LOG) ? 0 : (int)sizeof(line); /* no log: build no line */

	mlux = light_report(lerr, mlux); /* no sensor / read error: 0xFFFFFFFF = N/A */
	for (int i = 0; i < MOIST_N; i++) {
		int32_t raw, mv;
		int merr = moisture_read(i, &raw, &mv, &mp[i]);

		if (merr) {
			mp[i] = MOIST_INVALID; /* -ENODEV: ADC absent, logged once by moisture.c */
			if (merr != -ENODEV && n < (int)sizeof(line)) {
				n += snprintf(line + n, sizeof(line) - n, " S%d err %d", i + 1, merr);
			}
		} else if (mp[i] != MOIST_INVALID && n < (int)sizeof(line)) {
			n += snprintf(line + n, sizeof(line) - n, " S%d %u%% %dmV", i + 1, mp[i], mv);
		}
	}
	lr_svc_moisture_update(mp, MOIST_N);
	lr_svc_lux_update(mlux);
	struct gas_result g;

	gas_check(&g);
	gas_count_misses(&g);
	gas_notify(&g);
	if (n < (int)sizeof(line)) {
		if (g.ao_mv != GAS_MV_NA) {
			n += snprintf(line + n, sizeof(line) - n, " gas %u mV%s%s", g.ao_mv,
				      (g.flags & GAS_FLAG_WARMUP) ? " warmup" : "",
				      (g.flags & GAS_FLAG_ALARM) ? " ALARM" : "");
		} else {
			n += snprintf(line + n, sizeof(line) - n, " gas N/A");
		}
	}
	if (n < (int)sizeof(line)) {
		if (mlux != LIGHT_INVALID) {
			n += snprintf(line + n, sizeof(line) - n, " light %u.%03u lx", mlux / 1000, mlux % 1000);
		} else {
			n += snprintf(line + n, sizeof(line) - n, " light N/A (%d)", lerr);
		}
	}
	if (IS_ENABLED(CONFIG_LOG)) {
		LOG_INF("sent:%s", line);
	}
	/* TODO: dry-plant alert on an LED (mp[i] below a threshold), later. */
}

/* The DK's MX25R64 flash (P2.05 CS, P2.01 SCK, P2.02 MOSI) is not used and has
 * no driver here: send it into deep power-down (command 0xB9) once by hand
 * instead of leaving it in standby. CS stays driven high, a low pulse on it
 * wakes the chip.
 */
#define FLASH_CS   NRF_GPIO_PIN_MAP(2, 5)
#define FLASH_SCK  NRF_GPIO_PIN_MAP(2, 1)
#define FLASH_MOSI NRF_GPIO_PIN_MAP(2, 2)

static void ext_flash_sleep(void)
{
	nrf_gpio_pin_set(FLASH_CS);
	nrf_gpio_pin_clear(FLASH_SCK);
	nrf_gpio_pin_clear(FLASH_MOSI);
	nrf_gpio_cfg_output(FLASH_CS);
	nrf_gpio_cfg_output(FLASH_SCK);
	nrf_gpio_cfg_output(FLASH_MOSI);
	k_busy_wait(5);
	/* After a reboot it may still be in deep power-down and would ignore the
	 * command: wake it first (CS pulse, then tRDP 35 us).
	 */
	nrf_gpio_pin_clear(FLASH_CS);
	k_busy_wait(2);
	nrf_gpio_pin_set(FLASH_CS);
	k_busy_wait(100);
	nrf_gpio_pin_clear(FLASH_CS);
	k_busy_wait(1);
	for (int i = 7; i >= 0; i--) {
		nrf_gpio_pin_write(FLASH_MOSI, (0xB9 >> i) & 1);
		k_busy_wait(1);
		nrf_gpio_pin_set(FLASH_SCK);
		k_busy_wait(1);
		nrf_gpio_pin_clear(FLASH_SCK);
	}
	k_busy_wait(1);
	nrf_gpio_pin_set(FLASH_CS);
	nrf_gpio_pin_clear(FLASH_MOSI);
}

int main(void)
{
	int err;
	int64_t now, next_hb, next_sample, next_gas, wake_at;

	/* DK LEDs: not initialised, their pins (LED3 = P1.14) stay undriven
	 * inputs and the LEDs off (active high, 1 MOhm gate pull-down), to save
	 * power. TODO: LED logic for dry plants (see sample_and_notify()).
	 */
	ota_init();
	ext_flash_sleep();
	(void)light_probe();
	(void)moisture_init();
	(void)gas_init();

	bt_conn_auth_cb_register(&auth_cb);
	bt_conn_auth_info_cb_register(&auth_info_cb);

	err = bt_enable(NULL);
	if (err) {
		LOG_ERR("bt_enable failed (%d)", err);
		return 0;
	}
	settings_load(); /* restore bonds */

	k_work_init(&adv_work, adv_work_handler);
	k_work_init_delayable(&param_work, param_work_handler);
	k_work_submit(&adv_work);

	LOG_INF("Sampling every %d s, heartbeat every %d s", CONFIG_APP_SAMPLE_INTERVAL_S,
		CONFIG_APP_HEARTBEAT_INTERVAL_S);
	next_hb = next_sample = next_gas = k_uptime_get();
	for (;;) {
		now = k_uptime_get();
		if (atomic_clear(&sample_now)) {
			/* New subscriber (e.g. the hub after a reboot): the hub shows
			 * the node online only after a heartbeat, so send it too.
			 */
			next_hb = now;
			next_sample = now;
		}
		if (now >= next_sample) {
			sample_and_notify();
			next_sample = now + SAMPLE_MS;
			next_gas = gas_misses >= GAS_ABSENT_READS ? next_sample : now + GAS_MS;
		} else if (now >= next_gas) {
			gas_fast_check();
			next_gas = gas_misses >= GAS_ABSENT_READS ? next_sample : now + GAS_MS;
		}
		if (now >= next_hb) {
			lr_svc_heartbeat_update(++heartbeat);
			LOG_DBG("heartbeat %u", heartbeat);
			next_hb = now + HEARTBEAT_MS;
		}
		ota_feed();

		/* Sleep (CPU idle) until the next deadline, a watchdog feed, or a
		 * new subscriber (lr_svc_subscribed).
		 */
		wake_at = MIN(MIN(MIN(next_sample, next_hb), next_gas), k_uptime_get() + WDT_FEED_MS);
		(void)k_sem_take(&wake_sem, K_TIMEOUT_ABS_MS(wake_at));
	}
}
