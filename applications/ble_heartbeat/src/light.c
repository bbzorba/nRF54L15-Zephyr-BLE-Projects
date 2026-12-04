#include <zephyr/device.h>
#include <zephyr/drivers/sensor.h>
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
