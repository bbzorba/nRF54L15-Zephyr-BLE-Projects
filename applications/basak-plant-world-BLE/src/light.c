#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/i2c.h>
#include <hal/nrf_gpio.h>
#include <zephyr/logging/log.h>
#include "light.h"

LOG_MODULE_REGISTER(light, LOG_LEVEL_INF);

static const struct device *const dev = DEVICE_DT_GET(DT_NODELABEL(tsl2591));
static const struct i2c_dt_spec tsl_i2c = I2C_DT_SPEC_GET(DT_NODELABEL(tsl2591));

/*
 * Power-down between samples (TSL2591: ~275 uA active, ~2.3 uA powered down).
 * The Zephyr driver only does this through CONFIG_PM_DEVICE, which would also
 * keep the console UARTE enabled all the time (its low-power mode is compiled
 * out with PM_DEVICE). So the ENABLE register (0x00) is written directly:
 * PON|AEN = 0x03 (same value the driver's init writes) or 0 = power down.
 * Gain/integration registers keep their values while powered down.
 */
#define TSL_CMD_NORMAL 0xA0 /* CMD | normal transaction */
#define TSL_REG_ENABLE 0x00
#define TSL_REG_STATUS 0x13
#define TSL_PON_AEN    0x03
#define TSL_AVALID     BIT(0)
/* Default integration time 100 ms; a cycle may take up to 105 ms. */
#define TSL_INTEG_MS   110

static int tsl_power(bool on)
{
	uint8_t cmd[2] = {TSL_CMD_NORMAL | TSL_REG_ENABLE, on ? TSL_PON_AEN : 0};

	return i2c_write_dt(&tsl_i2c, cmd, sizeof(cmd));
}

void light_suspend(void)
{
	if (device_is_ready(dev)) {
		(void)tsl_power(false);
	}
}

/* A missing TSL2591 (not soldered / unplugged) is re-probed this often, silently:
 * only a change (found / lost) is logged. */
#define LIGHT_RETRY_S 600
static int64_t next_retry;
static bool was_ready;

static void light_retry(void)
{
	if (k_uptime_get() < next_retry) {
		return;
	}
	next_retry = k_uptime_get() + (int64_t)LIGHT_RETRY_S * 1000;
	(void)device_init(dev);
	if (device_is_ready(dev) != was_ready) {
		was_ready = device_is_ready(dev);
		LOG_INF("TSL2591 %s", was_ready ? "found" : "lost: N/A");
	}
	if (was_ready) {
		light_suspend();
	}
}

int light_get_lux(uint32_t *milli_lux)
{
	struct sensor_value v;
	uint8_t reg = TSL_CMD_NORMAL | TSL_REG_STATUS, status = 0;
	int err;

	if (!milli_lux) {
		return -EINVAL;
	}
	if (!device_is_ready(dev)) {
		/* Driver init failed (sensor missing/miswired): re-probe every LIGHT_RETRY_S. */
		light_retry();
		if (!device_is_ready(dev)) {
			return -ENODEV;
		}
	}
	/* Power up, wait for one full integration cycle, read, power down. */
	err = tsl_power(true);
	if (err) {
		return err;
	}
	for (int i = 0; i < 3; i++) {
		k_msleep(TSL_INTEG_MS);
		err = i2c_write_read_dt(&tsl_i2c, &reg, 1, &status, 1);
		if (err || (status & TSL_AVALID)) {
			break;
		}
	}
	if (!err) {
		err = sensor_sample_fetch_chan(dev, SENSOR_CHAN_LIGHT);
	}
	(void)tsl_power(false);
	if (err) {
		return err;
	}
	err = sensor_channel_get(dev, SENSOR_CHAN_LIGHT, &v);
	if (err) {
		return err;
	}
	int64_t m = (int64_t)v.val1 * 1000 + v.val2 / 1000;

	*milli_lux = m < 0 ? 0 : (uint32_t)m;
	return 0;
}

/* Logs the SDA/SCL levels and the addresses that answer on I2C22, then
 * initialises the TSL2591 (deferred init). Returns 0 if the sensor is ready.
 */
int light_probe(void)
{
	const struct device *bus = DEVICE_DT_GET(DT_BUS(DT_NODELABEL(tsl2591)));
	uint8_t dummy;
	int found = 0;

	LOG_INF("I2C22 idle levels: SDA(P1.12)=%d SCL(P1.11)=%d (1 = pulled up)",
		nrf_gpio_pin_read(NRF_GPIO_PIN_MAP(1, 12)),
		nrf_gpio_pin_read(NRF_GPIO_PIN_MAP(1, 11)));
	if (!device_is_ready(bus)) {
		LOG_ERR("I2C22 bus not ready");
		return -ENODEV;
	}
	for (uint16_t a = 0x08; a <= 0x77; a++) {
		if (i2c_read(bus, &dummy, 1, a) == 0) {
			LOG_INF("I2C device answers at 0x%02x", a);
			found++;
		}
	}
	LOG_INF("I2C scan done: %d device(s)", found);
	next_retry = k_uptime_get() + (int64_t)LIGHT_RETRY_S * 1000;
	if (device_is_ready(dev)) {
		was_ready = true;
		light_suspend();
		return 0;
	}
	int err = device_init(dev);

	was_ready = device_is_ready(dev);
	LOG_INF("TSL2591 init: %d (%s)", err, was_ready ? "ready" : "not ready");
	light_suspend(); /* powered up only while sampling */
	return device_is_ready(dev) ? 0 : -ENODEV;
}
