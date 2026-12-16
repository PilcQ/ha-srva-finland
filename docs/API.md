# Data source

**Endpoint:** `GET https://oma.riista.fi/api/v1/anon/srva?calendarYear=YYYY`

- Public, no authentication. JSON list of one calendar year (2026: about 13 000 items, 3.3 MB).
- Only **approved** SRVA events with `eventName` ACCIDENT and `eventType` TRAFFIC_ACCIDENT or RAILWAY_ACCIDENT, species moose (47503), white-tailed deer (47629), roe deer (47507), fallow deer (47484), wild forest reindeer (200556) and wild boar (47926). Years 2017 to the current one.
- The server caches each year for one minute. New accidents appear when the SRVA event is approved, usually within hours.
- Source: `SrvaExportApiResource` and `SrvaExportFeature` in [suomenriistakeskus/oma-riista-web](https://github.com/suomenriistakeskus/oma-riista-web).
- Licence: CC BY 4.0, Suomen riistakeskus.

## Fields

| Field | Example | Notes |
| --- | --- | --- |
| `id` | 153722 | |
| `rev` | 1 | |
| `pointOfTime` | `2026-12-16T10:50:44+02:00` | Finnish time |
| `eventName` | `ACCIDENT` | |
| `eventType` | `TRAFFIC_ACCIDENT` | or `RAILWAY_ACCIDENT` |
| `gameSpeciesCode` | 47629 | may be missing |
| `geoLocation` | `{"latitude": 6780798, "longitude": 278686}` | **ETRS-TM35FIN metres** (EPSG:3067): latitude is northing, longitude is easting |
| `totalSpecimenAmount` | 1 | |
| `specimens` | `[{"age": "ADULT", "gender": "FEMALE"}]` | optional |

## How the integration uses it

- Downloads the current year every 20 minutes (and the previous year, at most twice a day, while the 30-day window reaches into it).
- Converts coordinates to WGS84 with the JHS 154 inverse transverse Mercator series (`geo.py`), checked against pyproj.
- Filters by distance, species and time locally. One download is shared by all areas.
- `scripts/live_check.py` runs in CI weekly to catch changes in the export.
