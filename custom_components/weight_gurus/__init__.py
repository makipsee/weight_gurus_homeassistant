"""weight_gurus integration."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .api import ApiClientError, WeightGurusApiClient
from .const import DOMAIN, PLATFORMS
from .coordinator import WeightGurusConfigEntry, WeightGurusDataUpdateCoordinator
from .history import import_operations

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_IMPORT_HISTORY = "import_history"
ATTR_START_DATE = "start_date"
IMPORT_HISTORY_SCHEMA = vol.Schema({vol.Optional(ATTR_START_DATE): cv.date})


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register services."""

    async def _import_history(call: ServiceCall) -> ServiceResponse:
        entries = call.hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Weight Gurus is not set up")
        start = None
        if start_date := call.data.get(ATTR_START_DATE):
            start = dt_util.as_utc(dt_util.start_of_local_day(start_date))

        result: dict[str, int] = {}
        for entry in entries:
            try:
                operations = await entry.runtime_data.api.async_get_history()
            except ApiClientError as err:
                raise HomeAssistantError(f"Could not fetch history: {err}") from err
            result.update(import_operations(call.hass, entry.entry_id, operations, start))
        return {"hourly_points_imported": result}

    hass.services.async_register(
        DOMAIN,
        SERVICE_IMPORT_HISTORY,
        _import_history,
        schema=IMPORT_HISTORY_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WeightGurusConfigEntry) -> bool:
    """Set up the config entry."""
    api_client = WeightGurusApiClient(
        email=entry.data[CONF_EMAIL],
        password=entry.data[CONF_PASSWORD],
        session=async_get_clientsession(hass),
    )
    coordinator = WeightGurusDataUpdateCoordinator(hass, entry, api_client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WeightGurusConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
