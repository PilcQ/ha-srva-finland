"""Street addresses for accidents from the National Land Survey of Finland (MML).

Uses the open Geokoodauspalvelu v2 reverse search with the user's own free API
key. Road addresses are interpolated from the Topographic Database, so an
accident on a road gets that road's name and the nearest address number.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

MML_REVERSE_URL = "https://avoin-paikkatieto.maanmittauslaitos.fi/geocoding/v2/pelias/reverse"
TIMEOUT = aiohttp.ClientTimeout(total=20, sock_connect=10)
# Ignore an address further than this from the accident. MML gives Pelias
# "distance" in metres (verified live 2026-12-16), not kilometres.
MAX_DISTANCE_M = 500


class GeocodeAuthError(Exception):
    """The API key was refused."""


class GeocodeError(Exception):
    """The address could not be fetched."""


def _street(props: dict[str, Any]) -> str | None:
    """Road name and number from one feature's properties."""
    for name_key, number_key in (
        ("katunimi", "katunumero"),
        ("osoite.Osoite.katunimi", "osoite.Osoite.katunumero"),
    ):
        name = props.get(name_key)
        if isinstance(name, str) and name.strip():
            number = props.get(number_key)
            number = str(number).strip() if number not in (None, "") else ""
            return f"{name.strip()} {number}".strip()
    label = props.get("label")
    if isinstance(label, str) and label.strip():
        # "Jousikatu 1 (Hyvinkää)" or "Jousikatu 1, Hyvinkää" -> "Jousikatu 1"
        return label.split(",")[0].split(" (")[0].strip()
    return None


def parse_address(payload: Any) -> str | None:
    """The best street address in a Pelias FeatureCollection, or None."""
    if not isinstance(payload, dict):
        return None
    # MML answers with one feature per source; use the nearest one.
    best: tuple[float, str] | None = None
    features = payload.get("features")
    for feature in features if isinstance(features, list) else []:
        props = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(props, dict):
            continue
        distance = props.get("distance")
        distance = float(distance) if isinstance(distance, int | float) else 0.0
        if distance > MAX_DISTANCE_M:
            continue
        street = _street(props)
        if street and (best is None or distance < best[0]):
            best = (distance, street)
    return best[1] if best else None


class MmlGeocoder:
    """Reverse geocoding with an MML API key."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    async def async_address(self, north: float, east: float, lang: str) -> str | None:
        """Street address near an ETRS-TM35FIN point, or None if there is none."""
        params = {
            "point.lat": f"{north:.1f}",
            "point.lon": f"{east:.1f}",
            "request-crs": "EPSG:3067",
            "crs": "EPSG:3067",
            "sources": "interpolated-road-addresses,addresses",
            "size": "1",
            "lang": "swe" if lang == "sv" else "fin",
            "api-key": self._api_key,
        }
        try:
            async with self._session.get(MML_REVERSE_URL, params=params, timeout=TIMEOUT) as resp:
                if resp.status in (401, 403):
                    raise GeocodeAuthError(f"HTTP {resp.status}")
                if resp.status >= 400:
                    # Never log the URL: it contains the API key.
                    raise GeocodeError(f"HTTP {resp.status}")
                body = await resp.read()
                payload = await asyncio.to_thread(json.loads, body) if body.strip() else None
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise GeocodeError(type(err).__name__) from None
        address = parse_address(payload)
        if address is None:
            _LOGGER.debug("No street in the MML result")
        return address
