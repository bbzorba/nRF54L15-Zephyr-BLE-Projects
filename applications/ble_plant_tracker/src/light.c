#include <zephyr/device.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/i2c.h>
#include <hal/nrf_gpio.h>
#include <zephyr/logging/log.h>
#include "light.h"

LOG_MODULE_REGISTER(light, LOG_LEVEL_INF);

static const struct device *const dev = DEVICE_DT_GET(DT_NODELABEL(tsl2591));

int light_get_lux(uint32_t *milli_lux)
{
	struct sensor_value v;
	int err;

	if (!milli_lux) {
		return -EINVAL;
	}
	if (!device_is_ready(dev)) {
		/* Driver init failed (sensor missing/miswired); device_init is not retried. */
		return -ENODEV;
	}
	err = sensor_sample_fetch_chan(dev, SENSOR_CHAN_LIGHT);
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
	if (device_is_ready(dev)) {
		return 0;
	}
	int err = device_init(dev);

	LOG_INF("TSL2591 init: %d (%s)", err, device_is_ready(dev) ? "ready" : "not ready");
	return device_is_ready(dev) ? 0 : -ENODEV;
}
