# SRVA Finland for Home Assistant

[![Validate](https://github.com/PilcQ/ha-srva-finland/actions/workflows/validate.yml/badge.svg)](https://github.com/PilcQ/ha-srva-finland/actions/workflows/validate.yml)
[![Tests](https://github.com/PilcQ/ha-srva-finland/actions/workflows/tests.yml/badge.svg)](https://github.com/PilcQ/ha-srva-finland/actions/workflows/tests.yml)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=PilcQ&repository=ha-srva-finland&category=integration)
[![Release](https://img.shields.io/github/v/release/PilcQ/ha-srva-finland)](https://github.com/PilcQ/ha-srva-finland/releases)
[![License](https://img.shields.io/github/license/PilcQ/ha-srva-finland)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.3%2B-41BDF5?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Installations](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=installations&query=%24.srva.total&url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json)](https://analytics.home-assistant.io/)
[![Last commit](https://img.shields.io/github/last-commit/PilcQ/ha-srva-finland)](https://github.com/PilcQ/ha-srva-finland/commits/main)
[![Issues](https://img.shields.io/github/issues/PilcQ/ha-srva-finland)](https://github.com/PilcQ/ha-srva-finland/issues)
[![Stars](https://img.shields.io/github/stars/PilcQ/ha-srva-finland?style=flat)](https://github.com/PilcQ/ha-srva-finland/stargazers)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-pilcq-FFDD00?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/pilcq)

Know where moose, deer and wild boar have been hit on the roads and railways near you. Every wildlife accident that the Finnish game management (SRVA) records in Oma riista appears as a pin on your Home Assistant map, with counts for the last 7 and 30 days, the latest accident and an **elevated-risk** warning for dusk and dawn. Data comes from the Finnish Wildlife Agency's [open SRVA data](https://riista.fi/riistakeskus/selosteet-kayttoehdot-ja-avoimuus/avoin-data/), usually within an hour or two of the accident. No API key needed.

<p align="center"><img src="https://raw.githubusercontent.com/PilcQ/ha-srva-finland/main/images/card.png" alt="SRVA dashboard card with a map of the latest wildlife accidents" width="420"></p>
<p align="center"><sub>Example area with made-up accidents. Map © OpenStreetMap contributors.</sub></p>

> 🇫🇮 **Suomeksi:** Näe, missä lähelläsi on sattunut hirvi-, peura- ja villisikakolareita. Jokainen Oma riistaan kirjattu SRVA-riistaonnettomuus näkyy nastana Home Assistantin kartalla, ja lisäksi saat 7 ja 30 vuorokauden määrät, viimeisimmän onnettomuuden sekä kohonneen riskin varoituksen hämärän aikaan. Tiedot tulevat Suomen riistakeskuksen avoimesta datasta, eikä API-avainta tarvita. Käyttöliittymä on suomeksi, ruotsiksi ja englanniksi.

> 🌐 **Suomeksi, kuvien kanssa:** [mitä integraatio tekee ja miten saat sen käyttöön](https://www.kulppalabs.fi/home-assistant/srva-finland/) · *Introduction in Finnish at Kulppa Labs*

## Features

- **Map pins** (`geo_location`) for each accident in your area, shown on the Map card as an animal picture of the species, with type, time and distance.
- **Counts** for the last 7 and 30 days, with a list of the latest accidents as attributes.
- **Latest accident**, for example *Valkohäntäpeura (kolari) – 3,4 km*, with its time and distance as separate sensors.
- **Elevated accident risk** binary sensor: on at dusk and dawn when the area has had at least N accidents in the last 7 days.
- **`srva_new_accident` event** for every new accident in your area, for instant notifications.
- **Several areas**, for example *Koti* and *Mökki*, each with its own radius, species and sensors.
- **Your choice of area and species:** centre (defaults to your home), radius 1–100 km, and any of moose, white-tailed deer, roe deer, fallow deer, wild forest reindeer and wild boar.
- **Street address** (road and number) of each accident, from the National Land Survey of Finland, with your own free API key (optional).
- **Dashboard card included:** risk status, counts, the latest accident and a list of recent ones. It installs and registers itself together with the integration.
- **Languages:** Finnish, Swedish and English.

## Installation

### Marketplace (recommended)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=PilcQ&repository=ha-srva-finland&category=integration)

1. Click the button above, or open **Settings → Marketplace** and search for **SRVA Finland**.
2. Install it and restart Home Assistant.

### Manual

Copy `custom_components/srva` into your Home Assistant `config/custom_components` folder and restart.

## Configuration

[![Add the integration to your Home Assistant.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=srva)

1. Go to **Settings → Devices & services → Add integration → SRVA Finland**.
2. Name the area (for example *Koti*), move the pin and drag the circle to set the radius (default 15 km).
3. Pick the species, how many days of accidents to show on the map (default 7) and the elevated-risk threshold (default 2 accidents in 7 days).
4. Optional: paste a **National Land Survey of Finland (Maanmittauslaitos) API key** to show the road and number of each accident, for example *Hirvi (kolari) · Mäntsäläntie 12*. The key is free: see the [API key instructions](https://www.maanmittauslaitos.fi/en/rajapinnat/api-avaimen-ohje). Each address is looked up once and kept, so only a few lookups a day are made.

Change these later under **Configure**. To rename an area, choose **Reconfigure** from its menu (⋮). Entity IDs and history stay the same.

**Several areas:** follow home and cottage by adding the integration again with **Add entry**. Each area gets its own device, sensors, map pins and card, and the API key of the first area is offered automatically. One download serves every area.

## Entities

Per area (entity ids start with the area name, for example `sensor.mokki_accidents_7_days`):

| Entity | State | Main attributes |
| --- | --- | --- |
| Accidents (7 days) | count | `radius_km`, `accidents` (latest 10) |
| Accidents (30 days) | count | `radius_km`, `accidents` (latest 10) |
| Latest accident | *Hirvi (kolari) – 4,2 km* | `time`, `species`, `event_type`, `amount`, `distance_km`, `address`, `specimens` |
| Latest accident time | timestamp | |
| Latest accident distance | km | |
| Elevated accident risk | on / off | `accidents_7d`, `threshold`, `twilight`, `sun_elevation` |
| Map pins (`geo_location.*`) | distance in km | `species`, `event_type`, `time`, `amount`, `address`, `area` |

**Elevated risk:** "dusk or dawn" means the sun is between 12° below and 6° above the horizon at the area's centre, when moose and deer accidents peak. In southern Finland in December that covers most of the short day.

Data is checked every 20 minutes. One download serves every area.

## Dashboard card

The **SRVA card comes bundled with the integration** and is registered in your dashboards automatically. No separate install and no resource to add. Search the card picker for **SRVA**, or use:

```yaml
type: custom:srva-card
device_id: <the area's device>   # optional, defaults to the first area; add one card per area
title: Koti                       # optional
show_list: true                   # optional, recent accidents list
list_count: 5                     # optional, 1–10
show_address: true                # optional, hide addresses with false
show_map: true                    # optional, hide the map with false
show_persons: false               # optional, true shows the people of Home Assistant on the map
persons:                          # optional, only these people; without it everyone
  - person.example
map_aspect_ratio: "16:9"          # optional, the map's shape: 16:9, 4:3, 1:1 or 2:1
map_theme: auto                   # optional, auto, light or dark map
map_zoom: 11                      # optional, 5–17; by default the radius fits
tile_url: https://example.com/{z}/{x}/{y}.png   # optional, your own raster tile server
map_app: auto                     # optional, auto, apple, google or osm for "Open in maps"
touch_pan: one_finger             # optional, moving the map on a phone: one_finger, or two_fingers so that one finger scrolls the page
```

The card has an **OpenStreetMap map** at the top with the same animal pins as on the Home Assistant map: the latest accident with a red ring, the others in their species colours, the centre of the area as a home icon and the radius as a dashed circle. Tap a pin for the species, time, distance and address, and **Details** for the rest. On a phone, **one finger** moves the map and two fingers zoom it. The page does not scroll when you swipe on the map, so scroll it from beside the map or from another card. If you would rather scroll the page over the map, set **Moving the map on a phone** to *Two fingers* in the card editor (`touch_pan: two_fingers`): then two fingers move and zoom the map and one finger scrolls the page. The **full screen** button opens the map over the whole screen, where one finger always moves it. With a mouse, drag to move and use **+ / −** (or double-click, or Ctrl + mouse wheel) to zoom. The target button goes back to the area. **Open in maps** in a pin's window opens the spot in Apple Maps on iPhone and iPad, Google Maps on Android and OpenStreetMap elsewhere (`map_app: apple`, `google` or `osm` picks one). Tapping a row of the recent list shows that accident on the map. A dark theme gets a dark map. Which accidents show on it follows the area's *Days shown on the map* setting.

**People on the map:** turn on **Show people on the map** in the card editor (`show_persons: true`) to see where the people in *Settings → People* are, with their picture or initials. It is off by default. Choose **People to show** (`persons`) to show only some of them. People in the same place are shown side by side. Tap a person for their zone, **Open in maps** and **Details**. A person shows only if Home Assistant knows their location, for example from the Companion app or a router at home, and a person outside the visible map appears when you zoom out or move the map. Everyone who can open the dashboard sees the locations. The locations are not sent anywhere, but the map tiles for the area you look at are fetched from OpenStreetMap.

The map tiles come from OpenStreetMap, so the browser showing the dashboard needs internet access. The card sends only your Home Assistant address (no page path) with the tile requests, as the [OpenStreetMap tile usage policy](https://operations.osmfoundation.org/policies/tiles/) requires.

The chip in the corner is red (*Elevated risk*) or green (*Normal*). Each species has its own animal picture with a coloured ring, the same as on the map. Tap any number, the latest accident or the list to open the entity's details. If your browser shows an old card after an update, reload the page.

## Map

<p align="center"><img src="https://raw.githubusercontent.com/PilcQ/ha-srva-finland/main/images/map.png" alt="Wildlife accidents as animal pins on the Home Assistant map" width="703"></p>
<p align="center"><sub>Example pins with made-up accidents. Map © OpenStreetMap contributors.</sub></p>

Each accident is a pin with an animal picture of the species (moose, deer, roe deer, wild boar…) and a coloured ring, so you see at a glance what has been hit and where. The **latest accident** sensor shows on the map with a red ring and an exclamation mark. Tap a pin for the species, time, distance and address. Add the pins to a dashboard with the built-in Map card:

```yaml
type: map
geo_location_sources:
  - srva
hours_to_show: 168
```

## Automation examples

Both examples are also **blueprints**: press the import button, choose **Create automation**, pick your phone and save. No YAML needed.

| Blueprint | What it does | Import |
| --- | --- | --- |
| [Wildlife accident nearby](blueprints/automation/srva/new_accident.yaml) | Notifies about a new accident. Limit it by area, distance and species. | [![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-srva-finland%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsrva%2Fnew_accident.yaml) |
| [Reminder before driving](blueprints/automation/srva/commute_reminder.yaml) | Reminds you at a chosen time if there have been enough accidents nearby during the week. | [![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-srva-finland%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fsrva%2Fcommute_reminder.yaml) |

Nothing is sent for accidents that were published while Home Assistant was off. If you prefer to write your own, start from these.

Notify when a moose or deer is hit near home:

```yaml
alias: Wildlife accident nearby
triggers:
  - trigger: event
    event_type: srva_new_accident
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.distance_km <= 10 }}"
actions:
  - action: notify.mobile_app_phone
    data:
      title: Riistakolari lähellä
      message: "{{ trigger.event.data.description }}"
```

Morning reminder before the commute when the risk is up:

```yaml
alias: Drive carefully this morning
triggers:
  - trigger: time
    at: "06:45:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.koti_accidents_7_days
    above: 1
actions:
  - action: notify.mobile_app_phone
    data:
      message: >
        {{ states('sensor.koti_accidents_7_days') }} wildlife accidents near home in the last week.
        Latest: {{ states('sensor.koti_latest_accident') }}.
```

Event data: `srva_new_accident` has `entry_id`, `area`, `address`, `id`, `time`, `species`, `species_name`, `event_type`, `event_name`, `amount`, `distance_km`, `latitude`, `longitude`, `specimens`, `description`.

## What the data covers

The public export contains **approved traffic and railway accidents** of moose, white-tailed deer, roe deer, fallow deer, wild forest reindeer and wild boar since 2017. Large carnivores (bear, wolf, lynx, wolverine), chasing animals away from homes and injured animals are not in the public data. See [docs/API.md](docs/API.md) for details.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| Counts are 0 | There may be no accidents in the area. Try a larger radius under **Configure** and check that your species are selected. |
| An accident is missing | Only approved accidents are in the open data, usually within an hour or two. Injured animals and large carnivores are not included. |
| An area shows *Retrying setup* | Oma riista did not answer in 10 seconds. The download goes on in the background and Home Assistant tries again by itself. |
| Addresses are missing | Check the API key under **Configure**. If the key is refused, the log says so. |
| Setup keeps retrying | Oma riista did not answer. Home Assistant tries again by itself. |
| The card's map is grey | The browser can't reach tile.openstreetmap.org. Check its internet access, or set `tile_url` to your own tile server. |
| The card is missing or old | Restart Home Assistant and reload the page. In the mobile app, reset the frontend cache in the app's debugging settings. |

When you [report a problem](https://github.com/PilcQ/ha-srva-finland/issues), attach the diagnostics file: **Settings → Devices & services → SRVA Finland → ⋮ → Download diagnostics**. Your location and API key are removed from it.

## Removal

1. Remove the SRVA cards from your dashboards, and automations that use `srva_new_accident`.
2. Go to **Settings → Devices & services → SRVA Finland** and choose **Delete** from the menu (⋮) of each area.
3. Remove the integration in the Marketplace, or delete `config/custom_components/srva` if you installed it manually.
4. Restart Home Assistant.

## Roadmap

A large-carnivore provider and other countries. See [ROADMAP.md](ROADMAP.md).

## Credits

Animal pictures are based on [Twemoji](https://github.com/jdecked/twemoji) by Twitter, Inc and other contributors, licensed under [CC-BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Contributing

Issues and pull requests are welcome.

## Support

More integrations and phone apps for Finland: [Kulppa Labs](https://www.kulppalabs.fi/home-assistant/).

If this integration helps you drive more safely, you can support its development:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-pilcq-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/pilcq)

- Questions and bugs: [GitHub issues](https://github.com/PilcQ/ha-srva-finland/issues)
- Data: Suomen riistakeskus, Oma riista, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Addresses: Maanmittauslaitos, [CC BY 4.0](https://www.maanmittauslaitos.fi/en/opendata-licence-cc40). Card map: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL. This integration is not affiliated with either agency.
