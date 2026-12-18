#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/logging/log.h>

#include "moisture.h"

/* Per-header calibration from applications/moisture_calibration (0 = use the
 * global MOIST_DRY_MV / MOIST_WET_MV defaults). Re-run the calibration tool and
 * rebuild to update. */
#if __has_include("../../moisture_calibration/calibration/moisture_cal.h")
#include "../../moisture_calibration/calibration/moisture_cal.h"
#endif
#ifndef MOIST_CAL_DRY_MV
#define MOIST_CAL_DRY_MV { 0 }
#define MOIST_CAL_WET_MV { 0 }
#endif
static const int32_t cal_dry_mv[MOIST_N] = MOIST_CAL_DRY_MV;
static const int32_t cal_wet_mv[MOIST_N] = MOIST_CAL_WET_MV;

LOG_MODULE_REGISTER(moisture, LOG_LEVEL_INF);

#define ZU DT_PATH(zephyr_user)
#define ADS_NODE DT_NODELABEL(ads1115)

/* zephyr,user io-channels: 0 = S1 (AIN6), 1 = S6 (AIN2), 2 = ADS1115 ch 0 */
static const struct adc_dt_spec saadc_s1 = ADC_DT_SPEC_GET_BY_IDX(ZU, 0);
static const struct adc_dt_spec saadc_s6 = ADC_DT_SPEC_GET_BY_IDX(ZU, 1);
static const struct adc_dt_spec ads_tmpl = ADC_DT_SPEC_GET_BY_IDX(ZU, 2);
static const struct i2c_dt_spec ads_i2c = I2C_DT_SPEC_GET(ADS_NODE);

static bool saadc_ok[2];   /* S1, S6 */
static bool ads_ok;        /* ADS1115 answered on I2C */
static bool ads_logged;
static int64_t ads_next_probe;

/* ADS1115 present? A 2-byte read of the conversion register (pointer reset
 * value 0) ACKs only if the chip is on the bus. Logged at boot and on change
 * only, so a missing chip does not spam the log. */
static void ads_probe(void)
{
	uint8_t b[2];
	bool was = ads_ok;

	ads_next_probe = k_uptime_get() + (int64_t)MOIST_ADS_RETRY_S * 1000;
	ads_ok = device_is_ready(ads_i2c.bus) && adc_is_ready_dt(&ads_tmpl) &&
		 i2c_read_dt(&ads_i2c, b, sizeof(b)) == 0;
	if (ads_ok != was || !ads_logged) {
		LOG_INF("ADS1115 (S2..S5) %s", ads_ok ? "found" : "not found: N/A");
		ads_logged = true;
	}
}

int moisture_init(void)
{
	const struct adc_dt_spec *s[2] = {&saadc_s1, &saadc_s6};

	for (int i = 0; i < 2; i++) {
		saadc_ok[i] = adc_is_ready_dt(s[i]) && adc_channel_setup_dt(s[i]) == 0;
		if (!saadc_ok[i]) {
			LOG_ERR("S%d: SAADC setup failed", i ? 6 : 1);
		}
	}
	ads_probe();
	return (saadc_ok[0] || saadc_ok[1] || ads_ok) ? 0 : -ENODEV;
}

static int read_one(const struct adc_dt_spec *spec, const struct adc_channel_cfg *cfg,
		    int32_t *raw, int32_t *mv)
{
	int16_t buf;
	struct adc_sequence seq = {
		.buffer = &buf,
		.buffer_size = sizeof(buf),
	};
	int err;

	if (cfg) {
		err = adc_channel_setup(spec->dev, cfg);
		if (err) {
			return err;
		}
	}
	err = adc_sequence_init_dt(spec, &seq);
	if (!err) {
		err = adc_read_dt(spec, &seq);
	}
	if (err) {
		return err;
	}
	int32_t v = buf;

	*raw = v;
	err = adc_raw_to_millivolts_dt(spec, &v);
	*mv = v;
	return err;
}

int moisture_read(int idx, int32_t *raw, int32_t *mv, uint8_t *pct)
{
	int err;

	*pct = MOIST_INVALID;
	if (idx < 0 || idx >= MOIST_N) {
		return -EINVAL;
	}
	if (!(CONFIG_APP_MOIST_ENABLED_MASK & BIT(idx))) {
		return -ENODEV; /* disabled in Kconfig: reported as N/A */
	}
	if (idx == 0 || idx == MOIST_N - 1) {
		int k = idx ? 1 : 0;

		if (!saadc_ok[k]) {
			return -ENODEV;
		}
		err = read_one(k ? &saadc_s6 : &saadc_s1, NULL, raw, mv);
		if (err) {
			return err;
		}
	} else {
		if (!ads_ok && idx == 1 && k_uptime_get() >= ads_next_probe) {
			ads_probe();
		}
		if (!ads_ok) {
			return -ENODEV;
		}
		/* The driver has one channel (id 0): re-point its mux at AIN(idx-1). */
		struct adc_channel_cfg cfg = ads_tmpl.channel_cfg;

		cfg.input_positive = idx - 1;
		err = read_one(&ads_tmpl, &cfg, raw, mv);
		if (err) {
			/* Chip gone: stop using it until the next probe. */
			ads_ok = false;
			LOG_WRN("ADS1115 read failed (%d): S2..S5 N/A", err);
			return -ENODEV;
		}
	}
	if (*mv < MOIST_MIN_MV || *mv > MOIST_MAX_MV) {
		return 0; /* nothing plugged in (pull-down) or broken wire: N/A */
	}
	/* Linear map dry..wet -> 0..100 %, clamped; per-header calibration if valid. */
	int32_t dry = MOIST_DRY_MV, wet = MOIST_WET_MV;

	if (cal_dry_mv[idx] > cal_wet_mv[idx] && cal_wet_mv[idx] > 0) {
		dry = cal_dry_mv[idx];
		wet = cal_wet_mv[idx];
	}
	int32_t p = (dry - *mv) * 100 / (dry - wet);

	*pct = (uint8_t)CLAMP(p, 0, 100);
	return 0;
}
