#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/logging/log.h>

#include "moisture.h"

LOG_MODULE_REGISTER(moisture, LOG_LEVEL_INF);

#define ZU DT_PATH(zephyr_user)

static const struct adc_dt_spec adc_ch[MOIST_N] = {
	ADC_DT_SPEC_GET_BY_IDX(ZU, 0),
};
static const struct gpio_dt_spec pwr[MOIST_N] = {
	GPIO_DT_SPEC_GET_BY_IDX(ZU, moisture_power_gpios, 0),
};
static bool ready[MOIST_N];

int moisture_init(void)
{
	int ok = 0;

	for (int i = 0; i < MOIST_N; i++) {
		if (!adc_is_ready_dt(&adc_ch[i]) || !gpio_is_ready_dt(&pwr[i])) {
			LOG_ERR("sensor %d: adc/gpio not ready", i);
			continue;
		}
		if (adc_channel_setup_dt(&adc_ch[i]) ||
		    gpio_pin_configure_dt(&pwr[i], GPIO_OUTPUT_INACTIVE)) {
			LOG_ERR("sensor %d: setup failed", i);
			continue;
		}
		ready[i] = true;
		ok++;
	}
	return ok ? 0 : -ENODEV;
}

int moisture_read(int idx, int32_t *raw, int32_t *mv, uint8_t *pct)
{
	int16_t buf;
	struct adc_sequence seq = {
		.buffer = &buf,
		.buffer_size = sizeof(buf),
	};
	int err;

	if (idx < 0 || idx >= MOIST_N || !ready[idx]) {
		return -ENODEV;
	}
	err = adc_sequence_init_dt(&adc_ch[idx], &seq);
	if (err) {
		return err;
	}
	gpio_pin_set_dt(&pwr[idx], 1);
	k_msleep(MOIST_SETTLE_MS);
	err = adc_read_dt(&adc_ch[idx], &seq);
	gpio_pin_set_dt(&pwr[idx], 0);
	if (err) {
		return err;
	}

	int32_t v = buf;

	*raw = v;
	err = adc_raw_to_millivolts_dt(&adc_ch[idx], &v);
	if (err) {
		return err;
	}
	*mv = v;

	/* Linear map dry..wet -> 0..100 %, clamped. */
	int32_t p = (MOIST_DRY_MV - v) * 100 / (MOIST_DRY_MV - MOIST_WET_MV);

	*pct = (uint8_t)CLAMP(p, 0, 100);
	return 0;
}
