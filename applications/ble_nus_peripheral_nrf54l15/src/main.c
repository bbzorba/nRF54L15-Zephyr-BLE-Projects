/*
 * nRF54L15 DK - BLE peripheral using the Nordic UART Service (NUS).
 *
 * Peer: a BLE central such as an ESP32-C6-DevKitC (firmware not in this repo).
 * The central should scan for the NUS service UUID, connect, enable
 * notifications on NUS TX and write to NUS RX.
 *
 * Protocol (plain ASCII over NUS):
 *   central  -> nRF54L15  (write to NUS RX)     "ping <n>"   (anything else is echoed)
 *   nRF54L15 -> central   (notify on NUS TX)    "pong <n>"   / "echo <text>"
 *   nRF54L15 -> central   (notify on NUS TX)    "button <id> <pressed|released>"
 *
 * DK LEDs (silkscreen names):
 *   LED0  blinks while the app is running
 *   LED1  on while a central is connected
 *   LED2  toggles on every message received from the central
 *
 * DK buttons: BUTTON0..BUTTON3 events are sent to the central.
 *
 * Any BLE "UART" app (for example nRF Connect for Mobile) can also connect
 * and send text, which makes it easy to test without the ESP32-C6.
 */

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/bluetooth/hci.h>

#include <bluetooth/services/nus.h>
#include <dk_buttons_and_leds.h>

LOG_MODULE_REGISTER(nus_peripheral, LOG_LEVEL_INF);

#define DEVICE_NAME     CONFIG_BT_DEVICE_NAME
#define DEVICE_NAME_LEN (sizeof(DEVICE_NAME) - 1)

#define RUN_LED       DK_LED1 /* silkscreen LED0 */
#define CONN_LED      DK_LED2 /* silkscreen LED1 */
#define RX_LED        DK_LED3 /* silkscreen LED2 */
#define RUN_LED_BLINK K_MSEC(1000)

#define MSG_MAX_LEN 64

static struct bt_conn *current_conn;
static bool rx_led_state;

/* Messages are queued from callbacks and sent from the main thread. */
struct tx_msg {
	char data[MSG_MAX_LEN];
	uint16_t len;
};
K_MSGQ_DEFINE(tx_queue, sizeof(struct tx_msg), 8, 4);

/* Advertise the NUS UUID so the ESP32-C6 can filter on it; name in scan response. */
static const struct bt_data ad[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
	BT_DATA_BYTES(BT_DATA_UUID128_ALL, BT_UUID_NUS_VAL),
};

static const struct bt_data sd[] = {
	BT_DATA(BT_DATA_NAME_COMPLETE, DEVICE_NAME, DEVICE_NAME_LEN),
};

static struct k_work adv_work;

static void adv_work_handler(struct k_work *work)
{
	int err = bt_le_adv_start(BT_LE_ADV_CONN_FAST_2, ad, ARRAY_SIZE(ad), sd, ARRAY_SIZE(sd));

	if (err) {
		LOG_ERR("Advertising failed to start (err %d)", err);
		return;
	}
	LOG_INF("Advertising as \"%s\"", DEVICE_NAME);
}

static void advertising_start(void)
{
	k_work_submit(&adv_work);
}

static void queue_msg(const char *fmt, ...)
{
	struct tx_msg msg;
	va_list args;
	int len;

	va_start(args, fmt);
	len = vsnprintf(msg.data, sizeof(msg.data), fmt, args);
	va_end(args);

	if (len < 0) {
		return;
	}
	msg.len = MIN(len, sizeof(msg.data) - 1);

	if (k_msgq_put(&tx_queue, &msg, K_NO_WAIT)) {
		LOG_WRN("TX queue full, dropping \"%s\"", msg.data);
	}
}

/* ---------------------------------------------------------------- connection */

static void connected(struct bt_conn *conn, uint8_t err)
{
	char addr[BT_ADDR_LE_STR_LEN];

	if (err) {
		LOG_ERR("Connection failed, err 0x%02x %s", err, bt_hci_err_to_str(err));
		return;
	}

	bt_addr_le_to_str(bt_conn_get_dst(conn), addr, sizeof(addr));
	LOG_INF("Connected: %s", addr);

	current_conn = bt_conn_ref(conn);
	dk_set_led_on(CONN_LED);
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	char addr[BT_ADDR_LE_STR_LEN];

	bt_addr_le_to_str(bt_conn_get_dst(conn), addr, sizeof(addr));
	LOG_INF("Disconnected: %s, reason 0x%02x %s", addr, reason, bt_hci_err_to_str(reason));

	if (current_conn) {
		bt_conn_unref(current_conn);
		current_conn = NULL;
	}
	dk_set_led_off(CONN_LED);
	k_msgq_purge(&tx_queue);
}

static void recycled(void)
{
	/* Connection object is free again: resume advertising. */
	advertising_start();
}

BT_CONN_CB_DEFINE(conn_callbacks) = {
	.connected = connected,
	.disconnected = disconnected,
	.recycled = recycled,
};

/* ---------------------------------------------------------------------- NUS */

static void nus_received(struct bt_conn *conn, const uint8_t *const data, uint16_t len)
{
	char text[MSG_MAX_LEN];
	unsigned int seq;
	size_t n = MIN(len, sizeof(text) - 1);

	memcpy(text, data, n);
	text[n] = '\0';
	LOG_INF("RX from central: \"%s\"", text);

	rx_led_state = !rx_led_state;
	dk_set_led(RX_LED, rx_led_state);

	if (sscanf(text, "ping %u", &seq) == 1) {
		queue_msg("pong %u", seq);
	} else {
		queue_msg("echo %s", text);
	}
}

static void nus_send_enabled(enum bt_nus_send_status status)
{
	LOG_INF("Notifications %s by central",
		status == BT_NUS_SEND_STATUS_ENABLED ? "enabled" : "disabled");
}

static struct bt_nus_cb nus_cb = {
	.received = nus_received,
	.send_enabled = nus_send_enabled,
};

/* ------------------------------------------------------------------ buttons */

static void button_changed(uint32_t button_state, uint32_t has_changed)
{
	for (int i = 0; i < 4; i++) {
		uint32_t mask = BIT(i);

		if (has_changed & mask) {
			bool pressed = button_state & mask;

			LOG_INF("BUTTON%d %s", i, pressed ? "pressed" : "released");
			queue_msg("button %d %s", i, pressed ? "pressed" : "released");
		}
	}
}

/* ------------------------------------------------------------------ sending */

/*
 * One notification carries at most ATT_MTU - 3 bytes (20 with the default
 * MTU of 23, up to 244 if the central negotiates a larger MTU), so longer
 * messages are split into several notifications.
 */
static void send_msg(struct bt_conn *conn, const struct tx_msg *msg)
{
	uint32_t max_chunk = bt_nus_get_mtu(conn);

	for (uint16_t off = 0; off < msg->len;) {
		uint16_t n = MIN(msg->len - off, max_chunk);
		int err = bt_nus_send(conn, (const uint8_t *)&msg->data[off], n);

		if (err) {
			LOG_WRN("NUS send failed (err %d) - notifications enabled?", err);
			return;
		}
		off += n;
	}
	LOG_INF("TX to central: \"%.*s\"", msg->len, msg->data);
}

/* --------------------------------------------------------------------- main */

int main(void)
{
	int err;
	bool run_led = false;

	LOG_INF("nRF54L15 DK BLE NUS peripheral starting");

	err = dk_leds_init();
	if (err) {
		LOG_ERR("LEDs init failed (err %d)", err);
		return 0;
	}

	err = dk_buttons_init(button_changed);
	if (err) {
		LOG_ERR("Buttons init failed (err %d)", err);
		return 0;
	}

	err = bt_enable(NULL);
	if (err) {
		LOG_ERR("Bluetooth init failed (err %d)", err);
		return 0;
	}
	LOG_INF("Bluetooth initialized");

	err = bt_nus_init(&nus_cb);
	if (err) {
		LOG_ERR("NUS init failed (err %d)", err);
		return 0;
	}

	k_work_init(&adv_work, adv_work_handler);
	advertising_start();

	for (;;) {
		struct tx_msg msg;

		/* Wait for something to send, but wake up regularly to blink LED0. */
		if (k_msgq_get(&tx_queue, &msg, RUN_LED_BLINK) == 0) {
			if (current_conn) {
				send_msg(current_conn, &msg);
			}
			continue;
		}

		run_led = !run_led;
		dk_set_led(RUN_LED, run_led);
	}

	return 0;
}
