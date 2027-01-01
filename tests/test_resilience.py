"""A slow, silent or broken server must not hold up Home Assistant."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from freezegun import api as freezegun_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from custom_components.srva.const import (
    API_URL,
    CONF_MML_API_KEY,
    DOMAIN,
    EVENT_NEW_ACCIDENT,
    UPDATE_INTERVAL,
)
from custom_components.srva.geocode import MML_REVERSE_URL, parse_address
from custom_components.srva.model import parse

from .conftest import make_accident
from .test_init import ACCIDENTS, _setup, fast, frozen, mock_api, options  # noqa: F401

ADDRESS = {"features": [{"properties": {"label": "Jousikatu 2"}}]}


@pytest.fixture(autouse=True)
def short_waits(monkeypatch) -> None:
    monkeypatch.setattr("custom_components.srva.coordinator.SETUP_WAIT", 0.05)
    monkeypatch.setattr("custom_components.srva.coordinator.ADDRESS_WAIT", 0.05)


@pytest.fixture(autouse=True)
def real_loop_clock(hass, frozen, monkeypatch) -> None:  # noqa: F811
    """Frozen time also stops the event loop's clock, and then no timeout would ever end."""
    monkeypatch.setattr(hass.loop, "time", freezegun_api.real_monotonic)


def _hang(gate: asyncio.Event):
    """A server that does not answer before the gate opens."""

    async def side_effect(method, url, data):
        await gate.wait()

    return side_effect


async def _wait_for(condition) -> None:
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0.01)


async def test_silent_server_does_not_hold_up_setup(hass, frozen, aioclient_mock) -> None:  # noqa: F811
    """Two areas give up waiting soon, and the one shared download still gets used."""
    gate = asyncio.Event()
    _mock_hanging_export(aioclient_mock, gate)
    entries = [
        MockConfigEntry(domain=DOMAIN, title=n, options=options(), unique_id=n) for n in ("A", "B")
    ]
    started = freezegun_api.real_monotonic()
    for entry in entries:
        entry.add_to_hass(hass)
        async with asyncio.timeout(5):
            await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY
    assert freezegun_api.real_monotonic() - started < 3

    gate.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    for entry in entries:
        assert await hass.config_entries.async_reload(entry.entry_id)
        assert entry.state is ConfigEntryState.LOADED
    assert aioclient_mock.call_count == 1


def _mock_hanging_export(aioclient_mock, gate) -> None:
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

    async def answer(method, url, data):
        await gate.wait()
        return AiohttpClientMockResponse(method, url, json=ACCIDENTS)

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, params={"calendarYear": "2026"}, side_effect=answer)


async def test_slow_addresses_do_not_hold_up_setup(hass, frozen, aioclient_mock) -> None:  # noqa: F811
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

    gate = asyncio.Event()

    async def answer(method, url, data):
        await gate.wait()
        return AiohttpClientMockResponse(method, url, json=ADDRESS)

    mock_api(aioclient_mock, ACCIDENTS)
    aioclient_mock.get(MML_REVERSE_URL, side_effect=answer)
    entry = MockConfigEntry(domain=DOMAIN, title="Koti", options=options(**{CONF_MML_API_KEY: "k"}))
    entry.add_to_hass(hass)
    async with asyncio.timeout(5):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    latest = "sensor.koti_latest_accident"
    assert hass.states.get(latest).attributes["address"] is None

    # The addresses appear by themselves once the server answers.
    gate.set()
    await _wait_for(lambda: hass.states.get(latest).attributes["address"] == "Jousikatu 2")


async def test_new_accident_is_announced_without_a_slow_address(
    hass,
    frozen,  # noqa: F811
    aioclient_mock,
) -> None:
    mock_api(aioclient_mock, [])
    entry = await _setup(hass, **{CONF_MML_API_KEY: "k"})
    events = async_capture_events(hass, EVENT_NEW_ACCIDENT)
    gate = asyncio.Event()
    mock_api(aioclient_mock, ACCIDENTS[:1])
    aioclient_mock.get(MML_REVERSE_URL, side_effect=_hang(gate))
    frozen.tick(UPDATE_INTERVAL)
    async with asyncio.timeout(5):
        await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert len(events) == 1
    assert events[0].data["address"] is None
    assert hass.states.get("sensor.koti_accidents_7_days").state == "1"


async def test_last_years_file_is_reused_when_it_cannot_be_refreshed(
    hass,
    frozen,  # noqa: F811
    aioclient_mock,
) -> None:
    frozen.move_to(datetime(2027, 1, 1, 10, 0, tzinfo=dt_util.UTC))

    def mock(status: int) -> None:
        aioclient_mock.clear_requests()
        aioclient_mock.get(
            API_URL, params={"calendarYear": "2026"}, json=ACCIDENTS[:1], status=status
        )
        aioclient_mock.get(API_URL, params={"calendarYear": "2027"}, json=[])

    mock(200)
    entry = await _setup(hass)
    mock(503)
    frozen.tick(timedelta(hours=13))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 3  # 2027 once, 2026 twice
    assert hass.states.get("sensor.koti_accidents_30_days").state == "1"


def test_odd_rows_are_skipped() -> None:
    """One unusable row must not stop every update."""
    good = make_accident(1, "2026-12-16T08:00:00+02:00")
    assert parse(good) is not None
    assert parse({**good, "pointOfTime": "2026-12-16T08:00:00"}) is None  # no time zone
    assert parse({**good, "specimens": ["x"]}) is None
    assert parse({**good, "totalSpecimenAmount": float("inf")}) is None
    assert parse({**good, "geoLocation": {"latitude": float("nan"), "longitude": 1}}) is None


def test_odd_address_answers_are_ignored() -> None:
    assert parse_address({"features": [None, "x", {"properties": "x"}]}) is None
    assert parse_address({"features": "x"}) is None
    assert parse_address({"features": ["x", *ADDRESS["features"]]}) == "Jousikatu 2"
