#ifndef OTA_H_
#define OTA_H_

/* Starts the watchdog; call early in main(). */
void ota_init(void);

/* Call once Bluetooth is up and advertising: confirms a trial image. */
void ota_ble_up(void);

/* Call from the main loop (every few seconds at least). */
void ota_feed(void);

#endif
