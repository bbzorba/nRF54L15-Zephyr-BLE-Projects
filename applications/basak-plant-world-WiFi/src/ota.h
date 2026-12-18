#ifndef OTA_H_
#define OTA_H_

/* Watchdog + MCUboot trial-image supervision (no over-the-air update path). */
void ota_init(void);
/* Feed the hardware watchdog (call at least every 20 s). */
void ota_feed(void);
/* The network path works (first MQTT publish): confirm a trial image. */
void ota_online(void);

#endif
