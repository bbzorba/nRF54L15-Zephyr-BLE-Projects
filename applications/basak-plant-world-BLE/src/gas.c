#include <zephyr/kernel.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/drivers/gpio.h>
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

#if CONFIG_APP_GAS_DETECT
/* P1.06 (AIN2) as GPIO, only used to switch the internal pull-down on for the probe. */
#define GAS_PIN 6
static const struct device *const gpio1 = DEVICE_DT_GET(DT_NODELABEL(gpio1));
#endif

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

static int32_t read_pin_mv(void)
{
	int16_t buf;
	struct adc_sequence seq = {.buffer = &buf, .buffer_size = sizeof(buf)};
	int32_t v;

	if (adc_sequence_init_dt(&saadc_gas, &seq) != 0 || adc_read_dt(&saadc_gas, &seq) != 0) {
		return -1;
	}
	v = buf;
	return adc_raw_to_millivolts_dt(&saadc_gas, &v) == 0 ? v : -1;
}

void gas_check(struct gas_result *r)
{
	int32_t pin_mv = -1;

	if (adc_ok) {
		bool present = true;

#if CONFIG_APP_GAS_DETECT
		if (device_is_ready(gpio1)) {
			int32_t probe;

			gpio_pin_configure(gpio1, GAS_PIN, GPIO_INPUT | GPIO_PULL_DOWN);
			k_msleep(2);
			probe = read_pin_mv();
			gpio_pin_configure(gpio1, GAS_PIN, GPIO_DISCONNECTED);
			present = gas_probe_present(probe, CONFIG_APP_GAS_DETECT_MV);
			if (present) {
				/* Let the node recover from the pull-down before the real
				 * read: with the optional C1 (100 nF) fitted, tau =
				 * (10k || 20k) * 100 nF ~ 0.67 ms; 5 ms is > 7 tau
				 * (< 0.1 % error). */
				k_msleep(5);
			}
			LOG_DBG("gas probe %d mV present %d", (int)probe, present);
		}
#endif
		if (present) {
			pin_mv = read_pin_mv();
		}
	}
	*r = gas_evaluate(&state, &cfg, pin_mv, (uint32_t)(k_uptime_get() / 1000));
}
