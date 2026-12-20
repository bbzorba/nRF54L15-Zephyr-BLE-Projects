/* Pure helper (host-testable, tests/gas_logic_test.c): value sent in the light_lux characteristic. */
#ifndef LIGHT_LOGIC_H_
#define LIGHT_LOGIC_H_
#include <stdint.h>

#define LIGHT_INVALID 0xFFFFFFFFu   /* N/A: sensor absent / probe or read failed */

/* err != 0 (absent, probe or read failure) -> N/A; a real reading never equals the sentinel. */
static inline uint32_t light_report(int err, uint32_t milli_lux)
{
	return (err || milli_lux == LIGHT_INVALID) ? LIGHT_INVALID : milli_lux;
}
#endif
