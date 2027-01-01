"""Parsing and filtering of SRVA accidents."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
import math
from typing import Any

from .const import EVENT_TYPES, SPECIES
from .geo import distance_km, tm35fin_to_wgs84


@dataclass(frozen=True, slots=True)
class Accident:
    """One approved SRVA traffic or railway accident."""

    id: str
    time: datetime
    species_code: int | None
    event_type: str
    latitude: float
    longitude: float
    amount: int
    north: float = 0.0
    east: float = 0.0
    specimens: tuple[dict[str, str], ...] = field(default_factory=tuple)

    @property
    def species_key(self) -> str:
        info = SPECIES.get(self.species_code or 0)
        return info["key"] if info else "other"

    @property
    def event_key(self) -> str:
        info = EVENT_TYPES.get(self.event_type)
        return info["key"] if info else "other"

    def species_name(self, lang: str) -> str:
        info = SPECIES.get(self.species_code or 0)
        if not info:
            return {"fi": "Muu eläin", "sv": "Annat djur"}.get(lang, "Other animal")
        return info.get(lang, info["en"])

    def event_name(self, lang: str) -> str:
        info = EVENT_TYPES.get(self.event_type)
        if not info:
            return self.event_type.lower()
        return info.get(lang, info["en"])


def parse(raw: dict[str, Any]) -> Accident | None:
    """Turn one raw export object into an Accident, or None if it is unusable."""
    try:
        loc = raw["geoLocation"]
        lat, lon = tm35fin_to_wgs84(float(loc["latitude"]), float(loc["longitude"]))
        when = datetime.fromisoformat(raw["pointOfTime"])
        if when.tzinfo is None or not (math.isfinite(lat) and math.isfinite(lon)):
            return None
        code = raw.get("gameSpeciesCode")
        return Accident(
            id=str(raw["id"]),
            time=when,
            species_code=int(code) if code is not None else None,
            event_type=str(raw.get("eventType") or ""),
            latitude=round(lat, 6),
            longitude=round(lon, 6),
            amount=int(raw.get("totalSpecimenAmount") or 1),
            north=float(loc["latitude"]),
            east=float(loc["longitude"]),
            specimens=tuple(
                {k: str(v) for k, v in s.items() if k in ("age", "gender") and v}
                for s in raw.get("specimens") or []
            ),
        )
    except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
        return None


@dataclass(frozen=True, slots=True)
class Nearby:
    """An accident with its distance from the monitored point."""

    accident: Accident
    distance: float


def parse_year(rows: list[dict[str, Any]]) -> list[Accident]:
    """Every usable accident of a yearly export. Slow: run it in an executor job."""
    return [a for a in (parse(row) for row in rows) if a is not None]


def nearby(
    accidents: Iterable[Accident],
    latitude: float,
    longitude: float,
    radius_km: float,
    species: set[str],
    since: datetime,
) -> list[Nearby]:
    """Accidents within the radius and species filter since a moment, newest first."""
    found = []
    for acc in accidents:
        if acc.time < since or acc.species_key not in species:
            continue
        dist = distance_km(latitude, longitude, acc.latitude, acc.longitude)
        if dist <= radius_km:
            found.append(Nearby(acc, round(dist, 1)))
    found.sort(key=lambda n: n.accident.time, reverse=True)
    return found


def describe(item: Nearby, lang: str) -> str:
    """Short text such as 'Valkohäntäpeura (kolari) - 3,4 km' (with an en dash)."""
    dist = f"{item.distance:.1f}"
    if lang in ("fi", "sv"):
        dist = dist.replace(".", ",")
    acc = item.accident
    return f"{acc.species_name(lang)} ({acc.event_name(lang)}) – {dist} km"
