/*
 * MQ-2 gas sensor: pure logic (no Zephyr), host-testable (tests/gas_logic_test.c).
 *
 * The module's AO (0..5 V) goes through R1 (top) / R2 (bottom, in parallel with the
 * shield's 1 MOhm pull-down) to the SAADC pin P1.06. The pin sees AO * Rb / (Rt + Rb).
 */
#ifndef GAS_LOGIC_H_
#define GAS_LOGIC_H_

#include <stdbool.h>
#include <stdint.h>

#define GAS_MV_NA 0xFFFF
#define GAS_FLAG_ALARM  0x01
#define GAS_FLAG_WARMUP 0x02
/* Below this voltage at the pin the module is taken as unplugged (1 MOhm pulls to 0). */
#define GAS_PIN_MIN_MV 50

struct gas_cfg {
	uint32_t alarm_mv;      /* alarm when AO >= alarm_mv */
	uint32_t hyst_mv;       /* alarm clears when AO < hyst_mv (hyst_mv <= alarm_mv) */
	uint32_t warmup_s;      /* no alarm until this many seconds after boot */
	uint32_t div_top_ohm;   /* R1 */
	uint32_t div_bottom_ohm;/* R2 */
	uint32_t pulldown_ohm;  /* shield pull-down on the net, in parallel with R2 (0 = none) */
};

struct gas_state {
	bool alarm;
};

struct gas_result {
	uint16_t ao_mv;   /* GAS_MV_NA when no module / no reading */
	uint8_t flags;    /* GAS_FLAG_* */
	bool alarm_changed;
};

/* Presence probe: pin voltage with the internal pull-down on. True = something drives the pin. */
bool gas_probe_present(int32_t probe_mv, uint32_t min_mv);

/* Pin millivolts -> AO millivolts (rounded). */
uint32_t gas_pin_to_ao_mv(uint32_t pin_mv, const struct gas_cfg *cfg);

/* Evaluate one reading. pin_mv < 0 = ADC error (treated as N/A). */
struct gas_result gas_evaluate(struct gas_state *st, const struct gas_cfg *cfg,
			       int32_t pin_mv, uint32_t uptime_s);

/* The 4-byte GATT value: uint16 LE gas_mv, uint8 flags, uint8 reserved = 0. */
void gas_encode(const struct gas_result *r, uint8_t out[4]);

#endif
