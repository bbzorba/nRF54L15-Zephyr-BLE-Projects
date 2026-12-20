#include "gas_logic.h"

static uint32_t bottom_ohm(const struct gas_cfg *cfg)
{
	uint64_t r2 = cfg->div_bottom_ohm, rp = cfg->pulldown_ohm;

	if (!rp) {
		return (uint32_t)r2;
	}
	return (uint32_t)((r2 * rp) / (r2 + rp));
}

uint32_t gas_pin_to_ao_mv(uint32_t pin_mv, const struct gas_cfg *cfg)
{
	uint64_t rb = bottom_ohm(cfg);

	if (!rb) {
		return 0;
	}
	/* AO = pin * (Rt + Rb) / Rb */
	return (uint32_t)(((uint64_t)pin_mv * (cfg->div_top_ohm + rb) + rb / 2) / rb);
}

bool gas_probe_present(int32_t probe_mv, uint32_t min_mv)
{
	return probe_mv >= 0 && (uint32_t)probe_mv >= min_mv;
}

struct gas_result gas_evaluate(struct gas_state *st, const struct gas_cfg *cfg,
			       int32_t pin_mv, uint32_t uptime_s)
{
	struct gas_result r = {.ao_mv = GAS_MV_NA, .flags = 0, .alarm_changed = false};
	bool was = st->alarm;

	if (pin_mv < GAS_PIN_MIN_MV) {
		/* No module (or ADC error): N/A, never an alarm. */
		st->alarm = false;
	} else {
		uint32_t ao = gas_pin_to_ao_mv((uint32_t)pin_mv, cfg);

		r.ao_mv = ao > 0xFFFE ? 0xFFFE : (uint16_t)ao;
		if (uptime_s < cfg->warmup_s) {
			r.flags |= GAS_FLAG_WARMUP;
			st->alarm = false;
		} else if (!st->alarm) {
			st->alarm = ao >= cfg->alarm_mv;
		} else {
			st->alarm = !(ao < cfg->hyst_mv);
		}
	}
	if (st->alarm) {
		r.flags |= GAS_FLAG_ALARM;
	}
	r.alarm_changed = (was != st->alarm);
	return r;
}

void gas_encode(const struct gas_result *r, uint8_t out[4])
{
	out[0] = (uint8_t)(r->ao_mv & 0xFF);
	out[1] = (uint8_t)(r->ao_mv >> 8);
	out[2] = r->flags;
	out[3] = 0;
}
