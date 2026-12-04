#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include "light.h"

LOG_MODULE_REGISTER(main, LOG_LEVEL_INF);

int main(void)
{
	bool absent_logged = false;

	LOG_INF("TSL2591 light sensor demo");
	while (1) {
		uint32_t mlux;
		int err = light_get_lux(&mlux);

		if (err == 0) {
			absent_logged = false;
			LOG_INF("light: %u.%03u lux", mlux / 1000, mlux % 1000);
		} else if (!absent_logged || err != -ENODEV) {
			LOG_ERR("light read failed (%d); %s, retrying every 1 s", err,
				err == -ENODEV ? "sensor not ready - check wiring/addr 0x29, reset board"
					       : "transient");
			absent_logged = (err == -ENODEV);
		}
		k_sleep(K_SECONDS(1));
	}
	return 0;
}
