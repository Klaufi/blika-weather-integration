"""Searchable multi-location setup, Configure, and Reconfigure."""
from __future__ import annotations

from typing import Any
from uuid import uuid4
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from .api import BlikaClient
from .configuration import configured_station_ids, effective_settings, group_title, locations_from_settings, updated_locations
from .const import CONF_ENABLE_OBSERVATIONS, CONF_LOCATIONS, CONF_STATION_IDS, CONF_OTHER_STATION_IDS, DOMAIN, MAX_LOCATIONS
from .model import BlikaError, Station, station_option_groups


class _StationForm:
    def __init__(self) -> None:
        super().__init__()
        self._catalog: dict[str, Station] | None = None
        self._station_options: list[dict[str, str]] = []
        self._other_options: list[dict[str, str]] = []
        self._selected_input: dict[str, Any] = {}

    @property
    def _client(self) -> BlikaClient:
        return BlikaClient(async_get_clientsession(self.hass))

    async def _station_form(self, user_input: dict[str, Any] | None, step: str, entry: ConfigEntry | None):
        current = effective_settings(entry.data, entry.options) if entry else {
            CONF_LOCATIONS: [], CONF_ENABLE_OBSERVATIONS: False}
        old = locations_from_settings(current)
        errors = {}
        placeholders = {"problem": ""}
        client = self._client
        if self._catalog is None:
            try:
                stations = await client.catalog()
            except BlikaError:
                return self.async_show_form(step_id=step, data_schema=vol.Schema({}),
                                            description_placeholders=placeholders, errors={"base": "cannot_connect"})
            self._catalog = {str(s.id): s for s in stations}
            for location in old:
                self._catalog.setdefault(str(location.station.id), location.station)
            try:
                links = await client.observation_mapping()
            except BlikaError:
                links = {}
            self._station_options, self._other_options = station_option_groups(list(self._catalog.values()), links)

        used = configured_station_ids(self.hass.config_entries.async_entries(DOMAIN),
                                      entry.entry_id if entry else None)
        if user_input is not None and (CONF_STATION_IDS in user_input or CONF_OTHER_STATION_IDS in user_input):
            town_ids = user_input.get(CONF_STATION_IDS, [])
            other_ids = user_input.get(CONF_OTHER_STATION_IDS, [])
            self._selected_input = {**user_input, CONF_STATION_IDS: town_ids, CONF_OTHER_STATION_IDS: other_ids}
            error_field = CONF_OTHER_STATION_IDS if other_ids and not town_ids else CONF_STATION_IDS
            ids = town_ids + other_ids if isinstance(town_ids, list) and isinstance(other_ids, list) else []
            if not ids or any(not isinstance(sid, str) for sid in ids) or len(set(ids)) != len(ids) or any(
                sid not in self._catalog for sid in ids
            ):
                errors[error_field] = "invalid_station"
            elif len(ids) > MAX_LOCATIONS:
                errors[error_field] = "too_many_locations"
            else:
                selected = [self._catalog[sid] for sid in ids]
                duplicates = [s.label for s in selected if s.id in used]
                if duplicates:
                    errors[error_field] = "already_configured"
                    placeholders["problem"] = ", ".join(duplicates)
                else:
                    # Only new locations need validation. A temporary failure at
                    # an existing station must not prevent changing other settings.
                    old_ids = {loc.station.id for loc in old}
                    new = [s for s in selected if s.id not in old_ids]
                    # Sequential per location; client also bounds the HTTP concurrency.
                    unavailable, failed = [], []
                    for station in new:
                        try:
                            if not await client.validate_forecast(station.id):
                                unavailable.append(station.label)
                        except BlikaError:
                            failed.append(station.label)
                    if failed:
                        errors["base"] = "forecast_connection_failed"
                        placeholders["problem"] = ", ".join(failed)
                    elif unavailable:
                        errors[error_field] = "no_forecast"
                        placeholders["problem"] = ", ".join(unavailable)
                    else:
                        locations = updated_locations(old, selected)
                        # Recheck for another config flow completed during validation.
                        used = configured_station_ids(self.hass.config_entries.async_entries(DOMAIN),
                                                      entry.entry_id if entry else None)
                        if any(loc.station.id in used for loc in locations):
                            return self.async_abort(reason="already_configured")
                        settings = {
                            CONF_LOCATIONS: [loc.to_dict() for loc in locations],
                            CONF_ENABLE_OBSERVATIONS: bool(user_input.get(CONF_ENABLE_OBSERVATIONS, False)),
                        }
                        return await self._finish(entry, settings, group_title(locations))

        town_values = {option["value"] for option in self._station_options}
        saved_ids = [str(loc.station.id) for loc in old]
        suggested = {
            CONF_STATION_IDS: [sid for sid in saved_ids if sid in town_values],
            CONF_OTHER_STATION_IDS: [sid for sid in saved_ids if sid not in town_values],
            CONF_ENABLE_OBSERVATIONS: current[CONF_ENABLE_OBSERVATIONS],
        }
        suggested.update(self._selected_input)
        schema = vol.Schema({
            vol.Optional(CONF_STATION_IDS, default=list): SelectSelector(SelectSelectorConfig(
                options=self._station_options, mode=SelectSelectorMode.DROPDOWN, multiple=True,
            )),
            vol.Optional(CONF_OTHER_STATION_IDS, default=list): SelectSelector(SelectSelectorConfig(
                options=self._other_options, mode=SelectSelectorMode.DROPDOWN, multiple=True,
            )),
            vol.Required(CONF_ENABLE_OBSERVATIONS, default=False): bool,
        })
        return self.async_show_form(step_id=step,
                                    data_schema=self.add_suggested_values_to_schema(schema, suggested),
                                    description_placeholders=placeholders, errors=errors)


class BlikaConfigFlow(_StationForm, ConfigFlow, domain=DOMAIN):
    VERSION = 3

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry):
        return BlikaOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        return await self._station_form(user_input, "user", None)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        return await self._station_form(user_input, "reconfigure", self._get_reconfigure_entry())

    async def _finish(self, entry, settings, title):
        if entry is not None:
            return self.async_update_reload_and_abort(
                entry, title=title, data_updates=settings,
                options={}, reload_even_if_entry_is_unchanged=False,
            )
        await self.async_set_unique_id(uuid4().hex)
        return self.async_create_entry(title=title, data=settings)


class BlikaOptionsFlow(_StationForm, OptionsFlowWithReload):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        return await self._station_form(user_input, "init", self.config_entry)

    async def _finish(self, entry, settings, title):
        self.hass.config_entries.async_update_entry(entry, title=title)
        return self.async_create_entry(title="", data=settings)
