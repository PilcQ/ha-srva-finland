"""Unit tests for coordinate conversion and accident filtering."""

from __future__ import annotations

from datetime import datetime

import pytest

from custom_components.srva.geo import distance_km, tm35fin_to_wgs84
from custom_components.srva.model import Nearby, describe, nearby, parse

from .conftest import HOME_LAT, HOME_LON, make_accident


@pytest.mark.parametrize(
    ("north", "east", "lat", "lon"),
    [
        # Reference values from pyproj (EPSG:3067 -> EPSG:4326).
        (6672000, 385000, 60.168665999849, 24.927457713312),
        (6780798, 278686, 61.099320447316, 22.893399964648),
        (7760000, 500000, 69.947334201765, 27.0),
        (7700000, 740000, 69.302100125092, 33.093074987106),
    ],
)
def test_tm35fin_to_wgs84(north: float, east: float, lat: float, lon: float) -> None:
    got_lat, got_lon = tm35fin_to_wgs84(north, east)
    assert got_lat == pytest.approx(lat, abs=1e-8)
    assert got_lon == pytest.approx(lon, abs=1e-8)


def test_distance() -> None:
    # Helsinki - Tampere is about 160 km.
    assert distance_km(60.1699, 24.9384, 61.4978, 23.7610) == pytest.approx(160, abs=3)


def test_parse_and_describe() -> None:
    acc = parse(
        make_accident(
            7,
            "2026-12-16T10:50:44+02:00",
            north_m=3400,
            specimens=[{"age": "ADULT", "gender": "FEMALE"}],
        )
    )
    assert acc is not None
    assert acc.species_key == "white_tailed_deer"
    assert acc.event_key == "traffic"
    assert acc.specimens == ({"age": "ADULT", "gender": "FEMALE"},)
    item = Nearby(acc, 3.4)
    assert describe(item, "fi") == "Valkohäntäpeura (kolari) – 3,4 km"
    assert describe(item, "en") == "White-tailed deer (traffic) – 3.4 km"


def test_parse_rejects_broken() -> None:
    assert parse({"id": 1}) is None
    assert parse({**make_accident(1, "2026-12-16T10:00:00+02:00"), "pointOfTime": "x"}) is None


def test_parse_unknown_species() -> None:
    acc = parse(make_accident(1, "2026-12-16T10:00:00+02:00", species=None))
    assert acc is not None
    assert acc.species_key == "other"
    assert acc.species_name("fi") == "Muu eläin"


def test_nearby_filters_radius_species_and_time() -> None:
    raw = [
        make_accident(1, "2026-12-16T08:00:00+02:00", north_m=2000),
        make_accident(2, "2026-12-15T08:00:00+02:00", east_m=-5000, species=47503),
        make_accident(3, "2026-12-14T08:00:00+02:00", north_m=40000),  # too far
        make_accident(4, "2026-12-13T08:00:00+02:00", species=47926),  # filtered out
        make_accident(5, "2026-10-01T08:00:00+02:00"),  # too old
    ]
    accidents = [a for a in map(parse, raw) if a]
    found = nearby(
        accidents,
        HOME_LAT,
        HOME_LON,
        15,
        {"white_tailed_deer", "moose"},
        datetime.fromisoformat("2026-11-16T12:00:00+02:00"),
    )
    assert [n.accident.id for n in found] == ["1", "2"]
    assert found[0].distance == pytest.approx(2.0, abs=0.05)
    assert found[1].distance == pytest.approx(5.0, abs=0.05)


def test_parse_address() -> None:
    from custom_components.srva.geocode import parse_address

    road = {"features": [{"properties": {"katunimi": "Mäntsäläntie", "katunumero": "12"}}]}
    assert parse_address(road) == "Mäntsäläntie 12"
    building = {
        "features": [
            {
                "properties": {
                    "osoite.Osoite.katunimi": "Laivurinkatu",
                    "osoite.Osoite.katunumero": 3,
                }
            }
        ]
    }
    assert parse_address(building) == "Laivurinkatu 3"
    label = {"features": [{"properties": {"label": "Vanha Porvoontie 7, Kerava"}}]}
    assert parse_address(label) == "Vanha Porvoontie 7"
    no_number = {"features": [{"properties": {"katunimi": "Metsätie"}}]}
    assert parse_address(no_number) == "Metsätie"
    far = {"features": [{"properties": {"katunimi": "Kaukotie", "distance": 732.0}}]}
    assert parse_address(far) is None


def test_parse_address_live_mml_shape() -> None:
    """Real MML answer (2026-12-16): one feature per source, distance in metres."""
    from custom_components.srva.geocode import parse_address

    payload = {
        "features": [
            {
                "properties": {
                    "source": "interpolated-road-addresses",
                    "distance": 132.6,
                    "label": "Jousikatu 1 (Hyvinkää)",
                    "osoite.Osoite.katunimi": "Jousikatu",
                    "osoite.Osoite.katunumero": "1",
                }
            },
            {
                "properties": {
                    "source": "addresses",
                    "distance": 60.2,
                    "label": "Jousikatu 2 (Hyvinkää)",
                    "osoite.Osoite.katunimi": "Jousikatu",
                    "osoite.Osoite.katunumero": "2",
                }
            },
        ]
    }
    assert parse_address(payload) == "Jousikatu 2"
    assert parse_address({"features": []}) is None
    assert parse_address(None) is None
