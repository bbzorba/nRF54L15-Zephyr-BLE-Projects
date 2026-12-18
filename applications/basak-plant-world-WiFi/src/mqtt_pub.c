/*
 * Publishes the node's readings straight to an MQTT broker (3.1.1 over TLS 1.2).
 *
 * Topics (prefix CONFIG_APP_MQTT_TOPIC_PREFIX, same as the ESP32 home hub):
 *   <prefix>/living_room/status  retained "online" after connecting (repeated with
 *                                every state); Last Will retained "offline"
 *   <prefix>/living_room/state   retained JSON, every CONFIG_APP_MQTT_STATE_INTERVAL_S:
 *     {"ts":<unix, only once SNTP is synced>,"fw":"1.5.0","lux":<float, -1 = no reading>,
 *      "moisture":[<percent for S1..S6 by position, -1 = no reading or disabled>],
 *      "rssi":<dBm>,"uptime_s":<n>}
 *
 * The server certificate is verified against the pinned CA (certs/) and the
 * host name is checked; there is no plaintext fallback. The node opens one
 * outgoing connection and listens on nothing. Reconnects (Wi-Fi or broker
 * lost) back off from 5 s to 5 min.
 */

#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/net/mqtt.h>
#include <zephyr/net/socket.h>
#include <zephyr/net/tls_credentials.h>
#include <zephyr/random/random.h>
#include <app_version.h>
#include <hw_id.h>

#include "app.h"
#include "light.h"

LOG_MODULE_REGISTER(mqtt_pub, LOG_LEVEL_INF);

#define TOPIC_STATE  CONFIG_APP_MQTT_TOPIC_PREFIX "/living_room/state"
#define TOPIC_STATUS CONFIG_APP_MQTT_TOPIC_PREFIX "/living_room/status"
#define KEEPALIVE_S  60
#define CONNACK_WAIT_MS 8000
#define BACKOFF_MIN_S 5
#define BACKOFF_MAX_S 300
#define MQTT_CA_TAG  0x4d51 /* "MQ" */

static struct mqtt_client client;
static struct sockaddr_storage broker;
static struct zsock_pollfd fds[1];
static uint8_t rx_buf[256];
static uint8_t tx_buf[512];
static char payload[256];
static char client_id[32];
static bool connected;

static struct node_sample latest;
static bool have_sample;
static K_MUTEX_DEFINE(sample_lock);
static K_SEM_DEFINE(sample_sem, 0, 1);
static atomic_t ever_ok;

static const uint8_t mqtt_ca[] = {
#include "mqtt_ca.der.inc"
};
static const sec_tag_t mqtt_sec_tags[] = { MQTT_CA_TAG };

static struct mqtt_topic will_topic = {
	.topic = { .utf8 = (uint8_t *)TOPIC_STATUS, .size = sizeof(TOPIC_STATUS) - 1 },
	.qos = MQTT_QOS_0_AT_MOST_ONCE,
};
static struct mqtt_utf8 will_message = MQTT_UTF8_LITERAL("offline");

void mqtt_pub_submit(const struct node_sample *s)
{
	k_mutex_lock(&sample_lock, K_FOREVER);
	latest = *s;
	have_sample = true;
	k_mutex_unlock(&sample_lock);
	k_sem_give(&sample_sem);
}

bool mqtt_pub_ever_ok(void)
{
	return atomic_get(&ever_ok) != 0;
}

static void evt_handler(struct mqtt_client *c, const struct mqtt_evt *evt)
{
	ARG_UNUSED(c);

	switch (evt->type) {
	case MQTT_EVT_CONNACK:
		connected = evt->result == 0;
		if (!connected) {
			LOG_ERR("Broker refused the connection (%d)", evt->result);
		}
		break;
	case MQTT_EVT_DISCONNECT:
		connected = false;
		break;
	default:
		break;
	}
}

static int publish(const char *topic, const char *data, size_t len)
{
	struct mqtt_publish_param p = {
		.message.topic.topic = { .utf8 = (const uint8_t *)topic, .size = strlen(topic) },
		.message.topic.qos = MQTT_QOS_0_AT_MOST_ONCE,
		.message.payload = { .data = (uint8_t *)data, .len = len },
		.message_id = sys_rand16_get(),
		.retain_flag = 1,
	};

	return mqtt_publish(&client, &p);
}

static int tls_setup(void)
{
	static bool done;
	int ret;

	if (done) {
		return 0;
	}
	ret = tls_credential_add(MQTT_CA_TAG, TLS_CREDENTIAL_CA_CERTIFICATE, mqtt_ca,
				 sizeof(mqtt_ca));
	if (ret && ret != -EEXIST) {
		LOG_ERR("Cannot load the MQTT CA (%d)", ret);
		return ret;
	}
	done = true;
	return 0;
}

static int resolve_broker(void)
{
	struct zsock_addrinfo hints = { .ai_family = AF_INET, .ai_socktype = SOCK_STREAM };
	struct zsock_addrinfo *res;
	char port[8];
	int ret;

	snprintf(port, sizeof(port), "%d", CONFIG_APP_MQTT_BROKER_PORT);
	ret = zsock_getaddrinfo(CONFIG_APP_MQTT_BROKER, port, &hints, &res);
	if (ret) {
		return -EHOSTUNREACH;
	}
	if (res->ai_addrlen > sizeof(broker)) {
		zsock_freeaddrinfo(res);
		return -EINVAL;
	}
	memcpy(&broker, res->ai_addr, res->ai_addrlen);
	zsock_freeaddrinfo(res);
	return 0;
}

static void make_client_id(void)
{
	char id[20] = "";

	if (hw_id_get(id, sizeof(id)) != 0 || id[0] == '\0') {
		snprintf(id, sizeof(id), "%08x", sys_rand32_get());
	}
	snprintf(client_id, sizeof(client_id), "bbz-plant-%s", id);
}

static int broker_connect(void)
{
	int ret = resolve_broker();

	if (ret) {
		LOG_WRN("Cannot resolve %s", CONFIG_APP_MQTT_BROKER);
		return ret;
	}
	ret = tls_setup();
	if (ret) {
		return ret;
	}

	mqtt_client_init(&client);
	client.broker = &broker;
	client.evt_cb = evt_handler;
	client.client_id = (struct mqtt_utf8){ .utf8 = (uint8_t *)client_id,
					       .size = strlen(client_id) };
	client.protocol_version = MQTT_VERSION_3_1_1;
	client.keepalive = KEEPALIVE_S;
	client.clean_session = 1;
	client.will_topic = &will_topic;
	client.will_message = &will_message;
	client.will_retain = 1;
	client.rx_buf = rx_buf;
	client.rx_buf_size = sizeof(rx_buf);
	client.tx_buf = tx_buf;
	client.tx_buf_size = sizeof(tx_buf);
	client.transport.type = MQTT_TRANSPORT_SECURE;
	client.transport.tls.config = (struct mqtt_sec_config){
		.peer_verify = TLS_PEER_VERIFY_REQUIRED,
		.cipher_list = NULL,
		.sec_tag_list = mqtt_sec_tags,
		.sec_tag_count = ARRAY_SIZE(mqtt_sec_tags),
		.hostname = CONFIG_APP_MQTT_BROKER,
	};

	connected = false;
	ret = mqtt_connect(&client);
	if (ret) {
		LOG_WRN("mqtt_connect failed (%d)", ret);
		return ret;
	}
	fds[0].fd = client.transport.tls.sock;
	fds[0].events = ZSOCK_POLLIN;
	if (zsock_poll(fds, 1, CONNACK_WAIT_MS) > 0) {
		(void)mqtt_input(&client);
	}
	if (!connected) {
		mqtt_abort(&client);
		return -ECONNREFUSED;
	}
	LOG_INF("Connected to %s as %s", CONFIG_APP_MQTT_BROKER, client_id);
	ret = publish(TOPIC_STATUS, "online", 6);
	if (ret) {
		mqtt_abort(&client);
		connected = false;
	}
	return ret;
}

/* Appends to payload[]; returns the new length, or -1 on overflow. */
static int put(int n, const char *fmt, ...)
{
	va_list ap;
	int r;

	if (n < 0) {
		return -1;
	}
	va_start(ap, fmt);
	r = vsnprintf(payload + n, sizeof(payload) - n, fmt, ap);
	va_end(ap);
	if (r < 0 || (size_t)r >= sizeof(payload) - n) {
		return -1;
	}
	return n + r;
}

static int publish_state(const struct node_sample *s)
{
	uint32_t ts = wallclock_unix(s->uptime_s);
	int n = 0;

	n = put(n, "{");
	if (ts != 0) {
		n = put(n, "\"ts\":%u,", (unsigned int)ts);
	}
	n = put(n, "\"fw\":\"%s\",", APP_VERSION_STRING);
	if (s->milli_lux == LIGHT_INVALID) {
		n = put(n, "\"lux\":-1,");
	} else {
		n = put(n, "\"lux\":%u.%03u,", (unsigned int)(s->milli_lux / 1000),
			(unsigned int)(s->milli_lux % 1000));
	}
	n = put(n, "\"moisture\":[");
	/* always S1..S6 by position, like the hub's living_room.moisture; disabled sensors
	 * (CONFIG_APP_MOIST_ENABLED_MASK) read MOIST_INVALID and are sent as -1
	 */
	for (int i = 0; i < MOIST_N; i++) {
		n = put(n, "%s%d", i ? "," : "", s->moist[i] <= 100 ? s->moist[i] : -1);
	}
	n = put(n, "],\"rssi\":%d,\"uptime_s\":%u}", wifi_rssi(), (unsigned int)k_uptime_seconds());
	if (n < 0) {
		LOG_ERR("State JSON does not fit");
		return -ENOMEM;
	}
	return publish(TOPIC_STATE, payload, n);
}

static void mqtt_thread(void *p1, void *p2, void *p3)
{
	uint32_t backoff = BACKOFF_MIN_S;

	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);

	make_client_id();

	while (true) {
		int ret;

		if (!connected) {
			if (!wifi_is_online()) {
				k_sleep(K_SECONDS(2));
				continue;
			}
			wallclock_tick();
			ret = broker_connect();
			if (ret) {
				LOG_WRN("Broker connect failed (%d), retry in %u s", ret, backoff);
				k_sleep(K_SECONDS(backoff));
				backoff = MIN(backoff * 2, BACKOFF_MAX_S);
				continue;
			}
			backoff = BACKOFF_MIN_S;
		} else {
			int left = mqtt_keepalive_time_left(&client);

			if (k_sem_take(&sample_sem, K_MSEC(CLAMP(left, 0, 1000))) == 0) {
				struct node_sample s;
				bool ok;

				k_mutex_lock(&sample_lock, K_FOREVER);
				s = latest;
				ok = have_sample;
				k_mutex_unlock(&sample_lock);
				ret = ok ? publish_state(&s) : 0;
				if (ret == 0) {
					/* repeat "online": a stale last will may land after a quick reconnect */
					ret = publish(TOPIC_STATUS, "online", 6);
				}
				if (ret) {
					LOG_WRN("Publish failed (%d)", ret);
					connected = false;
				} else if (ok) {
					atomic_set(&ever_ok, 1);
					LOG_INF("state published");
				}
			}
			wallclock_tick();
		}

		/* Handle PINGRESP/DISCONNECT, send PINGREQ when due */
		if (connected && zsock_poll(fds, 1, 0) > 0) {
			if (fds[0].revents & (ZSOCK_POLLERR | ZSOCK_POLLHUP | ZSOCK_POLLNVAL)) {
				connected = false;
			} else if (mqtt_input(&client) != 0) {
				connected = false;
			}
		}
		if (connected) {
			ret = mqtt_live(&client);
			if (ret != 0 && ret != -EAGAIN) {
				connected = false;
			}
		}
		if (!connected) {
			LOG_WRN("Broker connection lost");
			mqtt_abort(&client);
			k_sleep(K_SECONDS(backoff));
			backoff = MIN(backoff * 2, BACKOFF_MAX_S);
		}
	}
}

K_THREAD_DEFINE(mqtt_tid, 5120, mqtt_thread, NULL, NULL, NULL, K_LOWEST_APPLICATION_THREAD_PRIO,
		0, 0);
