"""Diagnostics for the SRVA Finland integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from .coordinator import SrvaConfigEntry

TO_REDACT = {CONF_LATITUDE, CONF_LONGITUDE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SrvaConfigEntry
) -> dict[str, Any]:
    """Return diagnostics without the monitored location."""
    data = entry.runtime_data.data
    return {
        "options": async_redact_data(dict(entry.options), TO_REDACT),
        "accidents_30d": len(data.last_30d),
        "accidents_7d": data.count_7d,
        "map_items": len(data.map_items),
        "twilight": data.twilight,
        "sun_elevation": data.sun_elevation,
        "elevated_risk": data.elevated_risk,
        "latest": {
            "time": data.latest.accident.time.isoformat(),
            "species": data.latest.accident.species_key,
            "distance_km": data.latest.distance,
        }
        if data.latest
        else None,
    }
