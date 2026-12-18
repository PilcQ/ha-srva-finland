/**
 * SRVA Card
 * Dashboard card for the SRVA Finland integration:
 * https://github.com/PilcQ/ha-srva-finland
 *
 * - custom:srva-card  wildlife accidents near one monitored area
 */

const CARD_VERSION = "0.7.1";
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

/** Zone whose centre is within this many metres of the area centre counts as its home. */
const ZONE_MATCH_M = 1500;

function metres(lat1, lon1, lat2, lon2) {
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLon = (lon2 - lon1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.sqrt(a));
}

/**
 * Entities for the card's map: the area's own zone (the home icon), the
 * latest accident with its red ring, and a pin per other accident.
 */
export function mapEntities(hass, deviceId, ents) {
  const device = hass?.devices?.[deviceId];
  const entryIds = device?.config_entries || [];
  const states = hass?.states || {};
  const latest = ents.latest_accident ? states[ents.latest_accident] : undefined;
  const latestId = latest?.attributes?.id;
  const hasLatest = latest && latest.attributes?.latitude != null;
  const pins = Object.values(states)
    .filter((s) => s.entity_id.startsWith("geo_location.") && s.attributes?.source === DOMAIN)
    .filter((s) =>
      s.attributes.config_entry_id
        ? entryIds.includes(s.attributes.config_entry_id)
        : s.attributes.area === device?.name,
    )
    .filter((s) => !(hasLatest && latestId && s.attributes.id === latestId))
    .map((s) => s.entity_id)
    .sort();

  const area = states[ents.accidents_30d]?.attributes || states[ents.accidents_7d]?.attributes || {};
  let zone;
  if (area.area_latitude != null && area.area_longitude != null) {
    let best = ZONE_MATCH_M;
    for (const s of Object.values(states)) {
      if (!s.entity_id.startsWith("zone.") || s.attributes?.passive) continue;
      const { latitude, longitude } = s.attributes || {};
      if (latitude == null || longitude == null) continue;
      const d = metres(area.area_latitude, area.area_longitude, latitude, longitude);
      if (d < best) {
        best = d;
        zone = s.entity_id;
      }
    }
  }
  return [...(zone ? [zone] : []), ...(hasLatest ? [ents.latest_accident] : []), ...pins];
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

const STYLE = `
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
  .list .d { text-align: right; font-weight: 600; white-space: nowrap; }
  .list .t { text-align: right; color: var(--secondary-text-color); white-space: nowrap; }
  .pic { display: block; flex: none; }
  .list .n { min-width: 0; }
  .addr { font-size: 0.85em; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis;
          white-space: nowrap; }
  .latest .what { display: flex; align-items: center; gap: 8px; margin: 2px 0; }
  .empty { color: var(--secondary-text-color); }
  .map { margin: 12px -4px 0; border-radius: 12px; overflow: hidden; }
  .map:empty { display: none; }
  .map > * { --ha-card-border-width: 0; --ha-card-box-shadow: none; --ha-card-border-radius: 12px; }
  .footer { margin-top: 10px; font-size: 0.7em; color: var(--secondary-text-color); }
`;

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
        <div id="top"></div><div class="map" id="map"></div><div id="rest"></div></ha-card>`;
    }
    const root = this.shadowRoot;
    root.getElementById("top").innerHTML = top;
    root.getElementById("rest").innerHTML = rest;
    root.querySelectorAll("#top [data-entity], #rest [data-entity]").forEach((el) => {
      el.addEventListener("click", () => this._moreInfo(el.dataset.entity));
    });
  }

  /** The built-in Map card inside this card, fed with the area's entities. */
  async _updateMap(entities) {
    const holder = this.shadowRoot.getElementById("map");
    if (!this._config.show_map || !entities.length) {
      holder.replaceChildren();
      this._mapKey = undefined;
      return;
    }
    const config = {
      type: "map",
      entities,
      auto_fit: true,
      fit_zones: true,
      aspect_ratio: this._config.map_aspect_ratio || "16:9",
      theme_mode: this._config.map_theme || "auto",
    };
    const key = JSON.stringify(config);
    if (key !== this._mapKey) {
      this._mapKey = key;
      if (!this._map) {
        try {
          const helpers = await window.loadCardHelpers?.();
          if (!helpers || this._mapKey !== key) return;
          this._map = helpers.createCardElement(config);
        } catch (_e) {
          return; // No map on Home Assistant versions without card helpers.
        }
      } else {
        this._map.setConfig(config);
      }
    }
    if (!this._map) return;
    this._map.hass = this._hass;
    if (this._map.parentNode !== holder) holder.replaceChildren(this._map);
  }

  _render() {
    if (!this._config || !this._hass) return;
    const hass = this._hass;
    const l = lang(hass);
    const deviceId = this._config.device_id || findAreas(hass)[0];
    const ents = deviceId ? discover(hass, deviceId) : {};
    if (!ents.accidents_7d) {
      this._paint(`<div class="empty">${esc(t(l, "no_device"))}</div>`);
      this._updateMap([]);
      return;
    }
    const s7 = this._state(ents.accidents_7d);
    const s30 = this._state(ents.accidents_30d);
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
            (i) => `${speciesPic(i.species)}
              <span class="n">${esc(i.species_name)} <span class="sub">(${esc(i.event_name)})</span>${this._config.show_address && i.address ? `<div class="addr">${esc(i.address)}</div>` : ""}</span>
              <span class="d">${esc(formatNumber(hass, i.distance_km, 1))} km</span>
              <span class="t">${esc(formatDateTime(hass, i.time))}</span>`,
          )
          .join("");
        body += `<div class="section"><div class="label">${esc(t(l, "recent"))}</div>
          <div class="list" data-entity="${esc(ents.accidents_30d)}">${rows}</div></div>`;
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
    this._updateMap(mapEntities(hass, deviceId, ents));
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
    {
      name: "map_aspect_ratio",
      selector: { select: { mode: "dropdown", options: ["16:9", "4:3", "1:1", "2:1"] } },
    },
  ];

  static labels = {
    en: { device_id: "Monitored area", title: "Title", show_list: "Show recent accidents", list_count: "Number of accidents", show_address: "Show addresses", show_map: "Show map", map_aspect_ratio: "Map shape" },
    fi: { device_id: "Seuranta-alue", title: "Otsikko", show_list: "Näytä viimeisimmät onnettomuudet", list_count: "Onnettomuuksien määrä", show_address: "Näytä osoitteet", show_map: "Näytä kartta", map_aspect_ratio: "Kartan muoto" },
    sv: { device_id: "Bevakat område", title: "Rubrik", show_list: "Visa senaste olyckor", list_count: "Antal olyckor", show_address: "Visa adresser", show_map: "Visa karta", map_aspect_ratio: "Kartans form" },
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
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => SrvaCardEditor.labels[l]?.[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => {
        this.dispatchEvent(
          new CustomEvent("config-changed", { detail: { config: ev.detail.value }, bubbles: true, composed: true }),
        );
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = SrvaCardEditor.schema;
    this._form.data = { show_list: true, list_count: 5, show_address: true, show_map: true, map_aspect_ratio: "16:9", ...this._config };
  }
}

if (!customElements.get("srva-card")) {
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
}
