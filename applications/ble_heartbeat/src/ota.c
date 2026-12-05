/*
 * Firmware update over BLE (mcumgr SMP, image + os groups, see prj.conf).
 *
 * A PC or phone uploads a signed image to slot 1, marks it for test and
 * resets the node. MCUboot swaps it in and boots it on trial. It is kept
 * only if it confirms itself: we confirm once Bluetooth is up and
 * advertising, i.e. the update path works again so a later fix can be sent.
 *
 * Rollback when it does not get there: any reset of an unconfirmed image
 * makes MCUboot restore the previous one. Resets come from
 *  - the hardware watchdog (WDT31, 30 s), fed by the main loop: hangs,
 *  - a trial timer: not confirmed within OTA_TRIAL_S -> reboot
 *    (e.g. Bluetooth failed to start).
 */

#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/logging/log_ctrl.h>
#include <zephyr/sys/reboot.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/dfu/mcuboot.h>
#include <app_version.h>

#include "ota.h"

LOG_MODULE_REGISTER(ota, LOG_LEVEL_INF);

#define WDT_TIMEOUT_MS 30000
#define OTA_TRIAL_S    120

static const struct device *const wdt = DEVICE_DT_GET(DT_ALIAS(watchdog0));
static int wdt_channel = -1;
static struct k_work_delayable trial_timeout;

static void trial_timeout_handler(struct k_work *work)
{
	if (!boot_is_img_confirmed()) {
		LOG_ERR("Trial firmware %s not confirmed in %d s, rebooting to roll back",
			APP_VERSION_STRING, OTA_TRIAL_S);
		LOG_PANIC();
		sys_reboot(SYS_REBOOT_COLD);
	}
}

void ota_init(void)
{
	const struct wdt_timeout_cfg cfg = {
		.window.max = WDT_TIMEOUT_MS,
		.flags = WDT_FLAG_RESET_SOC,
	};

	if (!boot_is_img_confirmed()) {
		LOG_WRN("Firmware %s runs on trial: confirm after BLE is up", APP_VERSION_STRING);
		k_work_init_delayable(&trial_timeout, trial_timeout_handler);
		k_work_schedule(&trial_timeout, K_SECONDS(OTA_TRIAL_S));
	}

	if (!device_is_ready(wdt)) {
		LOG_ERR("watchdog not ready");
		return;
	}
	wdt_channel = wdt_install_timeout(wdt, &cfg);
	if (wdt_channel < 0 || wdt_setup(wdt, WDT_OPT_PAUSE_HALTED_BY_DBG) < 0) {
		LOG_ERR("watchdog setup failed (%d)", wdt_channel);
		wdt_channel = -1;
	}
}

void ota_feed(void)
{
	if (wdt_channel >= 0) {
		wdt_feed(wdt, wdt_channel);
	}
}

void ota_ble_up(void)
{
	int err;

	if (boot_is_img_confirmed()) {
		return;
	}
	err = boot_write_img_confirmed();
	if (err) {
		LOG_ERR("Could not confirm firmware %s (%d)", APP_VERSION_STRING, err);
		return;
	}
	k_work_cancel_delayable(&trial_timeout);
	LOG_INF("Firmware %s confirmed (BLE up), it stays installed", APP_VERSION_STRING);
}
