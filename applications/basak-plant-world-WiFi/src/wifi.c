/*
 * Wi-Fi station (nRF7002 EB II, nRF70 driver + wpa_supplicant).
 *
 * SSID/PSK come from CONFIG_APP_WIFI_SSID / _PSK (wifi.conf, git-ignored).
 * Association is requested from a delayable work item: while not online it
 * re-requests with an exponential backoff (5 s .. 5 min). DHCPv4 is started
 * by the network stack; the node counts as online once it holds an IPv4
 * address. A connect attempt that neither succeeds nor fails within
 * ATTEMPT_TIMEOUT_S is cancelled with a disconnect request.
 */

#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/net/net_if.h>
#include <zephyr/net/net_mgmt.h>
#include <zephyr/net/wifi_mgmt.h>

#include "app.h"

LOG_MODULE_REGISTER(wifi, LOG_LEVEL_INF);

#define BACKOFF_MIN_S     5
#define BACKOFF_MAX_S     300
#define ATTEMPT_TIMEOUT_S 60
#define EMPTY_CFG_RETRY_S 60

BUILD_ASSERT(sizeof(CONFIG_APP_WIFI_SSID) - 1 <= WIFI_SSID_MAX_LEN, "Wi-Fi SSID too long");
BUILD_ASSERT(sizeof(CONFIG_APP_WIFI_PSK) - 1 <= WIFI_PSK_MAX_LEN, "Wi-Fi password too long");

static struct net_if *sta_iface;
static struct net_mgmt_event_callback wifi_cb;
static struct net_mgmt_event_callback ip_cb;
static struct k_work_delayable connect_work;
static atomic_t online;
static atomic_t attempting;
static int64_t attempt_start_ms;
static uint32_t backoff_s = BACKOFF_MIN_S;

static void schedule_retry(void)
{
	k_work_reschedule(&connect_work, K_SECONDS(backoff_s));
	backoff_s = MIN(backoff_s * 2, BACKOFF_MAX_S);
}

static void connect_work_handler(struct k_work *work)
{
	struct wifi_connect_req_params p = { 0 };
	int ret;

	ARG_UNUSED(work);

	if (atomic_get(&online)) {
		return;
	}
	if (sizeof(CONFIG_APP_WIFI_SSID) <= 1) {
		LOG_ERR("No Wi-Fi SSID configured: copy wifi.conf.example to wifi.conf and rebuild");
		k_work_reschedule(&connect_work, K_SECONDS(EMPTY_CFG_RETRY_S));
		return;
	}
	if (atomic_get(&attempting) &&
	    k_uptime_get() - attempt_start_ms >= ATTEMPT_TIMEOUT_S * 1000LL) {
		LOG_WRN("Connect attempt timed out, cancelling");
		(void)net_mgmt(NET_REQUEST_WIFI_DISCONNECT, sta_iface, NULL, 0);
		atomic_set(&attempting, 0);
	}

	p.ssid = (const uint8_t *)CONFIG_APP_WIFI_SSID;
	p.ssid_length = sizeof(CONFIG_APP_WIFI_SSID) - 1;
	p.band = WIFI_FREQ_BAND_UNKNOWN;
	p.channel = WIFI_CHANNEL_ANY;
	p.mfp = WIFI_MFP_OPTIONAL;
	if (sizeof(CONFIG_APP_WIFI_PSK) > 1) {
		p.psk = (const uint8_t *)CONFIG_APP_WIFI_PSK;
		p.psk_length = sizeof(CONFIG_APP_WIFI_PSK) - 1;
		p.security = IS_ENABLED(CONFIG_APP_WIFI_SECURITY_SAE) ? WIFI_SECURITY_TYPE_SAE
								      : WIFI_SECURITY_TYPE_PSK;
		p.sae_password = p.psk;
		p.sae_password_length = p.psk_length;
	} else {
		p.security = WIFI_SECURITY_TYPE_NONE;
	}

	LOG_INF("Connecting to \"%s\"", CONFIG_APP_WIFI_SSID);
	attempt_start_ms = k_uptime_get();
	ret = net_mgmt(NET_REQUEST_WIFI_CONNECT, sta_iface, &p, sizeof(p));
	if (ret == 0 || ret == -EALREADY) {
		atomic_set(&attempting, 1);
	} else {
		LOG_WRN("Connect request failed (%d)", ret);
	}
	/* A result event cancels/replaces this; otherwise it is the next try */
	schedule_retry();
}

static void wifi_event_handler(struct net_mgmt_event_callback *cb, uint64_t event,
			       struct net_if *iface)
{
	ARG_UNUSED(cb);
	ARG_UNUSED(iface);

	if (event == NET_EVENT_WIFI_CONNECT_RESULT) {
		const struct wifi_status *st = cb->info;

		atomic_set(&attempting, 0);
		if (st != NULL && st->status != 0) {
			LOG_WRN("Wi-Fi connect failed (status %d)", st->status);
		} else {
			LOG_INF("Wi-Fi associated, waiting for DHCP");
		}
	} else if (event == NET_EVENT_WIFI_DISCONNECT_RESULT) {
		atomic_set(&attempting, 0);
		atomic_set(&online, 0);
		LOG_WRN("Wi-Fi disconnected");
		/* Quick first retry, then the backoff grows with failures */
		k_work_reschedule(&connect_work, K_SECONDS(backoff_s));
		backoff_s = MIN(backoff_s * 2, BACKOFF_MAX_S);
	}
}

static void ip_event_handler(struct net_mgmt_event_callback *cb, uint64_t event,
			     struct net_if *iface)
{
	ARG_UNUSED(cb);
	ARG_UNUSED(iface);

	if (event == NET_EVENT_IPV4_ADDR_ADD) {
		atomic_set(&online, 1);
		backoff_s = BACKOFF_MIN_S;
		k_work_cancel_delayable(&connect_work);
		LOG_INF("Online (IPv4 address acquired)");
	} else if (event == NET_EVENT_IPV4_ADDR_DEL) {
		atomic_set(&online, 0);
		LOG_WRN("IPv4 address lost");
		k_work_reschedule(&connect_work, K_SECONDS(BACKOFF_MIN_S));
	}
}

int wifi_start(void)
{
	sta_iface = net_if_get_first_wifi();
	if (sta_iface == NULL) {
		LOG_ERR("No Wi-Fi interface");
		return -ENODEV;
	}

	net_mgmt_init_event_callback(&wifi_cb, wifi_event_handler,
				     NET_EVENT_WIFI_CONNECT_RESULT |
				     NET_EVENT_WIFI_DISCONNECT_RESULT);
	net_mgmt_add_event_callback(&wifi_cb);
	net_mgmt_init_event_callback(&ip_cb, ip_event_handler,
				     NET_EVENT_IPV4_ADDR_ADD | NET_EVENT_IPV4_ADDR_DEL);
	net_mgmt_add_event_callback(&ip_cb);

	k_work_init_delayable(&connect_work, connect_work_handler);
	k_work_schedule(&connect_work, K_SECONDS(2)); /* let the nRF70 firmware load */
	return 0;
}

bool wifi_is_online(void)
{
	return atomic_get(&online) != 0;
}

int wifi_rssi(void)
{
	struct wifi_iface_status st = { 0 };

	if (sta_iface == NULL || !atomic_get(&online) ||
	    net_mgmt(NET_REQUEST_WIFI_IFACE_STATUS, sta_iface, &st, sizeof(st)) != 0) {
		return 0;
	}
	return st.rssi;
}
