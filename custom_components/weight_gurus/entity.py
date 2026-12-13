"""weight_gurus entity."""

from __future__ import annotations

from homeassistant.const import CONF_EMAIL
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME, VERSION
from .coordinator import WeightGurusDataUpdateCoordinator


class WeightGurusEntity(CoordinatorEntity[WeightGurusDataUpdateCoordinator]):
    """WeightGurusEntity class."""

    @property
    def device_id(self) -> str:
        """Return the config entry id (used for unique ids)."""
        return self.coordinator.config_entry.entry_id

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device info."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.data.get(CONF_EMAIL))},
            name=NAME,
            model=VERSION,
            manufacturer=NAME,
        )
