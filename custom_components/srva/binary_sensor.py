"""Binary sensors for the SRVA Finland integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SrvaConfigEntry
from .entity import SrvaEntity

# The coordinator fetches the data for every entity.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrvaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up SRVA binary sensors."""
    async_add_entities([SrvaElevatedRisk(entry.runtime_data, "elevated_risk")])


class SrvaElevatedRisk(SrvaEntity, BinarySensorEntity):
    """On at dusk or dawn when the area has had several accidents in the last 7 days."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.elevated_risk

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        return {
            "accidents_7d": data.count_7d,
            "threshold": self.coordinator.risk_threshold,
            "twilight": data.twilight,
            "sun_elevation": data.sun_elevation,
        }
