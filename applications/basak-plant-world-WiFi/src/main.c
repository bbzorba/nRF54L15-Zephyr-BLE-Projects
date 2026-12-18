/*
 * nRF54L15 DK + ESP-01S (ESP8266 AT) - "living-room-node" Wi-Fi variant.
 *
 * Every CONFIG_APP_MQTT_STATE_INTERVAL_S (60 s) the TSL2591 (light.c, I2C22,
 * powered down in between) and the soil-moisture sensors (moisture.c) are
 * read and the sample is handed to the MQTT thread (mqtt_pub.c), which
 * publishes it to the broker over TLS. Wi-Fi (wifi.c) and the clock
 * (wallclock.c, SNTP) are brought up in the background; sampling goes on
 * while offline, only the newest sample is kept.
 *
 * Console: deployed builds have none (prj.conf, no logging); debug.conf turns
 * it on (UART20, VCOM1 of the debugger). No LEDs are driven.
 */

#include <stdio.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "app.h"
#include "light.h"
#include "moisture.h"
#include "ota.h"

LOG_MODULE_REGISTER(basak_plant_world, LOG_LEVEL_INF);

#define SAMPLE_MS   (CONFIG_APP_MQTT_STATE_INTERVAL_S * 1000LL)
/* Wake at least this often to feed the 30 s hardware watchdog (ota.c). */
#define WDT_FEED_MS 20000LL

static void sample(void)
{
	struct node_sample s = { .uptime_s = k_uptime_seconds() };
	int lerr = light_get_lux(&s.milli_lux);

	if (lerr) {
		s.milli_lux = LIGHT_INVALID; /* no sensor / read error: N/A */
	}
	for (int i = 0; i < MOIST_N; i++) {
		int32_t raw, mv;

		if (moisture_read(i, &raw, &mv, &s.moist[i])) {
			s.moist[i] = MOIST_INVALID; /* -ENODEV: ADC absent, logged once by moisture.c */
		}
	}
	if (IS_ENABLED(CONFIG_LOG)) {
		if (s.milli_lux != LIGHT_INVALID) {
			LOG_INF("sample: light %u.%03u lx, moisture S1 %u S2 %u S3 %u S4 %u S5 %u S6 %u",
				s.milli_lux / 1000, s.milli_lux % 1000, s.moist[0], s.moist[1],
				s.moist[2], s.moist[3], s.moist[4], s.moist[5]);
		} else {
			LOG_INF("sample: light N/A (%d), moisture S1 %u S2 %u S3 %u S4 %u S5 %u S6 %u",
				lerr, s.moist[0], s.moist[1], s.moist[2], s.moist[3], s.moist[4],
				s.moist[5]);
		}
	}
	mqtt_pub_submit(&s);
}

int main(void)
{
	int64_t next_sample, wake_at;
	bool confirmed = false;

	ota_init();
	(void)light_probe();
	(void)moisture_init();
	if (wifi_start() != 0) {
		LOG_ERR("Wi-Fi not available: sampling only");
	}

	LOG_INF("Sampling and publishing every %d s", CONFIG_APP_MQTT_STATE_INTERVAL_S);
	next_sample = k_uptime_get();
	for (;;) {
		if (k_uptime_get() >= next_sample) {
			sample();
			next_sample = k_uptime_get() + SAMPLE_MS;
		}
		if (!confirmed && mqtt_pub_ever_ok()) {
			ota_online(); /* the network path works: keep this firmware */
			confirmed = true;
		}
		ota_feed();

		/* CPU idles until the next sample or the next watchdog feed. */
		wake_at = MIN(next_sample, k_uptime_get() + WDT_FEED_MS);
		wake_at = MIN(wake_at, k_uptime_get() + 1000); /* poll the MQTT confirmation */
		k_sleep(K_TIMEOUT_ABS_MS(wake_at));
	}
}
