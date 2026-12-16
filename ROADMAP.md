# Roadmap

## Version 1 (now)

- One monitored area, Finland only.
- Traffic and railway accidents from the public Oma riista SRVA export: map pins, 7/30-day counts, latest accident, elevated-risk binary sensor and `srva_new_accident` event.
- Bundled dashboard card (`custom:srva-card`), since 0.2.0.

## Next

### Several monitored areas
Follow more than one place, for example **Home** and **Cottage**, each with its own radius, species and sensors. A Friday-afternoon view of where deer have been active along the way to the cottage. The code is ready for it: each area is its own config entry and one shared download serves all of them, so mainly `single_config_entry` is lifted and tested.

### Large carnivores and other SRVA tasks
Bear, wolf, lynx and wolverine, chasing animals away from homes and injured animals are not in the public export. Options to look into:

- **Suomen riistakeskus:** ask about access to the full SRVA (RVR) export, which needs a permit.
- **Luke Tassu:** the open dataset is a yearly 10 × 10 km grid; check whether the luonnonvaratieto.luke.fi map has a usable near-real-time interface (tassu@luke.fi).
- **petohavainnot.fi:** a private service; check its terms and whether it has an API.

This would come as its own provider with a *Large carnivore nearby* binary sensor, for example to warn dog owners.

### Other countries
Keep data collection behind a provider interface so other sources can be added, for example Sweden (Nationella Viltolycksrådet, viltolycka.se) if an open feed is available.

### Smaller ideas
- Baseline-based risk: compare the last 7 days with the same weeks of earlier years.
- Dashboard card: a small map view inside the card and a card per area once several areas are supported.
