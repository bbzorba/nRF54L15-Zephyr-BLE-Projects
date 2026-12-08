/*
 * HW390 capacitive soil-moisture sensor(s).
 * Sensor VCC is switched by a GPIO and powered only while sampling; AOUT is
 * read with the SAADC (see boards/*.overlay for pins). Designed for N sensors:
 * add a channel + power gpio in the overlay and raise MOIST_N.
 */
#ifndef MOISTURE_H_
#define MOISTURE_H_

#include <stdint.h>

#define MOIST_N 1
#define MOIST_INVALID 0xFF

/* ---- Calibration (millivolts at AOUT). HW390 output is HIGH when dry and
 * LOW when wet. Measure in air (dry) and in water (wet) and edit these. ---- */
#define MOIST_DRY_MV 2800
#define MOIST_WET_MV 1300

/* Power settle time before sampling. */
#define MOIST_SETTLE_MS 100

int moisture_init(void);

/* Sample sensor idx: raw SAADC counts, millivolts and percent (0..100). */
int moisture_read(int idx, int32_t *raw, int32_t *mv, uint8_t *pct);

#endif
