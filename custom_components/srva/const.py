"""Constants for the SRVA Finland integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "srva"
NAME: Final = "SRVA Finland"

API_URL: Final = "https://oma.riista.fi/api/v1/anon/srva"
ATTRIBUTION: Final = "Data: Suomen riistakeskus, Oma riista (CC BY 4.0)"
FIRST_YEAR: Final = 2017

UPDATE_INTERVAL: Final = timedelta(minutes=20)
# Keep this many days of accidents in memory (longest sensor window).
HISTORY_DAYS: Final = 30

CONF_RADIUS: Final = "radius"
CONF_SPECIES: Final = "species"
CONF_MAP_DAYS: Final = "map_days"
CONF_RISK_THRESHOLD: Final = "risk_threshold"
CONF_MML_API_KEY: Final = "mml_api_key"

DEFAULT_RADIUS_KM: Final = 15.0
DEFAULT_MAP_DAYS: Final = 7
DEFAULT_RISK_THRESHOLD: Final = 2

# Sun elevation band (degrees) treated as dusk or dawn, when deer and moose
# accidents peak.
TWILIGHT_MIN_ELEVATION: Final = -12.0
TWILIGHT_MAX_ELEVATION: Final = 6.0

EVENT_NEW_ACCIDENT: Final = "srva_new_accident"
GEO_SOURCE: Final = "srva"

# Oma riista official species codes published in the public SRVA export.
SPECIES: Final[dict[int, dict[str, str]]] = {
    47503: {"key": "moose", "fi": "Hirvi", "sv": "Älg", "en": "Moose"},
    47629: {
        "key": "white_tailed_deer",
        "fi": "Valkohäntäpeura",
        "sv": "Vitsvanshjort",
        "en": "White-tailed deer",
    },
    47507: {"key": "roe_deer", "fi": "Metsäkauris", "sv": "Rådjur", "en": "Roe deer"},
    47484: {"key": "fallow_deer", "fi": "Kuusipeura", "sv": "Dovhjort", "en": "Fallow deer"},
    200556: {
        "key": "wild_forest_reindeer",
        "fi": "Metsäpeura",
        "sv": "Skogsren",
        "en": "Wild forest reindeer",
    },
    47926: {"key": "wild_boar", "fi": "Villisika", "sv": "Vildsvin", "en": "Wild boar"},
}
SPECIES_BY_KEY: Final = {v["key"]: code for code, v in SPECIES.items()}
DEFAULT_SPECIES: Final = list(SPECIES_BY_KEY)

EVENT_TYPES: Final[dict[str, dict[str, str]]] = {
    "TRAFFIC_ACCIDENT": {"key": "traffic", "fi": "kolari", "sv": "trafikolycka", "en": "traffic"},
    "RAILWAY_ACCIDENT": {
        "key": "railway",
        "fi": "junaonnettomuus",
        "sv": "tågolycka",
        "en": "railway",
    },
}
