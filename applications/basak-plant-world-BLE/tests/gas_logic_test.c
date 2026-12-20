/* Host test for src/gas_logic.c:  gcc -Wall -Wextra -I../src gas_logic_test.c ../src/gas_logic.c && ./a.out */
#include <stdio.h>
#include <stdlib.h>
#include "gas_logic.h"
#include "light_logic.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static const struct gas_cfg cfg = {2000, 1800, 180, 10000, 20000, 1000000};

/* pin voltage that corresponds to an AO voltage with the real divider */
static int32_t pin_for_ao(int ao)
{
	double rb = 20000.0 * 1e6 / (20000.0 + 1e6);

	return (int32_t)(ao * rb / (10000.0 + rb) + 0.5);
}

int main(void)
{
	struct gas_state st = {0};
	struct gas_result r;

	CHECK(abs((int)gas_pin_to_ao_mv(pin_for_ao(5000), &cfg) - 5000) <= 3);
	CHECK(pin_for_ao(5000) > 3300 && pin_for_ao(5000) < 3320);
	CHECK(gas_pin_to_ao_mv(0, &cfg) == 0);
	{ struct gas_cfg nopd = cfg; nopd.pulldown_ohm = 0; CHECK(gas_pin_to_ao_mv(1000, &nopd) == 1500); }

	r = gas_evaluate(&st, &cfg, 10, 500);
	CHECK(r.ao_mv == GAS_MV_NA && r.flags == 0 && !r.alarm_changed);
	r = gas_evaluate(&st, &cfg, -5, 500);
	CHECK(r.ao_mv == GAS_MV_NA && r.flags == 0);
	r = gas_evaluate(&st, &cfg, 49, 500);
	CHECK(r.ao_mv == GAS_MV_NA);
	r = gas_evaluate(&st, &cfg, 50, 500);
	CHECK(r.ao_mv != GAS_MV_NA);

	st.alarm = false;
	r = gas_evaluate(&st, &cfg, pin_for_ao(4000), 100);
	CHECK(r.flags == GAS_FLAG_WARMUP && !st.alarm && !r.alarm_changed);
	CHECK(abs((int)r.ao_mv - 4000) <= 3);
	r = gas_evaluate(&st, &cfg, pin_for_ao(4000), 179);
	CHECK(r.flags == GAS_FLAG_WARMUP);

	r = gas_evaluate(&st, &cfg, pin_for_ao(1500), 180);
	CHECK(r.flags == 0 && !r.alarm_changed);
	r = gas_evaluate(&st, &cfg, pin_for_ao(1990), 190);
	CHECK(r.flags == 0 && !r.alarm_changed);
	r = gas_evaluate(&st, &cfg, pin_for_ao(2010), 200);
	CHECK(r.flags == GAS_FLAG_ALARM && r.alarm_changed);
	r = gas_evaluate(&st, &cfg, pin_for_ao(1900), 210);
	CHECK(r.flags == GAS_FLAG_ALARM && !r.alarm_changed);
	r = gas_evaluate(&st, &cfg, pin_for_ao(1790), 220);
	CHECK(r.flags == 0 && r.alarm_changed);
	r = gas_evaluate(&st, &cfg, pin_for_ao(1900), 230);
	CHECK(r.flags == 0 && !r.alarm_changed);

	gas_evaluate(&st, &cfg, pin_for_ao(3000), 240);
	CHECK(st.alarm);
	r = gas_evaluate(&st, &cfg, 0, 250);
	CHECK(r.ao_mv == GAS_MV_NA && r.flags == 0 && r.alarm_changed);

	/* presence probe: pin with ~13k internal pull-down; Thevenin AO via 10k, Rb=20k||1M||13k */
	{
		double rb = 1.0 / (1.0 / 20000 + 1.0 / 1e6 + 1.0 / 13000);
		int lo = (int)(300 * rb / (10000 + rb) + 0.5);        /* clean-air AO 0.3 V */
		int lo5 = (int)(300 * rb / (10000 + 5000 + rb) + 0.5); /* + 5k module source */
		double rbw = 1.0 / (1.0 / 20000 + 1.0 / 1e6 + 1.0 / 10000); /* weakest pull-down */

		CHECK(lo >= 100 && lo5 >= 80);
		CHECK(gas_probe_present(lo, 30) && gas_probe_present(lo5, 30));
		CHECK(gas_probe_present((int)(300 * rbw / (15000 + rbw)), 30));
		CHECK(!gas_probe_present(0, 30) && !gas_probe_present(5, 30) && !gas_probe_present(-1, 30));
		CHECK(gas_probe_present(30, 30) && !gas_probe_present(29, 30));
	}

	{
		uint8_t b[4];
		struct gas_result e = {.ao_mv = 0x1234, .flags = 3};

		gas_encode(&e, b);
		CHECK(b[0] == 0x34 && b[1] == 0x12 && b[2] == 3 && b[3] == 0);
		e.ao_mv = GAS_MV_NA; e.flags = 0;
		gas_encode(&e, b);
		CHECK(b[0] == 0xFF && b[1] == 0xFF && b[2] == 0 && b[3] == 0);
	}

	/* lux N/A: any error -> 0xFFFFFFFF, real values pass through (even 0 lux) */
	CHECK(light_report(-19, 0) == 0xFFFFFFFFu);
	CHECK(light_report(-5, 1234) == 0xFFFFFFFFu);
	CHECK(light_report(0, 0) == 0);
	CHECK(light_report(0, 123456) == 123456);

	printf(fails ? "%d FAILED\n" : "all gas_logic tests passed\n", fails);
	return fails != 0;
}
