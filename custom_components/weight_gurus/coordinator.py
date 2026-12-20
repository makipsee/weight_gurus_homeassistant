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
from .const import (
    DATA_COORDINATOR_UPDATE_INTERVAL,
    DOMAIN,
    LOGGER,
    TOLERATED_UPDATE_FAILURES,
)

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
        self._consecutive_failures = 0
        super().__init__(
            hass,
            logger=LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=DATA_COORDINATOR_UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Update data via library.

        Weigh-ins change rarely, so a short run of failed polls keeps the last
        good data (sensors stay available) instead of marking every sensor
        unavailable. Only after TOLERATED_UPDATE_FAILURES failures in a row is
        the update reported as failed. Bad credentials are never tolerated.
        """
        try:
            data = await self.api.async_get_data()
        except ApiClientAuthenticationError as err:
            raise ConfigEntryAuthFailed(err) from err
        except ApiClientError as err:
            self._consecutive_failures += 1
            if (
                self.data is not None
                and self._consecutive_failures <= TOLERATED_UPDATE_FAILURES
            ):
                LOGGER.debug(
                    "Update failed (%s of %s tolerated), keeping last data: %s",
                    self._consecutive_failures,
                    TOLERATED_UPDATE_FAILURES,
                    err,
                )
                return self.data
            raise UpdateFailed(err) from err
        self._consecutive_failures = 0
        return data
