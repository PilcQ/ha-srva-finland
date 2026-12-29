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
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import SrvaClient, SrvaError
from .const import (
    CONF_MAP_DAYS,
    CONF_MML_API_KEY,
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
from .geocode import GeocodeAuthError, GeocodeError, MmlGeocoder
from .model import Accident, Nearby, describe, nearby, parse_year

_LOGGER = logging.getLogger(__name__)

type SrvaConfigEntry = ConfigEntry[SrvaCoordinator]

# A previous year's file barely changes; refresh it at most this often.
PREVIOUS_YEAR_MAX_AGE = timedelta(hours=12)
# Addresses looked up inline per update; the first, larger batch runs in the background.
INLINE_GEOCODE_LIMIT = 20
GEOCODE_PAUSE = 0.3
STORAGE_VERSION = 1
# Bumped when address parsing changes, so empty results are looked up again.
ADDRESS_PARSER = 2


class SrvaFeed:
    """Country-wide accident list shared by every monitored area.

    One download serves all config entries, so more areas (see the roadmap)
    don't multiply the load on Oma riista.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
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
                parsed = await self._hass.async_add_executor_job(parse_year, raw)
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


def address_store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The saved addresses of one monitored area."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.addresses.{entry_id}")


@dataclass(slots=True)
class SrvaData:
    """Everything the entities of one monitored area need."""

    last_30d: list[Nearby] = field(default_factory=list)
    count_7d: int = 0
    map_items: list[Nearby] = field(default_factory=list)
    sun_elevation: float | None = None
    twilight: bool = False
    elevated_risk: bool = False
    addresses: dict[str, str] = field(default_factory=dict)

    def address(self, item: Nearby) -> str | None:
        return self.addresses.get(item.accident.id) or None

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
        key = str(entry.options.get(CONF_MML_API_KEY) or "").strip()
        self._geocoder = MmlGeocoder(async_get_clientsession(hass), key) if key else None
        self._store = address_store(hass, entry.entry_id)
        self._addresses: dict[str, str] | None = None
        self._geocode_task: asyncio.Task | None = None
        self._last: list[Nearby] = []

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

        await self._async_addresses(items)
        self._announce(items)
        self._last = items
        return SrvaData(
            last_30d=items,
            count_7d=count_7d,
            map_items=[i for i in items if i.accident.time >= map_since],
            sun_elevation=round(sun, 1),
            twilight=twilight,
            elevated_risk=twilight and count_7d >= self.risk_threshold,
            addresses=dict(self._addresses or {}),
        )

    # --- addresses -----------------------------------------------------------

    async def async_shutdown(self) -> None:
        """Save addresses now: a delayed save could bring back a deleted area's cache."""
        await super().async_shutdown()
        if self._geocode_task is not None:
            self._geocode_task.cancel()
        if self._addresses is not None:
            await self._store.async_save(self._stored_addresses())

    def _stored_addresses(self) -> dict[str, Any]:
        return {"parser": ADDRESS_PARSER, "addresses": dict(self._addresses or {})}

    async def _async_addresses(self, items: list[Nearby]) -> None:
        """Look up street addresses of new accidents, if an MML API key is set."""
        if self._geocoder is None:
            return
        if self._addresses is None:
            stored = await self._store.async_load() or {}
            self._addresses = {
                str(k): str(v)
                for k, v in stored.get("addresses", {}).items()
                # Before 0.5.4 every lookup was wrongly saved as "no address": retry them.
                if v or stored.get("parser") == ADDRESS_PARSER
            }
        current = {i.accident.id for i in items}
        for acc_id in list(self._addresses):
            if acc_id not in current:
                del self._addresses[acc_id]
        missing = [i for i in items if i.accident.id not in self._addresses]
        if not missing:
            return
        if len(missing) > INLINE_GEOCODE_LIMIT:
            if self._geocode_task is None or self._geocode_task.done():
                self._geocode_task = self.config_entry.async_create_background_task(
                    self.hass, self._async_geocode_background(missing), f"{DOMAIN} addresses"
                )
            return
        await self._async_geocode(missing)

    async def _async_geocode(self, items: list[Nearby]) -> bool:
        """Fill addresses; False if the lookups had to stop."""
        assert self._geocoder is not None and self._addresses is not None
        lang = self.language
        for index, item in enumerate(items):
            acc = item.accident
            try:
                address = await self._geocoder.async_address(acc.north, acc.east, lang)
            except GeocodeAuthError:
                _LOGGER.warning("The MML API key was refused; addresses are not shown")
                self._geocoder = None
                return False
            except GeocodeError as err:
                _LOGGER.debug("Address lookup failed, trying again later: %s", err)
                return False
            self._addresses[acc.id] = address or ""
            if index + 1 < len(items):
                await asyncio.sleep(GEOCODE_PAUSE)
        self._store.async_delay_save(self._stored_addresses, 10)
        return True

    async def _async_geocode_background(self, items: list[Nearby]) -> None:
        if await self._async_geocode(items) and self.data is not None:
            self.data.addresses = dict(self._addresses or {})
            self.async_update_listeners()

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
                        **accident_attributes(item, lang, self._address(item)),
                        "description": describe(item, lang),
                    },
                )
        self._seen = ids

    def _address(self, item: Nearby) -> str | None:
        return (self._addresses or {}).get(item.accident.id) or None


def accident_attributes(item: Nearby, lang: str, address: str | None = None) -> dict[str, Any]:
    """Attributes describing one accident, for entities and events."""
    acc = item.accident
    return {
        "address": address,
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
