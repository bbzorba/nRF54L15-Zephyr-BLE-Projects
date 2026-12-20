/*
 * MQ-2 gas sensor module on P1.06 (AIN2, SAADC channel@2, former soil sensor S6).
 * AO (0..5 V) -> R1 10k -> P1.06 node -> R2 20k || 1 MOhm shield pull-down -> GND.
 * Warm-up and alarm logic: gas_logic.c. Check every CONFIG_APP_GAS_CHECK_INTERVAL_S.
 */
#ifndef GAS_H_
#define GAS_H_

#include "gas_logic.h"

int gas_init(void);

/* One SAADC read + evaluation. r->ao_mv = GAS_MV_NA when there is no module. */
void gas_check(struct gas_result *r);

#endif
