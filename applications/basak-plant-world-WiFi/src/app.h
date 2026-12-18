#ifndef APP_H_
#define APP_H_

#include <stdbool.h>
#include <stdint.h>

#include "moisture.h"

/* wifi.c: station, DHCP, reconnect with backoff */
int wifi_start(void);
bool wifi_is_online(void);
/* RSSI of the current AP in dBm, 0 if unknown */
int wifi_rssi(void);

/* wallclock.c: Unix time from SNTP */
/* Sync now if online and a sync is due (blocks up to a few seconds). */
void wallclock_tick(void);
/* Unix time of the given uptime (s); 0 until the first sync. */
uint32_t wallclock_unix(uint32_t uptime_s);

/* mqtt_pub.c */
struct node_sample {
	uint32_t uptime_s;                  /* when the sample was taken */
	uint32_t milli_lux;                 /* LIGHT_INVALID = no reading */
	uint8_t moist[MOIST_N];             /* percent, MOIST_INVALID = no reading */
};
/* Hand the newest sample to the MQTT thread (copied, newest wins). */
void mqtt_pub_submit(const struct node_sample *s);
/* True once a state message has been published since boot. */
bool mqtt_pub_ever_ok(void);

#endif
