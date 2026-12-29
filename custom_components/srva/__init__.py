"""SRVA Finland: wildlife traffic accidents near you, from Oma riista open data."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import SrvaConfigEntry, SrvaCoordinator, address_store
from .frontend import async_register_card

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.GEO_LOCATION, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: SrvaConfigEntry) -> bool:
    """Set up one monitored area."""
    await async_register_card(hass)
    coordinator = SrvaCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: SrvaConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SrvaConfigEntry) -> bool:
    """Unload a monitored area."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: SrvaConfigEntry) -> None:
    """Delete the address cache of a removed area."""
    await address_store(hass, entry.entry_id).async_remove()
