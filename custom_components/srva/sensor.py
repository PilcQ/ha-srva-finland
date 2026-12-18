"""Sensors for the SRVA Finland integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SrvaConfigEntry, SrvaCoordinator, SrvaData, accident_attributes
from .entity import SrvaEntity
from .frontend import icon_url
from .model import Nearby, describe

# The coordinator fetches the data for every entity.
PARALLEL_UPDATES = 0

LIST_LIMIT = 10


@dataclass(frozen=True, kw_only=True)
class SrvaSensorDescription(SensorEntityDescription):
    """Describes an SRVA sensor."""

    value_fn: Callable[[SrvaCoordinator, SrvaData], Any]
    attrs_fn: Callable[[SrvaCoordinator, SrvaData], dict[str, Any]] | None = None
    picture_fn: Callable[[SrvaData], str | None] | None = None


def _recent(c: SrvaCoordinator, d: SrvaData, items: list[Nearby]) -> dict[str, Any]:
    lang = c.language
    return {
        "radius_km": c.radius_km,
        # Centre of the monitored area, for the card's map. Not named
        # latitude/longitude so that map cards don't draw the sensor itself.
        "area_latitude": c.latitude,
        "area_longitude": c.longitude,
        "accidents": [
            {
                "description": describe(i, lang),
                **accident_attributes(i, lang, d.address(i)),
            }
            for i in items[:LIST_LIMIT]
        ],
    }


def _week(d: SrvaData) -> list[Nearby]:
    return d.last_30d[: d.count_7d]


def _latest_attrs(c: SrvaCoordinator, d: SrvaData) -> dict[str, Any]:
    return accident_attributes(d.latest, c.language, d.address(d.latest)) if d.latest else {}


SENSORS: tuple[SrvaSensorDescription, ...] = (
    SrvaSensorDescription(
        key="accidents_7d",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda c, d: d.count_7d,
        attrs_fn=lambda c, d: _recent(c, d, _week(d)),
    ),
    SrvaSensorDescription(
        key="accidents_30d",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda c, d: len(d.last_30d),
        attrs_fn=lambda c, d: _recent(c, d, d.last_30d),
    ),
    SrvaSensorDescription(
        key="latest_accident",
        value_fn=lambda c, d: describe(d.latest, c.language) if d.latest else None,
        attrs_fn=_latest_attrs,
        # On the map: the animal with a red ring and an exclamation mark.
        picture_fn=lambda d: (
            icon_url(f"latest_{d.latest.accident.species_key}") if d.latest else None
        ),
    ),
    SrvaSensorDescription(
        key="latest_accident_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda c, d: d.latest.accident.time if d.latest else None,
    ),
    SrvaSensorDescription(
        key="latest_accident_distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=1,
        value_fn=lambda c, d: d.latest.distance if d.latest else None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrvaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up SRVA sensors."""
    coordinator = entry.runtime_data
    async_add_entities(SrvaSensor(coordinator, desc) for desc in SENSORS)


class SrvaSensor(SrvaEntity, SensorEntity):
    """A sensor of one monitored area."""

    entity_description: SrvaSensorDescription

    def __init__(self, coordinator: SrvaCoordinator, description: SrvaSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator, self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator, self.coordinator.data)

    @property
    def entity_picture(self) -> str | None:
        if self.entity_description.picture_fn is None:
            return None
        return self.entity_description.picture_fn(self.coordinator.data)
