#ifndef LIGHT_H_
#define LIGHT_H_
#include <stdint.h>

/* Read ambient light in milli-lux (lux * 1000). Returns 0 or -errno
 * (-ENODEV if the sensor is absent; call again later to retry). */
/* Sentinel sent as milli-lux when the sensor is missing / read fails (= N/A). */
#define LIGHT_INVALID 0xFFFFFFFFu

int light_get_lux(uint32_t *milli_lux);
int light_probe(void);
/* Power the TSL2591 down (light_get_lux() powers it up for each reading). */
void light_suspend(void);

#endif
