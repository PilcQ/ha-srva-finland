"""Map pins for SRVA accidents near a monitored area."""

from __future__ import annotations

from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import ATTRIBUTION, GEO_SOURCE
from .coordinator import SrvaConfigEntry, SrvaCoordinator, accident_attributes
from .frontend import icon_url
from .model import Nearby

# The coordinator fetches the data for every entity.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrvaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a geo_location entity per accident and remove those that age out."""
    coordinator = entry.runtime_data
    entities: dict[str, SrvaAccidentEvent] = {}

    @callback
    def _sync() -> None:
        current = {i.accident.id: i for i in coordinator.data.map_items}
        for acc_id in list(entities):
            if acc_id not in current:
                entity = entities.pop(acc_id)
                hass.async_create_task(entity.async_remove(force_remove=True))
        new = [
            SrvaAccidentEvent(coordinator, acc_id) for acc_id in current if acc_id not in entities
        ]
        for entity in new:
            entities[entity.accident_id] = entity
        if new:
            async_add_entities(new)

    _sync()
    entry.async_on_unload(coordinator.async_add_listener(_sync))


class SrvaAccidentEvent(CoordinatorEntity[SrvaCoordinator], GeolocationEvent):
    """One accident as a pin on the map.

    These entities come and go with the data, so they have no unique ID and
    don't fill the entity registry.
    """

    _attr_source = GEO_SOURCE
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_attribution = ATTRIBUTION
    _attr_icon = "mdi:paw"

    def __init__(self, coordinator: SrvaCoordinator, accident_id: str) -> None:
        super().__init__(coordinator)
        self.accident_id = accident_id
        self._item: Nearby | None = self._find()

    def _find(self) -> Nearby | None:
        for item in self.coordinator.data.map_items:
            if item.accident.id == self.accident_id:
                return item
        return None

    @callback
    def _handle_coordinator_update(self) -> None:
        item = self._find()
        if item is None:
            return  # The platform removes this entity.
        self._item = item
        super()._handle_coordinator_update()

    @property
    def name(self) -> str:
        if self._item is None:
            return self.accident_id
        lang = self.coordinator.language
        acc = self._item.accident
        local = dt_util.as_local(acc.time)
        return f"{acc.species_name(lang)} ({acc.event_name(lang)}) {local:%d.%m. %H:%M}"

    @property
    def entity_picture(self) -> str | None:
        """An animal picture instead of the name's first letters on the map."""
        if self._item is None:
            return None
        return icon_url(self._item.accident.species_key)

    @property
    def distance(self) -> float | None:
        return self._item.distance if self._item else None

    @property
    def latitude(self) -> float | None:
        return self._item.accident.latitude if self._item else None

    @property
    def longitude(self) -> float | None:
        return self._item.accident.longitude if self._item else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self._item is None:
            return {}
        attrs = accident_attributes(
            self._item, self.coordinator.language, self.coordinator.data.address(self._item)
        )
        attrs.pop("latitude")
        attrs.pop("longitude")
        attrs["area"] = self.coordinator.config_entry.title
        # Lets the dashboard card pick the pins of its own area.
        attrs["config_entry_id"] = self.coordinator.config_entry.entry_id
        return attrs
