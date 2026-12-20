/*
 * HW390 capacitive soil-moisture sensors S1..S6 (always powered from VDD).
 *  - S1: P1.13 / AIN6 (SAADC)        - S6: removed (P1.06 is the MQ-2 gas input, gas.c; always N/A)
 *  - S2..S5: ADS1115 AIN0..AIN3 on I2C22 (0x48), may be absent.
 * See the board overlay in boards/. A sensor whose AOUT is outside MOIST_MIN_MV..
 * MOIST_MAX_MV (unplugged: the shield's 1 MOhm pull-down gives ~0 V), or
 * whose ADC is missing, reads MOIST_INVALID (N/A).
 */
#ifndef MOISTURE_H_
#define MOISTURE_H_

#include <stdint.h>

#define MOIST_N 6
#define MOIST_INVALID 0xFF

/* ---- Calibration (millivolts at AOUT). HW390 output is HIGH when dry and
 * LOW when wet. Defaults; per-header values come from moisture_calibration (moisture.c). ---- */
#define MOIST_DRY_MV 2800
#define MOIST_WET_MV 1300

/* Plausible AOUT window; outside -> N/A (no sensor / broken wire). */
#define MOIST_MIN_MV 200
#define MOIST_MAX_MV 3200

/* Re-check a missing ADS1115 this often (it can be soldered on later). */
#define MOIST_ADS_RETRY_S 600

int moisture_init(void);

/* Sample sensor idx (0 = S1 .. 5 = S6): raw counts, millivolts, percent.
 * Returns 0 with *pct = MOIST_INVALID when the value is out of range,
 * -ENODEV (silently) when the sensor's ADC is not available. */
int moisture_read(int idx, int32_t *raw, int32_t *mv, uint8_t *pct);

#endif
