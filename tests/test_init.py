"""Integration tests: config flow, setup, entities, events and options."""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.srva.const import (
    API_URL,
    CONF_MAP_DAYS,
    CONF_MML_API_KEY,
    CONF_RADIUS,
    CONF_RISK_THRESHOLD,
    CONF_SPECIES,
    DEFAULT_SPECIES,
    DOMAIN,
    EVENT_NEW_ACCIDENT,
    UPDATE_INTERVAL,
)
from custom_components.srva.diagnostics import async_get_config_entry_diagnostics

from .conftest import HOME_LAT, HOME_LON, make_accident

ACCIDENTS = [
    make_accident(
        1,
        "2026-12-16T08:00:00+02:00",
        north_m=3400,
        specimens=[{"age": "YOUNG", "gender": "FEMALE"}],
    ),
    make_accident(2, "2026-12-14T19:00:00+02:00", east_m=-5000, species=47503),
    make_accident(3, "2026-12-01T07:00:00+02:00", north_m=-8000, species=47507),
    make_accident(4, "2026-12-15T07:00:00+02:00", north_m=60000),  # outside radius
]


@pytest.fixture(autouse=True)
def fast(monkeypatch) -> None:
    monkeypatch.setattr("custom_components.srva.api.RETRY_DELAY", 0)
    monkeypatch.setattr("custom_components.srva.coordinator.GEOCODE_PAUSE", 0)


@pytest.fixture
def frozen(freezer: FrozenDateTimeFactory, hass: HomeAssistant) -> FrozenDateTimeFactory:
    # 15:30 in Helsinki: the sun is just below the horizon in December.
    freezer.move_to(datetime(2026, 12, 16, 13, 30, tzinfo=dt_util.UTC))
    hass.config.latitude = HOME_LAT
    hass.config.longitude = HOME_LON
    return freezer


def mock_api(aioclient_mock: AiohttpClientMocker, accidents: list[dict]) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, params={"calendarYear": "2026"}, json=accidents)


def options(**overrides) -> dict:
    return {
        CONF_LATITUDE: HOME_LAT,
        CONF_LONGITUDE: HOME_LON,
        CONF_RADIUS: 15.0,
        CONF_SPECIES: list(DEFAULT_SPECIES),
        CONF_MAP_DAYS: 7,
        CONF_RISK_THRESHOLD: 2,
        **overrides,
    }


async def _setup(hass: HomeAssistant, **overrides) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN, title="Koti", data={}, options=options(**overrides), unique_id="x"
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    # Addresses are looked up in the background.
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def test_config_flow(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    form = {
        CONF_NAME: "Mökki",
        CONF_LOCATION: {CONF_LATITUDE: HOME_LAT, CONF_LONGITUDE: HOME_LON, CONF_RADIUS: 0},
        CONF_SPECIES: ["moose"],
        CONF_MAP_DAYS: 7,
        CONF_RISK_THRESHOLD: 3,
    }
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_LOCATION: "invalid_radius"}

    form[CONF_LOCATION] = {CONF_LATITUDE: HOME_LAT, CONF_LONGITUDE: HOME_LON, CONF_RADIUS: 20000}
    form[CONF_SPECIES] = []
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["errors"] == {CONF_SPECIES: "no_species"}

    form[CONF_SPECIES] = ["moose"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Mökki"
    assert result["options"][CONF_RADIUS] == 20.0
    assert result["options"][CONF_SPECIES] == ["moose"]
    await hass.async_block_till_done()

    # The same place can't be added twice.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_entities(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    await _setup(hass)

    assert hass.states.get("sensor.koti_accidents_7_days").state == "2"
    week = hass.states.get("sensor.koti_accidents_7_days").attributes["accidents"]
    assert [a["id"] for a in week] == ["1", "2"]
    assert hass.states.get("sensor.koti_accidents_30_days").state == "3"
    # The card's map finds the area's zone by its centre, without a sensor pin.
    month = hass.states.get("sensor.koti_accidents_30_days").attributes
    assert month["area_latitude"] is not None
    assert month["area_longitude"] is not None
    assert "latitude" not in month

    latest = hass.states.get("sensor.koti_latest_accident")
    assert latest.state == "White-tailed deer (traffic) – 3.4 km"
    assert latest.attributes["species"] == "white_tailed_deer"
    assert latest.attributes["entity_picture"] == "/srva/icons/latest_white_tailed_deer.svg"
    assert latest.attributes["specimens"] == [{"age": "YOUNG", "gender": "FEMALE"}]
    assert hass.states.get("sensor.koti_latest_accident_distance").state == "3.4"
    assert hass.states.get("sensor.koti_latest_accident_time").state == (
        "2026-12-16T06:00:00+00:00"
    )

    risk = hass.states.get("binary_sensor.koti_elevated_accident_risk")
    assert risk.state == "on"
    assert risk.attributes["twilight"] is True
    assert risk.attributes["accidents_7d"] == 2

    pins = hass.states.async_all("geo_location")
    assert len(pins) == 2  # accident 3 is older than the 7 map days
    pin = next(p for p in pins if p.attributes["id"] == "2")
    assert pin.attributes["source"] == "srva"
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert pin.attributes["config_entry_id"] == entry.entry_id
    assert pin.attributes["species"] == "moose"
    assert pin.attributes["entity_picture"] == "/srva/icons/moose.svg"
    assert float(pin.state) == pytest.approx(5.0, abs=0.05)


async def test_finnish_text(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    hass.config.language = "fi"
    mock_api(aioclient_mock, ACCIDENTS)
    await _setup(hass)
    states = [s for s in hass.states.async_all("sensor") if "Valkohäntäpeura" in s.state]
    assert [s.state for s in states] == ["Valkohäntäpeura (kolari) – 3,4 km"]


async def test_update_events_and_pins(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock
) -> None:
    mock_api(aioclient_mock, ACCIDENTS[1:])
    await _setup(hass)
    events = async_capture_events(hass, EVENT_NEW_ACCIDENT)
    assert len(hass.states.async_all("geo_location")) == 1

    mock_api(aioclient_mock, ACCIDENTS)
    frozen.tick(UPDATE_INTERVAL + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert len(events) == 1
    assert events[0].data["id"] == "1"
    assert events[0].data["area"] == "Koti"
    assert events[0].data["description"] == "White-tailed deer (traffic) – 3.4 km"
    assert len(hass.states.async_all("geo_location")) == 2

    # Accidents that drop out of the window are removed from the map.
    mock_api(aioclient_mock, [])
    frozen.tick(UPDATE_INTERVAL + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.async_all("geo_location") == []
    assert hass.states.get("sensor.koti_latest_accident").state == "unknown"


async def test_no_risk_at_night_or_below_threshold(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock
) -> None:
    frozen.move_to(datetime(2026, 12, 16, 21, 0, tzinfo=dt_util.UTC))
    mock_api(aioclient_mock, ACCIDENTS)
    entry = await _setup(hass)
    risk = hass.states.get("binary_sensor.koti_elevated_accident_risk")
    assert risk.state == "off"
    assert risk.attributes["twilight"] is False

    frozen.move_to(datetime(2026, 12, 16, 13, 30, tzinfo=dt_util.UTC))
    hass.config_entries.async_update_entry(entry, options=options(**{CONF_RISK_THRESHOLD: 5}))
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.koti_elevated_accident_risk").state == "off"


async def test_options_flow(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_LOCATION: {CONF_LATITUDE: HOME_LAT, CONF_LONGITUDE: HOME_LON, CONF_RADIUS: 4000},
            CONF_SPECIES: ["white_tailed_deer"],
            CONF_MAP_DAYS: 30,
            CONF_RISK_THRESHOLD: 1,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_RADIUS] == 4.0
    assert hass.states.get("sensor.koti_accidents_30_days").state == "1"


async def test_api_down(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    aioclient_mock.get(API_URL, params={"calendarYear": "2026"}, status=503)
    entry = MockConfigEntry(domain=DOMAIN, title="Koti", data={}, options=options())
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.SETUP_RETRY


async def test_unload(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is config_entries.ConfigEntryState.NOT_LOADED


async def test_card_is_served_and_registered(
    hass: HomeAssistant, hass_client, frozen, aioclient_mock: AiohttpClientMocker
) -> None:
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    from custom_components.srva.frontend import CARD_URL, card_version

    class Urls(set):
        """Stands in for the frontend's URL manager (the frontend isn't loaded in tests)."""

    hass.data[DATA_EXTRA_MODULE_URL] = Urls()
    mock_api(aioclient_mock, ACCIDENTS)
    await _setup(hass)
    manifest = json.loads(
        (Path(__file__).parents[1] / "custom_components/srva/manifest.json").read_text()
    )
    assert card_version() == manifest["version"]
    assert f"{CARD_URL}?v={card_version()}" in hass.data[DATA_EXTRA_MODULE_URL]
    client = await hass_client()
    resp = await client.get(CARD_URL)
    assert resp.status == 200
    assert "srva-card" in await resp.text()
    resp = await client.get("/srva/icons/wild_boar.svg")
    assert resp.status == 200
    assert "<svg" in await resp.text()


async def test_addresses(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock
) -> None:
    from custom_components.srva.geocode import MML_REVERSE_URL

    mock_api(aioclient_mock, ACCIDENTS[1:])
    aioclient_mock.get(
        MML_REVERSE_URL,
        json={"features": [{"properties": {"katunimi": "Mäntsäläntie", "katunumero": "12"}}]},
    )
    await _setup(hass, **{CONF_MML_API_KEY: "secret"})
    latest = hass.states.get("sensor.koti_latest_accident")
    assert latest.attributes["address"] == "Mäntsäläntie 12"
    week = hass.states.get("sensor.koti_accidents_7_days").attributes["accidents"]
    assert week[0]["address"] == "Mäntsäläntie 12"
    calls = [c for c in aioclient_mock.mock_calls if str(c[1]).startswith(MML_REVERSE_URL)]
    assert len(calls) == 2  # accidents 2 and 3; 4 is outside the radius
    assert calls[0][1].query["api-key"] == "secret"
    assert calls[0][1].query["request-crs"] == "EPSG:3067"

    # A new accident gets its address before the event fires; known ones are cached.
    events = async_capture_events(hass, EVENT_NEW_ACCIDENT)
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, params={"calendarYear": "2026"}, json=ACCIDENTS)
    aioclient_mock.get(
        MML_REVERSE_URL,
        json={"features": [{"properties": {"label": "Tuusulanväylä 5, Helsinki"}}]},
    )
    frozen.tick(UPDATE_INTERVAL + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(aioclient_mock.mock_calls) == 2  # the export and one new address
    assert events[0].data["address"] == "Tuusulanväylä 5"


async def test_address_key_refused(
    hass: HomeAssistant, frozen, aioclient_mock, caplog: pytest.LogCaptureFixture
) -> None:
    from custom_components.srva.geocode import MML_REVERSE_URL

    mock_api(aioclient_mock, ACCIDENTS)
    aioclient_mock.get(MML_REVERSE_URL, status=401)
    await _setup(hass, **{CONF_MML_API_KEY: "wrong"})
    assert hass.states.get("sensor.koti_latest_accident").attributes["address"] is None
    assert "API key was refused" in caplog.text
    assert "wrong" not in caplog.text


async def test_no_key_no_lookups(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    await _setup(hass)
    assert aioclient_mock.call_count == 1
    assert hass.states.get("sensor.koti_latest_accident").attributes["address"] is None


async def test_two_areas_share_one_download(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock
) -> None:
    from custom_components.srva.geocode import MML_REVERSE_URL

    mock_api(aioclient_mock, ACCIDENTS)
    aioclient_mock.get(MML_REVERSE_URL, json={"features": []})
    await _setup(hass, **{CONF_MML_API_KEY: "secret"})

    # The second area offers the first area's API key and a new name.
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    schema = {str(k): k for k in result["data_schema"].schema}
    assert schema[CONF_MML_API_KEY].description == {"suggested_value": "secret"}

    cottage = MockConfigEntry(
        domain=DOMAIN,
        title="Mökki",
        data={},
        # 60 km north: only accident 4 is near the cottage.
        options=options(**{CONF_LATITUDE: HOME_LAT + 0.539, CONF_RADIUS: 10.0}),
        unique_id="y",
    )
    cottage.add_to_hass(hass)
    assert await hass.config_entries.async_setup(cottage.entry_id)
    await hass.async_block_till_done()

    exports = [c for c in aioclient_mock.mock_calls if str(c[1]).startswith(API_URL)]
    assert len(exports) == 1  # the cottage used the home area's fresh download
    assert hass.states.get("sensor.koti_accidents_30_days").state == "3"
    assert hass.states.get("sensor.mokki_accidents_30_days").state == "1"
    areas = {p.attributes["area"] for p in hass.states.async_all("geo_location")}
    assert areas == {"Koti", "Mökki"}


async def test_addresses_retry_old_cache(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock, hass_storage
) -> None:
    """Empty results saved by 0.5.3 and earlier are looked up again."""
    from custom_components.srva.geocode import MML_REVERSE_URL

    mock_api(aioclient_mock, ACCIDENTS[1:])
    aioclient_mock.get(
        MML_REVERSE_URL,
        json={"features": [{"properties": {"label": "Jousikatu 2 (Hyvinkää)", "distance": 60.2}}]},
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Koti",
        data={},
        options=options(**{CONF_MML_API_KEY: "k"}),
        unique_id="x",
        entry_id="e1",
    )
    hass_storage[f"{DOMAIN}.addresses.e1"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.addresses.e1",
        "data": {"addresses": {"2": "", "3": ""}},
    }
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.koti_latest_accident").attributes["address"] == "Jousikatu 2"


async def _setup_with_addresses(hass: HomeAssistant, aioclient_mock) -> MockConfigEntry:
    from custom_components.srva.geocode import MML_REVERSE_URL

    mock_api(aioclient_mock, ACCIDENTS)
    aioclient_mock.get(
        MML_REVERSE_URL,
        json={"features": [{"properties": {"label": "Jousikatu 2 (Hyvinkää)", "distance": 60.2}}]},
    )
    return await _setup(hass, **{CONF_MML_API_KEY: "k"})


async def test_removing_area_deletes_address_cache(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock, hass_storage
) -> None:
    entry = await _setup_with_addresses(hass, aioclient_mock)
    key = f"{DOMAIN}.addresses.{entry.entry_id}"
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert key in hass_storage

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_pending_save_does_not_restore_deleted_cache(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, aioclient_mock, hass_storage
) -> None:
    """The cache is saved with a delay; an area can be deleted before that."""
    entry = await _setup_with_addresses(hass, aioclient_mock)
    key = f"{DOMAIN}.addresses.{entry.entry_id}"
    assert key not in hass_storage  # still waiting to be saved

    await hass.config_entries.async_remove(entry.entry_id)
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert key not in hass_storage


def _form(lat: float, lon: float, **extra) -> dict:
    return {
        CONF_LOCATION: {CONF_LATITUDE: lat, CONF_LONGITUDE: lon, CONF_RADIUS: 15000},
        CONF_SPECIES: list(DEFAULT_SPECIES),
        CONF_MAP_DAYS: 7,
        CONF_RISK_THRESHOLD: 2,
        **extra,
    }


async def test_reconfigure_renames_and_moves(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    entry = await _setup(hass)
    entity_id = "sensor.koti_accidents_30_days"
    assert hass.states.get(entity_id).state == "3"

    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    bad = _form(61.5, 23.8, **{CONF_NAME: "Mökki", CONF_SPECIES: []})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], bad)
    assert result["errors"] == {CONF_SPECIES: "no_species"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _form(61.5, 23.8, **{CONF_NAME: "Mökki"})
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Mökki"
    assert entry.unique_id == "61.500,23.800"
    assert entry.state is config_entries.ConfigEntryState.LOADED
    assert hass.states.get(entity_id).state == "0"  # same entity, new place


async def test_reconfigure_unloaded_entry(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    aioclient_mock.get(API_URL, params={"calendarYear": "2026"}, status=503)
    entry = MockConfigEntry(domain=DOMAIN, title="Koti", data={}, options=options())
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    mock_api(aioclient_mock, ACCIDENTS)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _form(HOME_LAT, HOME_LON, **{CONF_NAME: "Koti"})
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.state is config_entries.ConfigEntryState.LOADED


async def test_two_areas_cannot_share_a_place(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, ACCIDENTS)
    entry = await _setup(hass)
    MockConfigEntry(domain=DOMAIN, unique_id="61.500,23.800", options=options()).add_to_hass(hass)

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _form(61.5, 23.8, **{CONF_NAME: "Koti"})
    )
    assert result["reason"] == "already_configured"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], _form(61.5, 23.8))
    assert result["errors"] == {CONF_LOCATION: "already_configured"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], _form(62.0, 24.0))
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.unique_id == "62.000,24.000"


async def test_api_key_can_be_cleared(hass: HomeAssistant, frozen, aioclient_mock) -> None:
    mock_api(aioclient_mock, [])
    entry = await _setup(hass, **{CONF_MML_API_KEY: "secret"})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    # The frontend leaves an emptied field out of the form.
    await hass.config_entries.options.async_configure(result["flow_id"], _form(HOME_LAT, HOME_LON))
    await hass.async_block_till_done()
    assert entry.options[CONF_MML_API_KEY] == ""


async def test_diagnostics_hide_location_and_key(
    hass: HomeAssistant, frozen, aioclient_mock
) -> None:
    mock_api(aioclient_mock, [])
    entry = await _setup(hass, **{CONF_MML_API_KEY: "secret"})
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry))
    assert "secret" not in text
    assert str(HOME_LAT) not in text


def test_translations_have_the_same_keys() -> None:
    """Every language has every text."""

    def keys(value, prefix=""):
        if not isinstance(value, dict):
            return {prefix}
        return {k for name, item in value.items() for k in keys(item, f"{prefix}.{name}")}

    folder = Path(__file__).parent.parent / "custom_components" / DOMAIN / "translations"
    texts = {p.stem: keys(json.loads(p.read_text(encoding="utf-8"))) for p in folder.glob("*.json")}
    assert len(texts) >= 2
    assert all(found == texts["en"] for found in texts.values())
