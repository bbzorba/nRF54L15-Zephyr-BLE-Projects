#ifndef LIGHT_H_
#define LIGHT_H_
#include <stdint.h>

/* Read ambient light in milli-lux (lux * 1000). Returns 0 or -errno
 * (-ENODEV if the sensor is absent; call again later to retry). */
int light_get_lux(uint32_t *milli_lux);
int light_probe(void);

#endif
