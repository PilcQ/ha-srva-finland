"""Config flow for the SRVA Finland integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    LocationSelector,
    LocationSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .const import (
    CONF_MAP_DAYS,
    CONF_MML_API_KEY,
    CONF_RADIUS,
    CONF_RISK_THRESHOLD,
    CONF_SPECIES,
    DEFAULT_MAP_DAYS,
    DEFAULT_RADIUS_KM,
    DEFAULT_RISK_THRESHOLD,
    DEFAULT_SPECIES,
    DOMAIN,
)
from .coordinator import SrvaConfigEntry

MIN_RADIUS_KM = 1
MAX_RADIUS_KM = 100


def _schema(defaults: dict[str, Any], *, with_name: bool) -> vol.Schema:
    fields: dict[Any, Any] = {}
    if with_name:
        fields[vol.Required(CONF_NAME, default=defaults[CONF_NAME])] = TextSelector()
    fields.update(
        {
            vol.Required(
                CONF_LOCATION,
                default={
                    CONF_LATITUDE: defaults[CONF_LATITUDE],
                    CONF_LONGITUDE: defaults[CONF_LONGITUDE],
                    CONF_RADIUS: defaults[CONF_RADIUS] * 1000,
                },
            ): LocationSelector(LocationSelectorConfig(radius=True, icon="mdi:paw")),
            vol.Required(CONF_SPECIES, default=defaults[CONF_SPECIES]): SelectSelector(
                SelectSelectorConfig(
                    options=list(DEFAULT_SPECIES),
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                    translation_key=CONF_SPECIES,
                )
            ),
            vol.Required(CONF_MAP_DAYS, default=defaults[CONF_MAP_DAYS]): NumberSelector(
                NumberSelectorConfig(min=1, max=30, step=1, mode=NumberSelectorMode.SLIDER)
            ),
            vol.Required(
                CONF_RISK_THRESHOLD, default=defaults[CONF_RISK_THRESHOLD]
            ): NumberSelector(
                NumberSelectorConfig(min=1, max=50, step=1, mode=NumberSelectorMode.BOX)
            ),
            # A suggested value, not a default: a default would come back when the key is cleared.
            vol.Optional(
                CONF_MML_API_KEY,
                description={"suggested_value": defaults.get(CONF_MML_API_KEY, "")},
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        }
    )
    return vol.Schema(fields)


def _options(user_input: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Validate the form; return (options, errors)."""
    errors: dict[str, str] = {}
    loc = user_input[CONF_LOCATION]
    radius_m = loc.get(CONF_RADIUS)
    radius_km = round(float(DEFAULT_RADIUS_KM * 1000 if radius_m is None else radius_m) / 1000, 1)
    if not MIN_RADIUS_KM <= radius_km <= MAX_RADIUS_KM:
        errors[CONF_LOCATION] = "invalid_radius"
    if not user_input.get(CONF_SPECIES):
        errors[CONF_SPECIES] = "no_species"
    return (
        {
            CONF_LATITUDE: round(float(loc[CONF_LATITUDE]), 5),
            CONF_LONGITUDE: round(float(loc[CONF_LONGITUDE]), 5),
            CONF_RADIUS: radius_km,
            CONF_SPECIES: list(user_input.get(CONF_SPECIES, [])),
            CONF_MAP_DAYS: int(user_input[CONF_MAP_DAYS]),
            CONF_RISK_THRESHOLD: int(user_input[CONF_RISK_THRESHOLD]),
            CONF_MML_API_KEY: str(user_input.get(CONF_MML_API_KEY) or "").strip(),
        },
        errors,
    )


def _unique_id(options: dict[str, Any]) -> str:
    """One area per place."""
    return f"{options[CONF_LATITUDE]:.3f},{options[CONF_LONGITUDE]:.3f}"


class SrvaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up one monitored area."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = {
            CONF_NAME: self.hass.config.location_name or "Koti",
            CONF_LATITUDE: self.hass.config.latitude,
            CONF_LONGITUDE: self.hass.config.longitude,
            CONF_RADIUS: DEFAULT_RADIUS_KM,
            CONF_SPECIES: list(DEFAULT_SPECIES),
            CONF_MAP_DAYS: DEFAULT_MAP_DAYS,
            CONF_RISK_THRESHOLD: DEFAULT_RISK_THRESHOLD,
            # Offer the API key of an area that is already set up.
            CONF_MML_API_KEY: next(
                (
                    e.options[CONF_MML_API_KEY]
                    for e in self._async_current_entries()
                    if e.options.get(CONF_MML_API_KEY)
                ),
                "",
            ),
        }
        if self._async_current_entries():
            # A second area defaults to a new name, not the home location's.
            defaults[CONF_NAME] = "Mökki" if self.hass.config.language == "fi" else "Area"
        if user_input is not None:
            options, errors = _options(user_input)
            if not errors:
                await self.async_set_unique_id(_unique_id(options))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=str(user_input[CONF_NAME]).strip() or defaults[CONF_NAME],
                    data={},
                    options=options,
                )
            defaults.update(options, **{CONF_NAME: user_input[CONF_NAME]})
        return self.async_show_form(
            step_id="user", data_schema=_schema(defaults, with_name=True), errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Rename or move an area. Entities keep their ids and history."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        defaults = {**entry.options, CONF_NAME: entry.title}
        if user_input is not None:
            options, errors = _options(user_input)
            if not errors:
                unique_id = _unique_id(options)
                await self.async_set_unique_id(unique_id)
                if unique_id != entry.unique_id:
                    self._abort_if_unique_id_configured()
                self.hass.config_entries.async_update_entry(
                    entry,
                    title=str(user_input[CONF_NAME]).strip() or entry.title,
                    unique_id=unique_id,
                    options=options,
                )
                # A loaded entry reloads through its update listener.
                if not entry.update_listeners:
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason="reconfigure_successful")
            defaults.update(options, **{CONF_NAME: user_input[CONF_NAME]})
        return self.async_show_form(
            step_id="reconfigure", data_schema=_schema(defaults, with_name=True), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: SrvaConfigEntry) -> OptionsFlow:
        return SrvaOptionsFlow()


class SrvaOptionsFlow(OptionsFlow):
    """Change the location, radius, species and thresholds of an area."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        defaults = dict(self.config_entry.options)
        if user_input is not None:
            options, errors = _options(user_input)
            entry = self.config_entry
            unique_id = _unique_id(options)
            if not errors and any(
                other.unique_id == unique_id
                for other in self.hass.config_entries.async_entries(DOMAIN)
                if other.entry_id != entry.entry_id
            ):
                errors[CONF_LOCATION] = "already_configured"
            if not errors:
                # The unique id follows the place, so the old place can be added again.
                self.hass.config_entries.async_update_entry(
                    entry, unique_id=unique_id, options=options
                )
                return self.async_create_entry(data=options)
            defaults.update(options)
        return self.async_show_form(
            step_id="init", data_schema=_schema(defaults, with_name=False), errors=errors
        )
