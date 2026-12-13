"""weight_gurus coordinator."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ApiClientAuthenticationError,
    ApiClientError,
    WeightGurusApiClient,
)
from .const import DATA_COORDINATOR_UPDATE_INTERVAL, DOMAIN, LOGGER

type WeightGurusConfigEntry = ConfigEntry[WeightGurusDataUpdateCoordinator]


class WeightGurusDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """WeightGurus data update coordinator."""

    config_entry: WeightGurusConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: WeightGurusConfigEntry,
        api: WeightGurusApiClient,
    ) -> None:
        """Initialize the data update coordinator."""
        self.api = api
        super().__init__(
            hass,
            logger=LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=DATA_COORDINATOR_UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Update data via library."""
        try:
            return await self.api.async_get_data()
        except ApiClientAuthenticationError as err:
            raise ConfigEntryAuthFailed(err) from err
        except ApiClientError as err:
            raise UpdateFailed(err) from err
