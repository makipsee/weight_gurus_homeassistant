# weight_gurus_homeassistant

> **Maintained update.** This is a revival of [jcgoette/weight_gurus_homeassistant](https://github.com/jcgoette/weight_gurus_homeassistant) (archived March 2026), updated for current Home Assistant releases (2.2.2).

### Changes since 2.0.3

- Fixed sensor descriptions to use frozen dataclasses (required by current Home Assistant).
- Removed the dependency on the `async_timeout` package; uses `asyncio.timeout`.
- Uses `entry.runtime_data`, `ConfigFlowResult`, and passes `config_entry` to the coordinator.
- Removed the options flow (it only toggled the sensor platform and its dataclass broke on current Home Assistant). Existing entries are unaffected.
- Added re-authentication when the password changes, and proper error reporting (invalid credentials vs. cannot connect).
- API client no longer swallows errors or crashes on empty responses.
- Prevents adding the same account twice.
- New `weight_gurus.import_history` action: backfills past readings into long-term statistics (optional `start_date`). Statistics graphs only; the History panel can't be backfilled.
- API requests are serialized, and a rejected access token is retried once and no longer triggers a false "wrong password" prompt.
- Fixed sensors not reporting a state class (needed for long-term statistics; 2.1.0 and 2.2.x before 2.2.2 missed it, which caused "no longer has a state class" repairs).
- Requires Home Assistant 2025.11 or newer.


[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Imports: isort](https://img.shields.io/badge/%20imports-isort-%231674b1?style=flat&labelColor=ef8336)](https://pycqa.github.io/isort/)

This custom integration provides sensors for Weight Gurus API endpoints within [Home Assistant](https://github.com/home-assistant/core). Thanks to [@MarkWalters-pw](https://github.com/MarkWalters-pw) for the [heavy lifting of API documentation](https://gist.github.com/MarkWalters-pw/08ea0e8737e3e4d11f70427ef8fdc7df).

<!-- ha-marketplace:exclude-start -->
## Installation

Pick the option that matches your Home Assistant version.

### Home Assistant 2026.12 or newer (Marketplace)

HACS is now built into Home Assistant as the **Marketplace**.

1. Go to **Settings** → **Marketplace** (administrators only) and accept the warning the first time.
1. Select **Add from link** in the upper-right corner.
1. Enter `makipsee/weight_gurus_homeassistant` (or the full GitHub URL) and select **Add**.
1. Open the **Weight Gurus** page, select **Install**, then **Install** again to confirm.
1. Restart Home Assistant if prompted, then continue with [Configuration](#configuration).

### Older Home Assistant with HACS

1. Open **HACS** → **Integrations** → the three-dot menu (top right) → **Custom repositories**.
1. Enter `https://github.com/makipsee/weight_gurus_homeassistant`, choose category **Integration**, and select **Add**.
1. Find **Weight Gurus** in HACS, select **Download**, and restart Home Assistant.
1. Continue with [Configuration](#configuration).

Home Assistant 2026.12 migrates existing HACS installs and custom repositories to the Marketplace automatically.

### Manual

Copy the `custom_components/weight_gurus` folder from this repository into `config/custom_components/` (so you end up with `config/custom_components/weight_gurus/manifest.json`) and restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

1. Go to **Settings** → **Devices & services**.
1. Select **Add integration** and search for **Weight Gurus**.
1. Enter your Weight Gurus email and password and select **Submit**.

Sensors are created for weight, BMI, body fat, muscle mass, water, goal weight and initial weight (only for values your scale has actually reported). Data is refreshed every 5 minutes.

## Importing past readings

The sensors only show your latest reading. To backfill earlier measurements into Home Assistant's long-term statistics, run the `weight_gurus.import_history` action once:

1. Go to **Developer tools** → **Actions** and choose **Weight Gurus: Import history**.
1. Optionally set **Start date** to only import readings from that date on; leave it empty to import everything. In YAML mode:

   ```yaml
   action: weight_gurus.import_history
   data:
     start_date: "2026-07-19"
   ```

1. Select **Perform action**. The response lists how many hourly data points were imported per sensor.

Notes:

- Past readings appear in **statistics graph** cards and other long-term statistics views. Home Assistant does not allow backfilling the regular History panel.
- Readings taken within the same hour are averaged into one point (min/max are kept).
- The action only adds statistics; it does not change current sensor values. Running it again for the same period overwrites the same hours with the same values.

## Troubleshooting

- **Sensors unavailable:** check **Settings** → **System** → **Logs** and search for `weight_gurus`. A rejected login asks you to re-enter your password; other errors are retried automatically every 5 minutes.
- **"Add integration" doesn't list Weight Gurus:** confirm the folder is exactly `config/custom_components/weight_gurus/`, then restart and hard-refresh your browser.
