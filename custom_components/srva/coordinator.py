"""Data update coordinator for the SRVA Finland integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

from astral import Observer
from astral.sun import elevation
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import SrvaClient, SrvaError
from .const import (
    CONF_MAP_DAYS,
    CONF_RADIUS,
    CONF_RISK_THRESHOLD,
    CONF_SPECIES,
    DEFAULT_MAP_DAYS,
    DEFAULT_RADIUS_KM,
    DEFAULT_RISK_THRESHOLD,
    DEFAULT_SPECIES,
    DOMAIN,
    EVENT_NEW_ACCIDENT,
    FIRST_YEAR,
    HISTORY_DAYS,
    TWILIGHT_MAX_ELEVATION,
    TWILIGHT_MIN_ELEVATION,
    UPDATE_INTERVAL,
)
from .model import Accident, Nearby, describe, nearby, parse

_LOGGER = logging.getLogger(__name__)

type SrvaConfigEntry = ConfigEntry[SrvaCoordinator]

# A previous year's file barely changes; refresh it at most this often.
PREVIOUS_YEAR_MAX_AGE = timedelta(hours=12)


class SrvaFeed:
    """Country-wide accident list shared by every monitored area.

    One download serves all config entries, so more areas (see the roadmap)
    don't multiply the load on Oma riista.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._client = SrvaClient(async_get_clientsession(hass))
        self._lock = asyncio.Lock()
        self._years: dict[int, tuple[datetime, list[Accident]]] = {}

    async def async_accidents(self, now: datetime, max_age: timedelta) -> list[Accident]:
        """Accidents of the last HISTORY_DAYS days, downloading what is stale."""
        since = now - timedelta(days=HISTORY_DAYS)
        years = sorted({max(FIRST_YEAR, since.year), now.year})
        async with self._lock:
            for year in years:
                limit = max_age if year == now.year else PREVIOUS_YEAR_MAX_AGE
                cached = self._years.get(year)
                if cached and now - cached[0] < limit:
                    continue
                raw = await self._client.async_year(year)
                parsed = [a for a in (parse(r) for r in raw) if a is not None]
                self._years[year] = (now, parsed)
            for year in list(self._years):
                if year not in years:
                    del self._years[year]
            return [a for y in years for a in self._years[y][1] if a.time >= since]


def get_feed(hass: HomeAssistant) -> SrvaFeed:
    """The shared feed, created on first use."""
    domain_data: dict[str, Any] = hass.data.setdefault(DOMAIN, {})
    if "feed" not in domain_data:
        domain_data["feed"] = SrvaFeed(hass)
    return domain_data["feed"]


@dataclass(slots=True)
class SrvaData:
    """Everything the entities of one monitored area need."""

    last_30d: list[Nearby] = field(default_factory=list)
    count_7d: int = 0
    map_items: list[Nearby] = field(default_factory=list)
    sun_elevation: float | None = None
    twilight: bool = False
    elevated_risk: bool = False

    @property
    def latest(self) -> Nearby | None:
        return self.last_30d[0] if self.last_30d else None


class SrvaCoordinator(DataUpdateCoordinator[SrvaData]):
    """Filter the shared feed for one monitored area."""

    config_entry: SrvaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SrvaConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=UPDATE_INTERVAL,
        )
        self.feed = get_feed(hass)
        self._seen: set[str] | None = None

    # --- configuration -------------------------------------------------------

    @property
    def latitude(self) -> float:
        return float(self.config_entry.options[CONF_LATITUDE])

    @property
    def longitude(self) -> float:
        return float(self.config_entry.options[CONF_LONGITUDE])

    @property
    def radius_km(self) -> float:
        return float(self.config_entry.options.get(CONF_RADIUS, DEFAULT_RADIUS_KM))

    @property
    def species(self) -> set[str]:
        return set(self.config_entry.options.get(CONF_SPECIES, DEFAULT_SPECIES))

    @property
    def map_days(self) -> int:
        return int(self.config_entry.options.get(CONF_MAP_DAYS, DEFAULT_MAP_DAYS))

    @property
    def risk_threshold(self) -> int:
        return int(self.config_entry.options.get(CONF_RISK_THRESHOLD, DEFAULT_RISK_THRESHOLD))

    @property
    def language(self) -> str:
        lang = (self.hass.config.language or "en")[:2]
        return lang if lang in ("fi", "sv") else "en"

    # --- updates -------------------------------------------------------------

    async def _async_update_data(self) -> SrvaData:
        now = dt_util.now()
        try:
            accidents = await self.feed.async_accidents(now, UPDATE_INTERVAL - timedelta(minutes=1))
        except SrvaError as err:
            raise UpdateFailed(f"Oma riista SRVA export unavailable: {err}") from err

        items = nearby(
            accidents,
            self.latitude,
            self.longitude,
            self.radius_km,
            self.species,
            now - timedelta(days=HISTORY_DAYS),
        )
        week_ago = now - timedelta(days=7)
        map_since = now - timedelta(days=self.map_days)
        count_7d = sum(1 for i in items if i.accident.time >= week_ago)
        sun = elevation(Observer(self.latitude, self.longitude), dt_util.utcnow())
        twilight = TWILIGHT_MIN_ELEVATION <= sun <= TWILIGHT_MAX_ELEVATION

        self._announce(items)
        return SrvaData(
            last_30d=items,
            count_7d=count_7d,
            map_items=[i for i in items if i.accident.time >= map_since],
            sun_elevation=round(sun, 1),
            twilight=twilight,
            elevated_risk=twilight and count_7d >= self.risk_threshold,
        )

    def _announce(self, items: list[Nearby]) -> None:
        """Fire an event for each accident that is new since the last update."""
        ids = {i.accident.id for i in items}
        if self._seen is not None:
            lang = self.language
            for item in sorted(items, key=lambda i: i.accident.time):
                if item.accident.id in self._seen:
                    continue
                self.hass.bus.async_fire(
                    EVENT_NEW_ACCIDENT,
                    {
                        "entry_id": self.config_entry.entry_id,
                        "area": self.config_entry.title,
                        **accident_attributes(item, lang),
                        "description": describe(item, lang),
                    },
                )
        self._seen = ids


def accident_attributes(item: Nearby, lang: str) -> dict[str, Any]:
    """Attributes describing one accident, for entities and events."""
    acc = item.accident
    return {
        "id": acc.id,
        "time": acc.time.isoformat(),
        "species": acc.species_key,
        "species_name": acc.species_name(lang),
        "event_type": acc.event_key,
        "event_name": acc.event_name(lang),
        "amount": acc.amount,
        "distance_km": item.distance,
        "latitude": acc.latitude,
        "longitude": acc.longitude,
        "specimens": [dict(s) for s in acc.specimens],
    }
