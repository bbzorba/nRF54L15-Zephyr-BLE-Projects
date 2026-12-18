/*
 * Wall-clock time for the "ts" field of the state message.
 *
 * No RTC: Unix time comes from SNTP and is kept as an offset to the uptime
 * clock. wallclock_tick() (called by the MQTT thread) syncs when online and
 * a sync is due: retry every RETRY_S until the first success, then every
 * RESYNC_S. Until then wallclock_unix() returns 0 and "ts" is omitted.
 */

#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/net/sntp.h>

#include "app.h"

LOG_MODULE_REGISTER(wallclock, LOG_LEVEL_INF);

#define SNTP_TIMEOUT_MS 3000
#define RESYNC_S        (6 * 3600)
#define RETRY_S         30
/* Anything earlier is not a real clock */
#define MIN_VALID_UNIX  1700000000ULL

static struct k_spinlock lock;
static int64_t offset_ms;       /* Unix ms minus uptime ms; 0 = never synced */
static uint32_t next_sync_at;   /* uptime seconds */

void wallclock_tick(void)
{
	struct sntp_time t;
	int64_t before, after, unix_ms;
	uint32_t now = k_uptime_seconds();
	int ret;

	if (!wifi_is_online() || now < next_sync_at) {
		return;
	}
	next_sync_at = now + RETRY_S;

	before = k_uptime_get();
	ret = sntp_simple(CONFIG_APP_SNTP_SERVER, SNTP_TIMEOUT_MS, &t);
	after = k_uptime_get();
	if (ret < 0 || t.seconds < MIN_VALID_UNIX) {
		LOG_WRN("SNTP sync with %s failed (%d)", CONFIG_APP_SNTP_SERVER, ret);
		return;
	}

	unix_ms = (int64_t)t.seconds * 1000 + (int64_t)(((uint64_t)t.fraction * 1000) >> 32);
	K_SPINLOCK(&lock) {
		/* The reply was sent between before and after: take the middle */
		offset_ms = unix_ms - (before + after) / 2;
	}
	next_sync_at = k_uptime_seconds() + RESYNC_S;
	LOG_INF("Clock synced with %s: %u (Unix s)", CONFIG_APP_SNTP_SERVER,
		(unsigned int)t.seconds);
}

uint32_t wallclock_unix(uint32_t uptime_s)
{
	int64_t off;

	K_SPINLOCK(&lock) {
		off = offset_ms;
	}
	if (off == 0) {
		return 0;
	}
	return (uint32_t)((off + (int64_t)uptime_s * 1000) / 1000);
}
