#include <zephyr/kernel.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/logging/log.h>

#include "gas.h"

LOG_MODULE_REGISTER(gas, LOG_LEVEL_INF);

#define ZU DT_PATH(zephyr_user)

/* zephyr,user io-channels: 0 = S1 (AIN6), 1 = P1.06 (AIN2, MQ-2), 2 = ADS1115 ch 0 */
static const struct adc_dt_spec saadc_gas = ADC_DT_SPEC_GET_BY_IDX(ZU, 1);

static const struct gas_cfg cfg = {
	.alarm_mv = CONFIG_APP_GAS_ALARM_MV,
	.hyst_mv = CONFIG_APP_GAS_HYST_MV,
	.warmup_s = CONFIG_APP_GAS_WARMUP_S,
	.div_top_ohm = CONFIG_APP_GAS_DIV_TOP_OHM,
	.div_bottom_ohm = CONFIG_APP_GAS_DIV_BOTTOM_OHM,
	.pulldown_ohm = CONFIG_APP_GAS_PULLDOWN_OHM,
};

BUILD_ASSERT(CONFIG_APP_GAS_HYST_MV <= CONFIG_APP_GAS_ALARM_MV, "hysteresis above alarm level");

static struct gas_state state;
static bool adc_ok;

int gas_init(void)
{
	adc_ok = adc_is_ready_dt(&saadc_gas) && adc_channel_setup_dt(&saadc_gas) == 0;
	if (!adc_ok) {
		LOG_ERR("gas: SAADC setup failed");
		return -ENODEV;
	}
	return 0;
}

void gas_check(struct gas_result *r)
{
	int32_t pin_mv = -1;

	if (adc_ok) {
		int16_t buf;
		struct adc_sequence seq = {.buffer = &buf, .buffer_size = sizeof(buf)};

		if (adc_sequence_init_dt(&saadc_gas, &seq) == 0 && adc_read_dt(&saadc_gas, &seq) == 0) {
			int32_t v = buf;

			if (adc_raw_to_millivolts_dt(&saadc_gas, &v) == 0) {
				pin_mv = v;
			}
		}
	}
	*r = gas_evaluate(&state, &cfg, pin_mv, (uint32_t)(k_uptime_get() / 1000));
}
