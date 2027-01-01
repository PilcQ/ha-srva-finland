/**
 * SRVA Card
 * Dashboard card for the SRVA Finland integration:
 * https://github.com/PilcQ/ha-srva-finland
 *
 * - custom:srva-card  wildlife accidents near one monitored area
 */

const CARD_VERSION = "1.1.2";
const DOMAIN = "srva";

// One colour per species, used for the list dots.
export const SPECIES_COLORS = {
  moose: "#6d4c41",
  white_tailed_deer: "#ef6c00",
  roe_deer: "#c0ca33",
  fallow_deer: "#8e24aa",
  wild_forest_reindeer: "#546e7a",
  wild_boar: "#37474f",
  other: "#9e9e9e",
};

const STRINGS = {
  en: {
    title: "Wildlife accidents",
    risk_on: "Elevated risk",
    risk_off: "Normal",
    twilight: "Dusk or dawn",
    daylight: "Daylight or night",
    d7: "7 days",
    d30: "30 days",
    distance: "Latest, distance",
    latest: "Latest accident",
    recent: "Recent accidents",
    none: "No accidents within {r} km in the last 30 days.",
    no_device: "SRVA Finland integration not found. Add it first.",
    within: "within {r} km",
    source: "Data: Finnish Wildlife Agency, Oma riista",
    zoom_in: "Zoom in",
    zoom_out: "Zoom out",
    recenter: "Back to the area",
    details: "Details",
    open_maps: "Open in maps",
    fullscreen: "Full screen",
    close: "Close",
  },
  fi: {
    title: "Riistaonnettomuudet",
    risk_on: "Kohonnut riski",
    risk_off: "Normaali",
    twilight: "Hämärä",
    daylight: "Valoisa tai yö",
    d7: "7 vrk",
    d30: "30 vrk",
    distance: "Viimeisin, etäisyys",
    latest: "Viimeisin onnettomuus",
    recent: "Viimeisimmät onnettomuudet",
    none: "Ei onnettomuuksia {r} km:n säteellä viimeisen 30 vuorokauden aikana.",
    no_device: "SRVA Finland -integraatiota ei löytynyt. Lisää se ensin.",
    within: "{r} km:n säteellä",
    source: "Lähde: Suomen riistakeskus, Oma riista",
    zoom_in: "Lähennä",
    zoom_out: "Loitonna",
    recenter: "Takaisin alueeseen",
    details: "Lisätiedot",
    open_maps: "Avaa kartassa",
    fullscreen: "Koko näyttö",
    close: "Sulje",
  },
  sv: {
    title: "Viltolyckor",
    risk_on: "Förhöjd risk",
    risk_off: "Normal",
    twilight: "Skymning eller gryning",
    daylight: "Dagsljus eller natt",
    d7: "7 dygn",
    d30: "30 dygn",
    distance: "Senaste, avstånd",
    latest: "Senaste olycka",
    recent: "Senaste olyckor",
    none: "Inga olyckor inom {r} km de senaste 30 dygnen.",
    no_device: "Integrationen SRVA Finland hittades inte. Lägg till den först.",
    within: "inom {r} km",
    source: "Källa: Finlands viltcentral, Oma riista",
    zoom_in: "Zooma in",
    zoom_out: "Zooma ut",
    recenter: "Tillbaka till området",
    details: "Detaljer",
    open_maps: "Öppna i kartor",
    fullscreen: "Helskärm",
    close: "Stäng",
  },
};

export function lang(hass) {
  const l = (hass?.locale?.language || hass?.language || "en").slice(0, 2);
  return STRINGS[l] ? l : "en";
}

export function t(l, key, vars = {}) {
  const s = STRINGS[l]?.[key] ?? STRINGS.en[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
}

function esc(value) {
  return String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
}

/** SRVA area devices, found by the entities' translation keys. */
export function findAreas(hass) {
  const areas = [];
  for (const entry of Object.values(hass?.entities || {})) {
    if (entry.platform !== DOMAIN || !entry.device_id) continue;
    if (entry.translation_key === "accidents_7d" && !areas.includes(entry.device_id))
      areas.push(entry.device_id);
  }
  return areas;
}

/** A device's entities by translation key: { accidents_7d: "sensor.x", ... }. */
export function discover(hass, deviceId) {
  const found = {};
  for (const entry of Object.values(hass?.entities || {})) {
    if (entry.platform !== DOMAIN || entry.device_id !== deviceId) continue;
    if (entry.translation_key) found[entry.translation_key] = entry.entity_id;
  }
  return found;
}

/**
 * Attributes holding a person's coordinates: the person's own, or those of the
 * zone they are in. A router or Bluetooth tracker reports only the zone.
 */
function personLocation(hass, st) {
  if (st.attributes.latitude != null) return st.attributes;
  return hass.states[st.attributes.in_zones?.[0]]?.attributes;
}

/**
 * The people to show on the map: every person entity, or the ones listed in
 * the card's persons option. A person without a location is left out.
 */
export function personPins(hass, config) {
  if (!config?.show_persons) return [];
  const only = [].concat(config.persons || []);
  return Object.values(hass?.states || {})
    .filter((st) => st.entity_id.startsWith("person."))
    .filter((st) => !only.length || only.includes(st.entity_id))
    .map((st) => ({ st, at: personLocation(hass, st) }))
    .filter(({ at }) => at?.latitude != null && at.longitude != null)
    .map(({ st, at }) => ({
      entity_id: st.entity_id,
      lat: Number(at.latitude),
      lon: Number(at.longitude),
      name: st.attributes.friendly_name || st.entity_id.slice("person.".length),
      picture: st.attributes.entity_picture || "",
      state: hass.formatEntityState?.(st) ?? st.state,
    }))
    .filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon))
    .sort((a, b) => a.entity_id.localeCompare(b.entity_id));
}

/** Initials for a person without a picture: "Matti Meikäläinen" -> "MM". */
export function initials(name) {
  return String(name).trim().split(/\s+/).slice(0, 2).map((w) => [...w][0] || "").join("").toUpperCase();
}

/**
 * Screen positions of the people. Those on (nearly) the same spot, such as
 * everyone at home, go side by side, and above the home icon if they are on it.
 */
export function spreadPersons(persons, toScreen, home) {
  const groups = [];
  for (const p of persons) {
    const at = toScreen(p.lat, p.lon);
    const near = groups.find((g) => Math.hypot(g.x - at.x, g.y - at.y) < SAME_SPOT);
    if (near) near.members.push(p);
    else groups.push({ ...at, members: [p] });
  }
  return groups.flatMap((g) => {
    const lift = Math.hypot(g.x - home.x, g.y - home.y) < SAME_SPOT ? PERSON_SIZE : 0;
    return g.members.map((p, i) => ({
      ...p,
      x: g.x + (i - (g.members.length - 1) / 2) * (PERSON_SIZE + 2),
      y: g.y - lift,
    }));
  });
}

/**
 * What the card's map shows: the area centre and radius, and a pin per
 * accident of the area (its geo_location entities), the latest accident
 * with its red ring instead of its ordinary pin. People too, if turned on.
 */
export function mapData(hass, deviceId, ents, config) {
  const device = hass?.devices?.[deviceId];
  const entryIds = device?.config_entries || [];
  const states = hass?.states || {};
  const area = states[ents.accidents_30d]?.attributes || states[ents.accidents_7d]?.attributes || {};
  const lat = Number(area.area_latitude ?? hass?.config?.latitude);
  const lon = Number(area.area_longitude ?? hass?.config?.longitude);
  const latest = ents.latest_accident ? states[ents.latest_accident] : undefined;
  const la = latest?.attributes || {};
  const hasLatest = Number.isFinite(Number(la.latitude)) && Number.isFinite(Number(la.longitude));
  const pin = (entityId, a, isLatest) => ({
    entity_id: entityId,
    id: a.id,
    lat: Number(a.latitude),
    lon: Number(a.longitude),
    species: a.species,
    species_name: a.species_name,
    event_name: a.event_name,
    address: a.address,
    time: a.time,
    distance_km: a.distance_km,
    latest: isLatest,
  });
  const pins = Object.values(states)
    .filter((st) => st.entity_id.startsWith("geo_location.") && st.attributes?.source === DOMAIN)
    .filter((st) =>
      st.attributes.config_entry_id
        ? entryIds.includes(st.attributes.config_entry_id)
        : st.attributes.area === device?.name,
    )
    .filter((st) => !(hasLatest && la.id && st.attributes.id === la.id))
    .map((st) => pin(st.entity_id, st.attributes, false))
    .filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon));
  if (hasLatest) pins.push(pin(ents.latest_accident, la, true));
  const persons = personPins(hass, config);
  return {
    lat,
    lon,
    radius: Number(area.radius_km) || null,
    pins,
    persons,
    key: [
      lat,
      lon,
      area.radius_km,
      ...pins.map((p) => `${p.entity_id}:${p.id}:${p.latest}:${p.address}`),
      ...persons.map((p) => Object.values(p).join(":")),
    ].join("|"),
  };
}

/**
 * Everything of Home Assistant that the card shows, as a list to compare with
 * the previous one. Home Assistant hands the card a new hass object each time
 * any entity changes, but keeps the same object for each part that did not.
 */
export function cardInputs(hass, entityIds, config) {
  const states = hass.states || {};
  const inputs = [
    hass.entities, hass.devices, hass.config, hass.locale, hass.language, hass.themes,
    hass.formatEntityState,
    ...entityIds.map((id) => states[id]),
  ];
  for (const id in states) {
    if (id.startsWith("geo_location.")) {
      if (states[id].attributes?.source === DOMAIN) inputs.push(states[id]);
    } else if (config.show_persons && (id.startsWith("person.") || id.startsWith("zone."))) {
      inputs.push(states[id]);
    }
  }
  return inputs;
}

function sameList(a, b) {
  return a.length === b.length && a.every((x, i) => x === b[i]);
}

// --- OpenStreetMap map (same approach as the Baltic Marine map card) ---------
// No libraries: tiles are plain images in Web Mercator, the radius an SVG
// layer and the pins HTML on top.

const TILE = 256;
const MIN_ZOOM = 5;
const MAX_ZOOM = 17;
const PIN_SIZE = 30;
const PERSON_SIZE = 28;
// People closer than this on the screen count as being in the same place.
const SAME_SPOT = 12;
const TILE_RETRY_MS = 15000;
const TILE_RETRY_MAX_MS = 15 * 60000;
export const OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTRIBUTION =
  '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>';

const worldSize = (z) => TILE * 2 ** z;

/** Latitude/longitude -> world pixels at zoom z. */
export function project(lat, lon, z) {
  const size = worldSize(z);
  const phi = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  return {
    x: ((lon + 180) / 360) * size,
    y: ((1 - Math.log(Math.tan(phi) + 1 / Math.cos(phi)) / Math.PI) / 2) * size,
  };
}

/** World pixels at zoom z -> latitude/longitude. */
export function unproject(x, y, z) {
  const size = worldSize(z);
  const n = Math.PI - (2 * Math.PI * y) / size;
  return { lat: (180 / Math.PI) * Math.atan(Math.sinh(n)), lon: (x / size) * 360 - 180 };
}

const pxPerMetre = (lat, z) => worldSize(z) / (40075016.686 * Math.cos((lat * Math.PI) / 180));

/** Largest whole zoom at which a circle of radiusKm fits in w x h pixels. */
export function fitZoom(lat, radiusKm, w, h) {
  const metresPerPx = (2 * radiusKm * 1000 * 1.1) / Math.max(64, Math.min(w, h));
  const z = Math.log2((40075016.686 * Math.cos((lat * Math.PI) / 180)) / (TILE * metresPerPx));
  return Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Math.floor(z)));
}

/** Tile address of a template: {z}/{x}/{y} and the optional {s} subdomain. */
export function tileUrl(template, z, x, y) {
  return template
    .replace("{z}", z)
    .replace("{x}", x)
    .replace("{y}", y)
    .replace("{s}", "abc"[(x + y) % 3]);
}

/** Whether the dashboard runs on an iPhone or iPad (also the Home Assistant app). */
function isApple() {
  const ua = navigator.userAgent || "";
  return /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
}

/**
 * Link that opens a place in a maps app: Apple Maps on iPhone and iPad,
 * Google Maps on Android (the app if installed, otherwise the web), and
 * OpenStreetMap elsewhere. map_app picks one by hand.
 */
export function mapsUrl(lat, lon, label, app = "auto") {
  const ll = `${Number(lat).toFixed(6)},${Number(lon).toFixed(6)}`;
  let which = app;
  if (which === "auto") {
    const ua = typeof navigator === "undefined" ? "" : navigator.userAgent || "";
    which = isApple() ? "apple" : /Android/.test(ua) ? "google" : "osm";
  }
  if (which === "apple") return `https://maps.apple.com/?ll=${ll}&q=${encodeURIComponent(label || ll)}`;
  if (which === "google") return `https://www.google.com/maps/search/?api=1&query=${ll}`;
  return `https://www.openstreetmap.org/?mlat=${Number(lat).toFixed(6)}&mlon=${Number(lon).toFixed(6)}#map=16/${ll.replace(",", "/")}`;
}

const MAP_STYLE = `
  .map { position: relative; margin: 12px 0 0; border-radius: 12px; overflow: hidden; touch-action: pan-y;
         user-select: none; cursor: grab; background: #e8e4dc; outline: none; }
  .map.dark { background: #262b30; }
  .map[hidden] { display: none; }
  .map:active { cursor: grabbing; }
  .map .tiles, .map .pins, .map svg { position: absolute; inset: 0; }
  .map .tiles img { position: absolute; top: 0; left: 0; width: ${TILE}px; height: ${TILE}px; pointer-events: none; }
  .map .tiles img.missing { visibility: hidden; }
  .map.dark:not(.own-tiles) .tiles img { filter: invert(1) hue-rotate(180deg) brightness(0.9) contrast(0.9); }
  .map svg { width: 100%; height: 100%; pointer-events: none; overflow: visible; }
  .map .radius { fill: color-mix(in srgb, var(--primary-color, #03a9f4) 6%, transparent);
                 stroke: var(--primary-color, #03a9f4); stroke-width: 1.5; stroke-dasharray: 6 5; }
  .map .pins { pointer-events: none; }
  .map .home, .map .pin { position: absolute; top: 0; left: 0; width: 0; height: 0; }
  .map .home span { position: absolute; left: -13px; top: -13px; width: 26px; height: 26px; border-radius: 50%;
                    display: flex; align-items: center; justify-content: center; color: #fff;
                    background: var(--primary-color, #03a9f4); border: 2px solid #fff; box-sizing: border-box;
                    box-shadow: 0 1px 3px rgba(0,0,0,.4); }
  .map .home ha-icon { --mdc-icon-size: 16px; }
  .map .pin { pointer-events: auto; cursor: pointer; }
  .map .pin img { position: absolute; width: ${PIN_SIZE}px; height: ${PIN_SIZE}px; left: -${PIN_SIZE / 2}px;
                  top: -${PIN_SIZE / 2}px; filter: drop-shadow(0 1px 2px rgba(0,0,0,.45)); }
  .map .pin.latest img { width: ${PIN_SIZE + 8}px; height: ${PIN_SIZE + 8}px; left: -${PIN_SIZE / 2 + 4}px;
                         top: -${PIN_SIZE / 2 + 4}px; }
  .map .pin.selected img { outline: 3px solid var(--primary-color, #03a9f4); border-radius: 50%; }
  .map .person > span { position: absolute; width: ${PERSON_SIZE}px; height: ${PERSON_SIZE}px; left: -${PERSON_SIZE / 2}px;
                        top: -${PERSON_SIZE / 2}px; border-radius: 50%; overflow: hidden; box-sizing: border-box;
                        display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 600;
                        background: var(--card-background-color, #fff); color: var(--primary-text-color);
                        border: 2px solid var(--primary-color, #03a9f4); box-shadow: 0 1px 3px rgba(0,0,0,.4); }
  .map .person img { width: 100%; height: 100%; left: 0; top: 0; object-fit: cover; filter: none;
                      background: var(--card-background-color, #fff); }
  .map .person.selected > span { outline: 3px solid var(--primary-color, #03a9f4); }
  .map .person.selected img { outline: none; }
  .map .controls { position: absolute; z-index: 4; top: 8px; right: 8px; display: flex; flex-direction: column; gap: 4px; }
  .map button { font: inherit; border: none; border-radius: 8px; cursor: pointer; background: var(--card-background-color, #fff);
                color: var(--primary-text-color); box-shadow: 0 1px 4px rgba(0,0,0,.25); }
  .map .controls button { width: 32px; height: 32px; font-size: 20px; line-height: 1; padding: 0;
                          display: flex; align-items: center; justify-content: center; }
  .map .controls ha-icon { --mdc-icon-size: 18px; }
  .map .popup { position: absolute; z-index: 3; min-width: 200px; max-width: 260px; padding: 10px 12px; border-radius: 12px;
                background: var(--card-background-color, #fff); color: var(--primary-text-color);
                box-shadow: 0 4px 16px rgba(0,0,0,.3); cursor: default; font-size: 0.88em; }
  .map .popup .pname { display: flex; align-items: center; gap: 6px; font-weight: 600; }
  .map .popup .actions { display: flex; gap: 6px; margin-top: 8px; }
  .map .popup .more, .map .popup .maps { flex: 1; padding: 6px; box-shadow: none; border-radius: 8px; text-align: center;
                      font-size: 0.95em; text-decoration: none; line-height: 1.4; white-space: nowrap; }
  .map .popup .more { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); }
  .map .popup .maps { border: 1px solid var(--primary-color, #03a9f4); color: var(--primary-color, #03a9f4); }
  /* One finger moves the map: the browser must not scroll the page from anything on it. */
  .map.one-finger, .map.one-finger * { touch-action: none; }
  .map.full { position: fixed; inset: 0; z-index: 10; margin: 0; border-radius: 0; aspect-ratio: auto !important;
              touch-action: none; }
  .map.full .controls { top: calc(8px + env(safe-area-inset-top, 0px)); right: calc(8px + env(safe-area-inset-right, 0px)); }
  .map.full .attr { padding-bottom: calc(1px + env(safe-area-inset-bottom, 0px)); }
  .map .attr { position: absolute; z-index: 2; right: 0; bottom: 0; padding: 1px 6px; font-size: 10px;
               background: rgba(255,255,255,.75); color: #333; border-top-left-radius: 6px; }
  .map .attr a { color: inherit; }
  .map.dark .attr { background: rgba(0,0,0,.55); color: #ddd; }
  .map [hidden] { display: none !important; }
`;

/** The map element inside the SRVA card. */
class SrvaMap {
  constructor(el, card, full = false) {
    this.el = el;
    this.card = card;
    this.full = full;
    el.classList.toggle("full", full);
    this.tiles = new Map(); // "z/x/y" -> <img>
    this.view = null; // {lat, lon, z}; null = fit the area
    this.selected = null; // entity_id
    el.tabIndex = 0;
    el.innerHTML = `<div class="tiles"></div><svg></svg><div class="pins"></div><div class="popup" hidden></div>
      <div class="controls">
        <button class="zin" type="button">+</button>
        <button class="zout" type="button">−</button>
        <button class="fit" type="button"><ha-icon icon="mdi:crosshairs-gps"></ha-icon></button>
        <button class="full-btn" type="button"><ha-icon icon="${full ? "mdi:close" : "mdi:fullscreen"}"></ha-icon></button>
      </div>
      <div class="attr">${OSM_ATTRIBUTION}</div>`;
    el.querySelector(".zin").addEventListener("click", () => this.zoomBy(1));
    el.querySelector(".zout").addEventListener("click", () => this.zoomBy(-1));
    el.querySelector(".fit").addEventListener("click", () => {
      this.view = null;
      this.selected = null;
      this.draw();
    });
    el.querySelector(".full-btn").addEventListener("click", () =>
      full ? card._closeFullMap() : card._openFullMap(),
    );
    el.addEventListener(
      "wheel",
      (ev) => {
        // Plain scrolling scrolls the dashboard; Ctrl/⌘ + wheel zooms the map.
        if (!ev.ctrlKey && !ev.metaKey) return;
        ev.preventDefault();
        const r = el.getBoundingClientRect();
        this.zoomBy(ev.deltaY < 0 ? 1 : -1, ev.clientX - r.left, ev.clientY - r.top);
      },
      { passive: false },
    );
    el.addEventListener("keydown", (ev) => {
      const step = { ArrowLeft: [-64, 0], ArrowRight: [64, 0], ArrowUp: [0, -64], ArrowDown: [0, 64] }[ev.key];
      if (step) {
        ev.preventDefault();
        this.panBy(step[0], step[1]);
      } else if (ev.key === "+" || ev.key === "=") this.zoomBy(1);
      else if (ev.key === "-") this.zoomBy(-1);
      else if (ev.key === "Escape") {
        if (this.selected === null && full) card._closeFullMap();
        else this.select(null);
      }
    });
    this.setupDrag();
    this.resize = new ResizeObserver(() => this.draw());
    this.resize.observe(el);
  }

  setupDrag() {
    const el = this.el;
    const pointers = new Map();
    let moved = false;
    let pinch = null;
    let downTarget = null;
    let lastTap = null;
    el.addEventListener("pointerdown", (ev) => {
      if (ev.target.closest(".controls, .popup, .attr")) return;
      pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      moved = false;
      downTarget = ev.composedPath()[0];
      // Touch: one finger moves the map and two fingers zoom it. With touch_pan: two_fingers
      // (card only) one finger is left to the browser to scroll the page (touch-action: pan-y).
      if (ev.pointerType !== "touch" || this.oneFinger() || pointers.size === 2) el.setPointerCapture(ev.pointerId);
      if (pointers.size === 2) {
        const [a, b] = [...pointers.values()];
        pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
        el.setPointerCapture(ev.pointerId);
        for (const id of pointers.keys()) {
          try {
            el.setPointerCapture(id);
          } catch (_e) {
            // The first finger may have been taken by page scrolling already.
          }
        }
      }
    });
    el.addEventListener("pointermove", (ev) => {
      const prev = pointers.get(ev.pointerId);
      if (!prev) return;
      if (ev.pointerType === "touch" && !this.oneFinger() && pointers.size < 2) return;
      const cur = { x: ev.clientX, y: ev.clientY };
      pointers.set(ev.pointerId, cur);
      if (pointers.size === 2 && pinch) {
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a.x - b.x, a.y - b.y);
        const mx = (a.x + b.x) / 2;
        const my = (a.y + b.y) / 2;
        // Both fingers moving together drag the map; spreading or pinching zooms.
        if (mx !== pinch.mx || my !== pinch.my) this.panBy(pinch.mx - mx, pinch.my - my);
        pinch.mx = mx;
        pinch.my = my;
        if (Math.abs(Math.log2(d / pinch.d)) >= 0.6) {
          const r = el.getBoundingClientRect();
          this.zoomBy(d > pinch.d ? 1 : -1, mx - r.left, my - r.top);
          pinch.d = d;
        }
        moved = true;
        return;
      }
      const dx = cur.x - prev.x;
      const dy = cur.y - prev.y;
      // A fingertip shakes more than a mouse: a tap must not turn into a drag.
      if (!moved && Math.hypot(dx, dy) < (ev.pointerType === "touch" ? 8 : 3)) {
        pointers.set(ev.pointerId, prev);
        return;
      }
      moved = true;
      this.panBy(-dx, -dy);
    });
    const end = (ev) => {
      if (!pointers.has(ev.pointerId)) return;
      pointers.delete(ev.pointerId);
      if (pointers.size < 2) {
        pinch = null;
        // The finger left on the screen continues from where it is now.
        for (const [id, p] of pointers) pointers.set(id, { ...p });
      }
      if (!moved && ev.type === "pointerup") {
        const pin = downTarget?.closest?.(".pin");
        this.select(pin ? pin.dataset.entity : null);
        // Double-click or double-tap zooms in. Counted here because the browser sends no
        // dblclick when the first click redraws the pin under the pointer.
        const tap = { x: ev.clientX, y: ev.clientY, at: ev.timeStamp };
        if (lastTap && tap.at - lastTap.at < 400 && Math.hypot(tap.x - lastTap.x, tap.y - lastTap.y) < 24) {
          const r = el.getBoundingClientRect();
          this.zoomBy(1, tap.x - r.left, tap.y - r.top);
          lastTap = null;
        } else lastTap = tap;
      } else if (ev.type === "pointerup") lastTap = null;
    };
    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", end);
  }

  /** Whether one finger moves the map: always in full screen, in the card unless touch_pan is two_fingers. */
  oneFinger() {
    return this.full || this.options?.touch_pan !== "two_fingers";
  }

  update(data, options) {
    const changed = data.key !== this.data?.key;
    this.data = data;
    this.options = options;
    if (this.selected && !this.find(this.selected)) this.selected = null;
    if (changed || options.key !== this.optionsKey) {
      this.optionsKey = options.key;
      this.draw();
    }
  }

  /** The accident or person with this entity id. */
  find(entityId) {
    return [...(this.data?.pins || []), ...(this.data?.persons || [])].find((p) => p.entity_id === entityId);
  }

  destroy() {
    this.resize.disconnect();
    this.tiles.clear(); // Stops the tile retries.
  }

  currentView() {
    if (this.view) return this.view;
    const d = this.data;
    const w = this.el.clientWidth || 400;
    const h = this.el.clientHeight || 225;
    const z = Number(this.options.zoom) || fitZoom(d.lat, d.radius || 15, w, h);
    return { lat: d.lat, lon: d.lon, z: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z)) };
  }

  panBy(dx, dy) {
    if (!this.data) return;
    const v = this.currentView();
    const c = project(v.lat, v.lon, v.z);
    const p = unproject(c.x + dx, c.y + dy, v.z);
    this.view = { lat: p.lat, lon: p.lon, z: v.z };
    this.draw();
  }

  /** Zoom one step, keeping the point under (px, py) in place. */
  zoomBy(step, px, py) {
    if (!this.data) return;
    const v = this.currentView();
    const z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, v.z + step));
    if (z === v.z) return;
    const ox = px === undefined ? 0 : px - this.el.clientWidth / 2;
    const oy = py === undefined ? 0 : py - this.el.clientHeight / 2;
    const c = project(v.lat, v.lon, v.z);
    const anchor = unproject(c.x + ox, c.y + oy, v.z);
    const a = project(anchor.lat, anchor.lon, z);
    const p = unproject(a.x - ox, a.y - oy, z);
    this.view = { lat: p.lat, lon: p.lon, z };
    this.draw();
  }

  select(entityId) {
    this.selected = entityId;
    // Show the selected pin: move the map if it is off screen.
    const p = entityId && this.find(entityId);
    if (p && this.toScreen) {
      const at = this.toScreen(p.lat, p.lon);
      const w = this.el.clientWidth;
      const h = this.el.clientHeight;
      if (at.x < 30 || at.y < 30 || at.x > w - 30 || at.y > h - 30) {
        const v = this.currentView();
        this.view = { lat: p.lat, lon: p.lon, z: v.z };
        this.draw();
        return;
      }
    }
    this.drawPins();
  }

  draw() {
    const d = this.data;
    if (!d || !Number.isFinite(d.lat) || !Number.isFinite(d.lon)) return;
    const w = this.el.clientWidth;
    const h = this.el.clientHeight;
    if (!w || !h) return;
    const view = this.currentView();
    const c = project(view.lat, view.lon, view.z);
    this.toScreen = (lat, lon) => {
      const p = project(lat, lon, view.z);
      return { x: p.x - c.x + w / 2, y: p.y - c.y + h / 2 };
    };
    this.drawTiles(view, c, w, h);
    const o = this.toScreen(d.lat, d.lon);
    this.el.querySelector("svg").innerHTML = d.radius
      ? `<circle class="radius" cx="${o.x}" cy="${o.y}" r="${d.radius * 1000 * pxPerMetre(d.lat, view.z)}"/>`
      : "";
    this.drawPins();
    this.el.classList.toggle("dark", this.options.dark);
    this.el.classList.toggle("own-tiles", Boolean(this.options.tile_url));
    this.el.classList.toggle("one-finger", this.oneFinger());
    const tr = this.options.text;
    this.el.querySelector(".zin").title = tr.zoom_in;
    this.el.querySelector(".zout").title = tr.zoom_out;
    this.el.querySelector(".fit").title = tr.recenter;
    this.el.querySelector(".full-btn").title = this.full ? tr.close : tr.fullscreen;
  }

  drawTiles(view, c, w, h) {
    const layer = this.el.querySelector(".tiles");
    const z = view.z;
    const n = 2 ** z;
    const template = this.options.tile_url || OSM_TILES;
    const x0 = Math.floor((c.x - w / 2) / TILE);
    const x1 = Math.floor((c.x + w / 2) / TILE);
    const y0 = Math.max(0, Math.floor((c.y - h / 2) / TILE));
    const y1 = Math.min(n - 1, Math.floor((c.y + h / 2) / TILE));
    const want = new Set();
    for (let tx = x0; tx <= x1; tx++) {
      for (let ty = y0; ty <= y1; ty++) {
        const key = `${template}|${z}/${tx}/${ty}`;
        want.add(key);
        let img = this.tiles.get(key);
        if (!img) {
          img = document.createElement("img");
          img.alt = "";
          img.draggable = false;
          img.decoding = "async";
          // Home Assistant sends no Referer to other sites, but the OpenStreetMap
          // tile usage policy requires one: send the origin only.
          img.referrerPolicy = "strict-origin-when-cross-origin";
          const src = tileUrl(template, z, ((tx % n) + n) % n, ty);
          // A tile that did not load is tried again, less and less often, so that the map
          // recovers from a network break without reloading the page.
          let delay = TILE_RETRY_MS;
          img.addEventListener("load", () => {
            img.classList.remove("missing");
            delay = TILE_RETRY_MS;
          });
          img.addEventListener("error", () => {
            img.classList.add("missing");
            setTimeout(() => {
              if (this.tiles.get(key) === img) img.src = src;
            }, delay);
            delay = Math.min(delay * 4, TILE_RETRY_MAX_MS);
          });
          img.src = src;
          this.tiles.set(key, img);
          layer.appendChild(img);
        }
        img.style.transform = `translate(${Math.round(tx * TILE - c.x + w / 2)}px, ${Math.round(ty * TILE - c.y + h / 2)}px)`;
      }
    }
    for (const [key, img] of this.tiles) {
      if (!want.has(key)) {
        img.remove();
        this.tiles.delete(key);
      }
    }
  }

  drawPins() {
    const d = this.data;
    if (!d || !this.toScreen) return;
    const w = this.el.clientWidth;
    const h = this.el.clientHeight;
    const hass = this.card._hass;
    const o = this.toScreen(d.lat, d.lon);
    // Oldest first; people go over them, and the latest accident on top of everything.
    const pins = [...d.pins].sort((a, b) => (a.latest - b.latest) || String(a.time).localeCompare(String(b.time)));
    const persons = spreadPersons(d.persons, this.toScreen, o);
    const accident = (p) => {
      const at = this.toScreen(p.lat, p.lon);
      if (at.x < -40 || at.y < -40 || at.x > w + 40 || at.y > h + 40) return "";
      const k = SPECIES_COLORS[p.species] ? p.species : "other";
      const src = `/srva/icons/${p.latest ? "latest_" : ""}${k}.svg?v=${CARD_VERSION}`;
      const cls = `pin${p.latest ? " latest" : ""}${p.entity_id === this.selected ? " selected" : ""}`;
      return `<div class="${cls}" data-entity="${esc(p.entity_id)}" title="${esc(p.species_name)}"
          style="transform: translate(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px)">
          <img src="${src}" alt="${esc(p.species_name)}" draggable="false"></div>`;
    };
    const personPin = (p) => {
      if (p.x < -40 || p.y < -40 || p.x > w + 40 || p.y > h + 40) return "";
      // The initials are under the picture, for when it does not load.
      const src = p.picture && (hass.hassUrl?.(p.picture) ?? p.picture);
      return `<div class="pin person${p.entity_id === this.selected ? " selected" : ""}" data-entity="${esc(p.entity_id)}"
          title="${esc(p.name)}" style="transform: translate(${p.x.toFixed(1)}px, ${p.y.toFixed(1)}px)">
          <span>${esc(initials(p.name))}${src ? `<img src="${esc(src)}" alt="" draggable="false">` : ""}</span></div>`;
    };
    this.el.querySelector(".pins").innerHTML = [
      `<div class="home" style="transform: translate(${o.x.toFixed(1)}px, ${o.y.toFixed(1)}px)"><span><ha-icon icon="mdi:home"></ha-icon></span></div>`,
      ...pins.filter((p) => !p.latest).map(accident),
      ...persons.map(personPin),
      ...pins.filter((p) => p.latest).map(accident),
    ].join("");
    this.el.querySelectorAll(".person img").forEach((img) => img.addEventListener("error", () => img.remove()));
    const popup = this.el.querySelector(".popup");
    const person = persons.find((x) => x.entity_id === this.selected);
    const p = person || d.pins.find((x) => x.entity_id === this.selected);
    if (!p) {
      popup.hidden = true;
      return;
    }
    const at = person || this.toScreen(p.lat, p.lon);
    const lines = person
      ? [p.state]
      : [
          this.options.show_address ? p.address : null,
          formatDateTime(hass, p.time),
          p.distance_km != null ? `${formatNumber(hass, p.distance_km, 1)} km` : null,
        ].filter(Boolean);
    const heading = person
      ? esc(p.name)
      : `${speciesPic(p.species, 20)} ${esc(p.species_name)} <span class="sub">(${esc(p.event_name)})</span>`;
    const label = person ? p.name : `${p.species_name} (${p.event_name})`;
    popup.innerHTML = `<div class="pname">${heading}</div>
      ${lines.map((x) => `<div class="sub">${esc(x)}</div>`).join("")}
      <div class="actions">
        <a class="maps" href="${esc(mapsUrl(p.lat, p.lon, label, this.options.map_app))}"
           target="_blank" rel="noopener noreferrer">${esc(this.options.text.open_maps)}</a>
        <button type="button" class="more">${esc(this.options.text.details)}</button>
      </div>`;
    popup.hidden = false;
    const pw = popup.offsetWidth;
    const ph = popup.offsetHeight;
    let top = at.y - ph - PIN_SIZE / 2 - 8;
    if (top < 8) top = at.y + PIN_SIZE / 2 + 8;
    popup.style.left = `${Math.min(Math.max(8, at.x - pw / 2), w - pw - 8)}px`;
    popup.style.top = `${Math.max(8, Math.min(top, h - ph - 8))}px`;
    popup.querySelector(".more").addEventListener("click", () => this.card._moreInfo(p.entity_id));
  }
}

function num(state) {
  const n = Number(state?.state);
  return state && state.state !== "unknown" && state.state !== "unavailable" && !Number.isNaN(n)
    ? n
    : null;
}

// Default locale per home country (Settings > System > General > Country).
const COUNTRY_LOCALES = {
  FI: "fi-FI", AX: "sv-AX", SE: "sv-SE", NO: "nb-NO", DK: "da-DK", IS: "is-IS",
  EE: "et-EE", DE: "de-DE", AT: "de-AT", CH: "de-CH", NL: "nl-NL", BE: "nl-BE",
  FR: "fr-FR", ES: "es-ES", IT: "it-IT", PL: "pl-PL", GB: "en-GB", IE: "en-IE",
  US: "en-US", CA: "en-CA", AU: "en-AU",
};

function supported(locale) {
  try {
    return Intl.DateTimeFormat.supportedLocalesOf([locale]).length > 0;
  } catch (_e) {
    return false;
  }
}

/**
 * Locale used for "Use language setting" formats. Combines the user's
 * language with the Home Assistant home country so that e.g. an English UI
 * in Finland shows 15.12.2026 like Finns expect, not 12/15/2026.
 */
export function regionLocale(hass) {
  const language = hass?.locale?.language || hass?.language || "en";
  const country = String(hass?.config?.country || "").toUpperCase();
  if (!country) return language;
  const base = language.split("-")[0];
  const native = COUNTRY_LOCALES[country];
  // Use the country's own conventions when the language is spoken there
  // or is English (used as a lingua franca), otherwise language-COUNTRY.
  if (native && (base === "en" || native.startsWith(`${base}-`))) return native;
  if (native && base === "sv" && country === "FI") return "sv-FI";
  const combined = `${base}-${country}`;
  return supported(combined) ? combined : language;
}

/** Locale for dates honoring the profile's Date format setting. */
function dateLocale(hass) {
  const f = hass?.locale?.date_format;
  if (f === "system") return undefined;
  return regionLocale(hass);
}

/** Locale for numbers honoring the profile's Number format setting. */
function numberLocale(hass) {
  switch (hass?.locale?.number_format) {
    case "comma_decimal": return "en-US";
    case "decimal_comma": return "de-DE";
    case "space_comma": return "fr-FR";
    case "system": return undefined;
    case "none": return "en-US";
    default: return regionLocale(hass);
  }
}

export function formatNumber(hass, n, digits = 1) {
  if (n == null || Number.isNaN(Number(n))) return "–";
  return Number(n).toLocaleString(numberLocale(hass), {
    maximumFractionDigits: digits,
    useGrouping: hass?.locale?.number_format !== "none",
  });
}

export function pct(hass, n) {
  return n == null ? "–" : `${formatNumber(hass, n)} %`;
}

export function formatDateTime(hass, iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const loc = dateLocale(hass);
  const tf = hass?.locale?.time_format;
  const hour12 = tf === "12" ? true : tf === "24" ? false : undefined;
  const timeZone = hass?.locale?.time_zone === "server" && hass?.config?.time_zone ? hass.config.time_zone : undefined;
  const opts = { timeZone };
  const dateParts = new Intl.DateTimeFormat(loc, { ...opts, day: "numeric", month: "numeric", year: "numeric" }).formatToParts(d);
  const time = new Intl.DateTimeFormat(loc, { ...opts, hour: "2-digit", minute: "2-digit", hour12 }).format(d);
  const order = { DMY: ["day", "month", "year"], MDY: ["month", "day", "year"], YMD: ["year", "month", "day"] }[hass?.locale?.date_format];
  let dateText;
  if (order) {
    const get = (type) => dateParts.find((p) => p.type === type)?.value ?? "";
    const sep = (dateParts.find((p) => p.type === "literal")?.value ?? ".").trim() || " ";
    dateText = order.map(get).join(sep);
  } else {
    dateText = dateParts.map((p) => p.value).join("");
  }
  return `${dateText} ${time}`;
}

const CARD_STYLE = `
  ha-card { padding: 16px; }
  .header { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
  .title { font-size: 1.2em; font-weight: 500; }
  .sub { font-size: 0.82em; color: var(--secondary-text-color); }
  .risk { font-size: 0.95em; font-weight: 600; padding: 6px 12px; border-radius: 14px; color: #fff;
          white-space: nowrap; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; }
  .risk ha-icon { --mdc-icon-size: 18px; }
  .risk.on { background: #c62828; }
  .risk.off { background: #2e7d32; }
  .stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 14px 0; }
  .stat { cursor: pointer; }
  .stat .v { font-size: 1.5em; font-weight: 600; }
  .stat .l { font-size: 0.75em; color: var(--secondary-text-color); }
  .latest { cursor: pointer; padding: 10px 12px; border-radius: 10px;
            background: var(--secondary-background-color); }
  .latest .what { font-weight: 500; }
  .section { margin-top: 12px; }
  .section .label { font-size: 0.78em; color: var(--secondary-text-color); margin-bottom: 4px; }
  .list { display: grid; grid-template-columns: auto 1fr auto auto; gap: 6px 8px; font-size: 0.88em;
          align-items: center; }
  .list .row { display: contents; cursor: pointer; }
  .list .row > * { cursor: pointer; }
  .list .d { text-align: right; font-weight: 600; white-space: nowrap; }
  .list .t { text-align: right; color: var(--secondary-text-color); white-space: nowrap; }
  .pic { display: block; flex: none; }
  .list .n { min-width: 0; }
  .addr { font-size: 0.85em; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis;
          white-space: nowrap; }
  .latest .what { display: flex; align-items: center; gap: 8px; margin: 2px 0; }
  .empty { color: var(--secondary-text-color); }
  .footer { margin-top: 10px; font-size: 0.7em; color: var(--secondary-text-color); }
`;

const STYLE = CARD_STYLE + MAP_STYLE;


export function speciesColor(key) {
  return SPECIES_COLORS[key] || SPECIES_COLORS.other;
}

/** Animal picture of a species, served by the integration. */
export function speciesPic(key, size = 22) {
  const k = SPECIES_COLORS[key] ? key : "other";
  return `<img class="pic" src="/srva/icons/${k}.svg?v=${CARD_VERSION}" width="${size}" height="${size}" alt="">`;
}

class SrvaCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("srva-card-editor");
  }

  static getStubConfig(hass) {
    const [device] = findAreas(hass);
    return device ? { device_id: device } : {};
  }

  set hass(hass) {
    this._hass = hass;
    // Most updates are about other entities: nothing to draw then.
    if (this._inputs && sameList(this._inputs, cardInputs(hass, this._entityIds, this._config))) return;
    this._render();
  }

  setConfig(config) {
    this._config = { show_list: true, list_count: 5, show_address: true, show_map: true, ...config };
    if (this._hass) this._render();
  }

  getCardSize() {
    return this._config?.show_map === false ? 5 : 9;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _state(entityId) {
    return entityId ? this._hass.states[entityId] : undefined;
  }

  _moreInfo(entityId) {
    if (!entityId) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }),
    );
  }

  _paint(top, rest = "") {
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      // The map keeps its element between updates; only the text parts are redrawn.
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>
        <div id="top"></div><div class="map" id="map" hidden></div><div id="rest"></div></ha-card>`;
    }
    // A person moving changes only the map.
    if (top === this._top && rest === this._rest) return;
    this._top = top;
    this._rest = rest;
    const root = this.shadowRoot;
    root.getElementById("top").innerHTML = top;
    root.getElementById("rest").innerHTML = rest;
    root.querySelectorAll("#top [data-entity], #rest [data-entity]").forEach((el) => {
      el.addEventListener("click", () => this._moreInfo(el.dataset.entity));
    });
    root.querySelectorAll("#rest [data-acc]").forEach((el) => {
      el.addEventListener("click", () => this._showAccident(el.dataset.acc));
    });
  }

  /** The OpenStreetMap map at the top of the card. */
  _updateMap(data) {
    const holder = this.shadowRoot.getElementById("map");
    const show = this._config.show_map && data && Number.isFinite(data.lat) && Number.isFinite(data.lon);
    holder.hidden = !show;
    if (!show) return;
    const ratio = String(this._config.map_aspect_ratio || "16:9").split(":").map(Number);
    holder.style.aspectRatio = ratio.length === 2 && ratio[0] > 0 && ratio[1] > 0 ? `${ratio[0]} / ${ratio[1]}` : "16 / 9";
    if (!this._map) this._map = new SrvaMap(holder, this);
    const theme = this._config.map_theme || "auto";
    const dark = theme === "dark" || (theme === "auto" && Boolean(this._hass?.themes?.darkMode));
    const l = lang(this._hass);
    const options = {
      dark,
      tile_url: this._config.tile_url || "",
      zoom: this._config.map_zoom,
      show_address: this._config.show_address,
      map_app: this._config.map_app || "auto",
      touch_pan: this._config.touch_pan === "two_fingers" ? "two_fingers" : "one_finger",
      text: Object.fromEntries(
        ["zoom_in", "zoom_out", "recenter", "details", "open_maps", "fullscreen", "close"].map((k) => [k, t(l, k)]),
      ),
    };
    options.key = JSON.stringify(options);
    this._mapData = data;
    this._mapOptions = options;
    this._map.update(data, options);
    this._fullMap?.update(data, options);
  }

  /**
   * The map over the whole screen, where one finger moves it. It lives on the
   * page body, outside the dashboard, so no card layout can clip it.
   */
  _openFullMap() {
    if (this._fullHost || !this._mapData) return;
    const host = document.createElement("div");
    host.setAttribute("data-srva-full-map", "");
    const root = host.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${STYLE} .map.full { z-index: 2147483000; }</style><div class="map"></div>`;
    document.body.appendChild(host);
    this._fullHost = host;
    this._fullMap = new SrvaMap(root.querySelector(".map"), this, true);
    this._fullMap.view = this._map?.view ? { ...this._map.view } : null;
    this._fullMap.selected = this._map?.selected ?? null;
    this._fullMap.update(this._mapData, this._mapOptions);
    this._fullMap.el.focus();
  }

  _closeFullMap() {
    if (!this._fullHost) return;
    this._fullMap.destroy();
    this._fullHost.remove();
    this._fullHost = undefined;
    this._fullMap = undefined;
  }

  /** A row of the recent list: show it on the map, or open the list if it isn't there. */
  _showAccident(accId) {
    const pin = this._mapData?.pins.find((p) => String(p.id) === String(accId));
    if (pin && this._map && !this.shadowRoot.getElementById("map").hidden) {
      this._map.select(pin.entity_id);
      this.shadowRoot.getElementById("map").scrollIntoView({ behavior: "smooth", block: "nearest" });
      return;
    }
    this._moreInfo(this._listEntity);
  }

  disconnectedCallback() {
    this._closeFullMap();
    this._map?.destroy();
    this._map = undefined;
    if (this.shadowRoot) {
      const holder = this.shadowRoot.getElementById("map");
      if (holder) holder.replaceChildren();
    }
  }

  connectedCallback() {
    if (this._hass && this._config) this._render();
  }

  _render() {
    if (!this._config || !this._hass) return;
    const hass = this._hass;
    const l = lang(hass);
    const deviceId = this._config.device_id || findAreas(hass)[0];
    const ents = deviceId ? discover(hass, deviceId) : {};
    this._entityIds = Object.values(ents);
    this._inputs = cardInputs(hass, this._entityIds, this._config);
    if (!ents.accidents_7d) {
      this._paint(`<div class="empty">${esc(t(l, "no_device"))}</div>`);
      this._updateMap(null);
      return;
    }
    const s7 = this._state(ents.accidents_7d);
    const s30 = this._state(ents.accidents_30d);
    this._listEntity = ents.accidents_30d;
    const latest = this._state(ents.latest_accident);
    const dist = this._state(ents.latest_accident_distance);
    const risk = this._state(ents.elevated_risk);
    const radius = s30?.attributes?.radius_km ?? s7?.attributes?.radius_km;
    const r = formatNumber(hass, radius, 1);
    const device = hass.devices?.[deviceId];
    const title = this._config.title || device?.name_by_user || device?.name || t(l, "title");

    const on = risk?.state === "on";
    const twilight = risk?.attributes?.twilight;
    const riskChip = risk
      ? `<span class="risk ${on ? "on" : "off"}" data-entity="${esc(ents.elevated_risk)}"
           title="${esc(t(l, twilight ? "twilight" : "daylight"))}">
           <ha-icon icon="${on ? "mdi:alert" : "mdi:shield-check"}"></ha-icon>${esc(t(l, on ? "risk_on" : "risk_off"))}</span>`
      : "";

    const stat = (entity, value, label) =>
      `<div class="stat" data-entity="${esc(entity)}"><div class="v">${esc(value)}</div><div class="l">${esc(label)}</div></div>`;
    const distKm = num(dist);
    const stats = `<div class="stats">
      ${stat(ents.accidents_7d, num(s7) ?? "–", t(l, "d7"))}
      ${stat(ents.accidents_30d, num(s30) ?? "–", t(l, "d30"))}
      ${stat(ents.latest_accident_distance, distKm == null ? "–" : `${formatNumber(hass, distKm, 1)} km`, t(l, "distance"))}
    </div>`;

    let body;
    const hasLatest = latest && !["unknown", "unavailable", ""].includes(latest.state);
    if (!hasLatest) {
      body = `<div class="empty">${esc(t(l, "none", { r }))}</div>`;
    } else {
      const a = latest.attributes || {};
      body = `<div class="latest" data-entity="${esc(ents.latest_accident)}">
          <div class="sub">${esc(t(l, "latest"))}</div>
          <div class="what">${speciesPic(a.species, 26)}
            ${esc(latest.state)}</div>
          <div class="sub">${[this._config.show_address ? a.address : null, formatDateTime(hass, a.time)].filter(Boolean).map(esc).join(" · ")}</div>
        </div>`;
      const items = (s30?.attributes?.accidents || []).slice(0, Number(this._config.list_count) || 5);
      if (this._config.show_list && items.length > 1) {
        const rows = items
          .map(
            (i) => `<div class="row" data-acc="${esc(i.id)}">${speciesPic(i.species)}
              <span class="n">${esc(i.species_name)} <span class="sub">(${esc(i.event_name)})</span>${this._config.show_address && i.address ? `<div class="addr">${esc(i.address)}</div>` : ""}</span>
              <span class="d">${esc(formatNumber(hass, i.distance_km, 1))} km</span>
              <span class="t">${esc(formatDateTime(hass, i.time))}</span></div>`,
          )
          .join("");
        body += `<div class="section"><div class="label">${esc(t(l, "recent"))}</div>
          <div class="list">${rows}</div></div>`;
      }
    }

    this._paint(
      `<div class="header">
        <div><div class="title">${esc(title)}</div>
          <div class="sub">${esc(t(l, "title"))} · ${esc(t(l, "within", { r }))}</div></div>
        ${riskChip}
      </div>`,
      `${stats}
      ${body}
      <div class="footer">${esc(t(l, "source"))}</div>`,
    );
    this._updateMap(mapData(hass, deviceId, ents, this._config));
  }
}

class SrvaCardEditor extends HTMLElement {
  static schema = [
    { name: "device_id", selector: { device: { integration: DOMAIN } } },
    { name: "title", selector: { text: {} } },
    { name: "show_list", selector: { boolean: {} } },
    { name: "list_count", selector: { number: { min: 1, max: 10, mode: "box" } } },
    { name: "show_address", selector: { boolean: {} } },
    { name: "show_map", selector: { boolean: {} } },
    { name: "show_persons", selector: { boolean: {} } },
    { name: "persons", selector: { entity: { multiple: true, filter: { domain: "person" } } } },
    {
      name: "map_aspect_ratio",
      selector: { select: { mode: "dropdown", options: ["16:9", "4:3", "1:1", "2:1"] } },
    },
    { name: "map_theme", selector: { select: { mode: "dropdown", options: ["auto", "light", "dark"] } } },
    { name: "map_zoom", selector: { number: { min: MIN_ZOOM, max: MAX_ZOOM, mode: "box" } } },
    { name: "tile_url", selector: { text: {} } },
    { name: "touch_pan", selector: { select: { mode: "dropdown", options: ["one_finger", "two_fingers"] } } },
    {
      name: "map_app",
      selector: { select: { mode: "dropdown", options: ["auto", "apple", "google", "osm"] } },
    },
  ];

  static labels = {
    en: { device_id: "Monitored area", title: "Title", show_list: "Show recent accidents", list_count: "Number of accidents", show_address: "Show addresses", show_map: "Show map", show_persons: "Show people on the map", persons: "People to show (empty = everyone)", map_aspect_ratio: "Map shape", map_theme: "Map style", map_zoom: "Map zoom (empty = fit the radius)", tile_url: "Own map tiles URL (optional)", map_app: "Open in maps app", touch_pan: "Moving the map on a phone" },
    fi: { device_id: "Seuranta-alue", title: "Otsikko", show_list: "Näytä viimeisimmät onnettomuudet", list_count: "Onnettomuuksien määrä", show_address: "Näytä osoitteet", show_map: "Näytä kartta", show_persons: "Näytä henkilöt kartalla", persons: "Näytettävät henkilöt (tyhjä = kaikki)", map_aspect_ratio: "Kartan muoto", map_theme: "Kartan tyyli", map_zoom: "Kartan zoomaus (tyhjä = säde mahtuu)", tile_url: "Oma karttapalvelin (valinnainen)", map_app: "Avaa kartta-sovelluksessa", touch_pan: "Kartan liikutus puhelimella" },
    sv: { device_id: "Bevakat område", title: "Rubrik", show_list: "Visa senaste olyckor", list_count: "Antal olyckor", show_address: "Visa adresser", show_map: "Visa karta", show_persons: "Visa personer på kartan", persons: "Personer som visas (tomt = alla)", map_aspect_ratio: "Kartans form", map_theme: "Kartstil", map_zoom: "Kartans zoom (tomt = radien ryms)", tile_url: "Egen kartserver (valfri)", map_app: "Öppna i kartappen", touch_pan: "Flytta kartan på telefonen" },
  };

  static touchPan = {
    en: { one_finger: "One finger", two_fingers: "Two fingers", help: "One finger: the page does not scroll when you swipe on the map. Two fingers: one finger scrolls the page." },
    fi: { one_finger: "Yhdellä sormella", two_fingers: "Kahdella sormella", help: "Yhdellä sormella: sivu ei vieri, kun pyyhkäiset kartan päällä. Kahdella sormella: yksi sormi vierittää sivua." },
    sv: { one_finger: "Med ett finger", two_fingers: "Med två fingrar", help: "Med ett finger: sidan rullar inte när du sveper på kartan. Med två fingrar: ett finger rullar sidan." },
  };

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  setConfig(config) {
    this._config = config;
    this._render();
  }

  _render() {
    if (!this._hass || !this._config) return;
    const l = lang(this._hass);
    const touchPan = SrvaCardEditor.touchPan[l] || SrvaCardEditor.touchPan.en;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => SrvaCardEditor.labels[l]?.[s.name] || s.name;
      this._form.computeHelper = (s) => (s.name === "touch_pan" ? touchPan.help : undefined);
      this._form.addEventListener("value-changed", (ev) => {
        this.dispatchEvent(
          new CustomEvent("config-changed", { detail: { config: ev.detail.value }, bubbles: true, composed: true }),
        );
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema ??= SrvaCardEditor.schema.map((s) =>
      s.name === "touch_pan"
        ? { ...s, selector: { select: { mode: "dropdown", options: s.selector.select.options.map((value) => ({ value, label: touchPan[value] })) } } }
        : s,
    );
    this._form.data = { show_list: true, list_count: 5, show_address: true, show_map: true, show_persons: false, map_aspect_ratio: "16:9", map_theme: "auto", touch_pan: "one_finger", ...this._config };
  }
}

const registerCard = () => {
  if (customElements.get("srva-card")) return;
  customElements.define("srva-card", SrvaCard);
  customElements.define("srva-card-editor", SrvaCardEditor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "srva-card",
    name: "SRVA: wildlife accidents",
    description: "Map, elevated risk, accident counts and the latest wildlife accidents near a monitored area.",
    preview: true,
    documentationURL: "https://github.com/PilcQ/ha-srva-finland",
  });
  console.info(
    `%c SRVA-CARD %c ${CARD_VERSION} `,
    "color:#000;background:#FFD200;font-weight:700",
    "color:#E30613;background:#fff",
  );
};

// Home Assistant swaps window.customElements for its own registry while it starts, and a
// card defined before that is lost ("Custom element doesn't exist"). So wait for the app.
if (document.querySelector("home-assistant") && !customElements.get("home-assistant")) {
  customElements.whenDefined("home-assistant").then(registerCard);
} else {
  registerCard();
}
