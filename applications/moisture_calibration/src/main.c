/*
 * Soil-moisture sensor calibration stream for the nRF54L15 DK.
 *
 * Reads the sensor AOUT on P1.13 (AIN6) every PERIOD_MS with the same SAADC
 * settings as applications/ble_plant_tracker and prints, on the console
 * (UART20 -> J-Link VCOM1, COM24, 115200):
 *
 *   CAL BOOT moisture_calibration <version> pin=P1.13 period_ms=250   (once, after power-on/reset)
 *   CAL mv=<millivolts> raw=<counts>                                    (every PERIOD_MS)
 *   CAL err=<errno>                                                     (ADC failure)
 *
 * tools/moisture_calib.py parses these lines. The stream stops when the board
 * is powered off; the script uses that (and the BOOT line) to know a sensor
 * swap happened with the power off.
 */
#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/adc.h>
#include <zephyr/sys/printk.h>
#include <app_version.h>

#define PERIOD_MS 250

static const struct adc_dt_spec aout = ADC_DT_SPEC_GET_BY_IDX(DT_PATH(zephyr_user), 0);

int main(void)
{
	int16_t buf;
	struct adc_sequence seq = {
		.buffer = &buf,
		.buffer_size = sizeof(buf),
	};
	int err;

	printk("CAL BOOT moisture_calibration %s pin=P1.13 period_ms=%d\n", APP_VERSION_STRING,
	       PERIOD_MS);

	err = adc_is_ready_dt(&aout) ? adc_channel_setup_dt(&aout) : -ENODEV;
	err = err ?: adc_sequence_init_dt(&aout, &seq);
	while (err) {
		printk("CAL err=%d (ADC setup)\n", err);
		k_msleep(1000);
	}
	for (;;) {
		err = adc_read_dt(&aout, &seq);
		if (err) {
			printk("CAL err=%d\n", err);
		} else {
			int32_t mv = buf;

			(void)adc_raw_to_millivolts_dt(&aout, &mv);
			printk("CAL mv=%d raw=%d\n", mv, buf);
		}
		k_msleep(PERIOD_MS);
	}
	return 0;
}
