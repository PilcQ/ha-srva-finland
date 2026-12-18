"""The blueprints load, notify when they should and stay quiet otherwise."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint.models import Blueprint
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict, substitute
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.srva.const import DOMAIN, EVENT_NEW_ACCIDENT, SPECIES_BY_KEY

ROOT = Path(__file__).parents[1]
FOLDER = ROOT / "blueprints/automation/srva"
FILES = sorted(FOLDER.glob("*.yaml"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_blueprint_is_valid_and_documented(path: Path) -> None:
    """Home Assistant accepts it, and the README has its import link."""
    blueprint = Blueprint(
        load_yaml_dict(path), expected_domain="automation", schema=AUTOMATION_BLUEPRINT_SCHEMA
    )
    url = blueprint.metadata["source_url"]
    assert url.endswith(str(path.relative_to(ROOT)))
    assert f"blueprint_url={quote(url, safe='')}" in (ROOT / "README.md").read_text()


async def start(hass: HomeAssistant, name: str, **inputs: Any) -> list:
    """Run the blueprint. An event with the same content replaces the phone."""
    raw = load_yaml_dict(FOLDER / name)
    defaults = {
        key: value["default"]
        for key, value in raw.pop("blueprint")["input"].items()
        if "default" in value
    }
    config = substitute(raw, {**defaults, "notify_device": "phone", **inputs})
    notify = config["actions"][-1]
    assert notify["device_id"] == "phone"
    config["actions"][-1] = {
        "event": "notified",
        "event_data": {"title": notify["title"], "message": notify["message"], **notify["data"]},
    }
    assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()
    assert len(hass.states.async_entity_ids("automation")) == 1
    return async_capture_events(hass, "notified")


def add_location(hass: HomeAssistant, title: str) -> tuple[str, str]:
    """A location as the integration creates it: (device id, config entry id)."""
    entry = MockConfigEntry(domain=DOMAIN, title=title)
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.entry_id)}, name=title
    )
    return device.id, entry.entry_id


def announce(hass: HomeAssistant, **data: Any) -> None:
    """A new accident in an area."""
    hass.bus.async_fire(
        EVENT_NEW_ACCIDENT,
        {
            "entry_id": "x",
            "id": 7,
            "species": "moose",
            "distance_km": 4.2,
            "description": "Hirvi (kolari) – 4,2 km",
            "address": "Hangonväylä 5",
            **data,
        },
    )


def test_species_match_the_integration() -> None:
    """Every species can be chosen."""
    raw = load_yaml_dict(FOLDER / "new_accident.yaml")
    options = raw["blueprint"]["input"]["species"]["selector"]["select"]["options"]
    assert {o["value"] for o in options} == set(SPECIES_BY_KEY)


async def test_new_accident(hass: HomeAssistant) -> None:
    """Distance limits by default, and the address is optional."""
    events = await start(hass, "new_accident.yaml")
    announce(hass, distance_km=10.1)
    announce(hass)
    announce(hass, address=None)
    await hass.async_block_till_done()
    assert [e.data["message"] for e in events] == [
        "Hirvi (kolari) – 4,2 km, Hangonväylä 5",
        "Hirvi (kolari) – 4,2 km",
    ]


async def test_area_and_species(hass: HomeAssistant) -> None:
    """Only the chosen area and species notify."""
    device, entry_id = add_location(hass, "Koti")
    events = await start(hass, "new_accident.yaml", locations=[device], species=["wild_boar"])
    announce(hass, species="wild_boar")
    announce(hass, entry_id=entry_id)
    await hass.async_block_till_done()
    assert events == []
    announce(hass, entry_id=entry_id, species="wild_boar")
    await hass.async_block_till_done()
    assert len(events) == 1


@pytest.mark.parametrize(
    ("state", "day", "expected"),
    [("2", 18, 1), ("1", 18, 0), ("unavailable", 18, 0), ("unknown", 18, 0), ("5", 19, 0)],
)
async def test_commute(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, state: str, day: int, expected: int
) -> None:
    """Weekday mornings when there are enough accidents. 18.12.2026 is a Friday."""
    await hass.config.async_set_time_zone("Europe/Helsinki")
    freezer.move_to(f"2026-12-{day}T06:44:00+02:00")
    sensor = "sensor.koti_accidents_7_days"
    accidents = [{"description": "Hirvi (kolari) – 4,2 km"}]
    hass.states.async_set(sensor, state, {"accidents": accidents})
    events = await start(hass, "commute_reminder.yaml", accidents_sensor=sensor)
    freezer.move_to(f"2026-12-{day}T06:45:01+02:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert [e.data["message"] for e in events] == [
        "Lähialueen riistaonnettomuudet viikon aikana: 2. Viimeisin: Hirvi (kolari) – 4,2 km."
    ] * expected
    # Removes the timer of the next morning.
    await hass.services.async_call("automation", "turn_off", {"entity_id": "all"}, blocking=True)
