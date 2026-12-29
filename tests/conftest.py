"""Shared fixtures: synthetic SRVA export objects shaped like the real ones."""

from __future__ import annotations

import asyncio
import functools
import importlib
from typing import Any

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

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


# Slow parsing that must run in an executor thread, never in Home Assistant's event loop.
# Add every new parser here as "module used from.function".
PARSERS = [
    "custom_components.srva.coordinator.parse_year",
]


def _only_outside_event_loop(func, name):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return func(*args, **kwargs)
        raise AssertionError(f"{name} ran in the event loop; use an executor job")

    return wrapper


@pytest.fixture(autouse=True)
def no_parsing_in_event_loop(monkeypatch):
    """Fail every test in which a parser blocks the event loop."""
    for name in PARSERS:
        module, _, attribute = name.rpartition(".")
        owner = importlib.import_module(module)
        guarded = _only_outside_event_loop(getattr(owner, attribute), name)
        monkeypatch.setattr(owner, attribute, guarded)


@pytest.fixture(autouse=True)
def no_response_decoding_in_event_loop(monkeypatch):
    """Fail every test that decodes a response with response.text() or response.json().

    Both run in the event loop: read the bytes and decode them in an executor job.
    """

    async def fail(*args, **kwargs):
        raise AssertionError("response decoded in the event loop; use response.read()")

    monkeypatch.setattr(AiohttpClientMockResponse, "text", fail)
    monkeypatch.setattr(AiohttpClientMockResponse, "json", fail)
