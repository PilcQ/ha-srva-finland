"""Shared fixtures: synthetic SRVA export objects shaped like the real ones."""

from __future__ import annotations

from typing import Any

import pytest

# Home Assistant test default home is 32.87336, -117.22743; the tests set a
# home in Finland instead. TM35FIN points near Helsinki city centre:
HOME_LAT = 60.16867
HOME_LON = 24.92746
HOME_N, HOME_E = 6672000, 385000


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in every test."""
    return


def make_accident(
    acc_id: int,
    when: str,
    *,
    north_m: float = 0,
    east_m: float = 0,
    species: int | None = 47629,
    event_type: str = "TRAFFIC_ACCIDENT",
    specimens: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """One object of the public export, offset in metres from the test home."""
    raw: dict[str, Any] = {
        "eventName": "ACCIDENT",
        "eventType": event_type,
        "geoLocation": {"latitude": HOME_N + north_m, "longitude": HOME_E + east_m},
        "id": acc_id,
        "pointOfTime": when,
        "rev": 1,
        "totalSpecimenAmount": 1,
    }
    if species is not None:
        raw["gameSpeciesCode"] = species
    if specimens:
        raw["specimens"] = specimens
    return raw
