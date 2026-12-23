"""A single searchable station picker for new and existing installations."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector

from .api import BlikaClient
from .configuration import effective_settings, entity_uid, new_entry_settings, observation_number, station_already_configured
from .const import CONF_ENTITY_UID, CONF_OBSERVATION, CONF_STATION, CONF_STATION_ID, DOMAIN
from .model import BlikaError, Observation, Station, station_options


class _StationForm:
    """Shared implementation; all supported flow types use the same selectors."""

    def __init__(self) -> None:
        super().__init__()
        self._catalog: dict[str, Station] | None = None
        self._station_options: list[dict[str, str]] = []
        self._station: Station | None = None
        self._observation: Observation | None = None
        self._selected_input: dict[str, Any] = {}
        self._editing_entry: ConfigEntry | None = None
        self._form_step = "user"

    @property
    def _client(self) -> BlikaClient:
        return BlikaClient(async_get_clientsession(self.hass))

    async def _station_form(self, user_input: dict[str, Any] | None, step: str, entry: ConfigEntry | None):
        self._editing_entry, self._form_step = entry, step
        current = effective_settings(entry.data, entry.options) if entry else {}
        previous_station = current.get(CONF_STATION, {})
        previous_observation = current.get(CONF_OBSERVATION)
        errors = {}
        if self._catalog is None:
            try:
                stations = await self._client.catalog()
            except BlikaError:
                # A submit on this empty retry form requests the catalogue again.
                return self.async_show_form(step_id=step, data_schema=vol.Schema({}),
                                            errors={"base": "cannot_connect"})
            self._catalog = {str(s.id): s for s in stations}
            if previous_station and str(previous_station["id"]) not in self._catalog:
                # Do not strand an existing configuration if the provider removes its catalogue row.
                saved = Station(**previous_station)
                self._catalog[str(saved.id)] = saved
            self._station_options = station_options(list(self._catalog.values()))

        if user_input and CONF_STATION_ID in user_input:
            self._selected_input = user_input
            self._station = self._catalog.get(str(user_input[CONF_STATION_ID]))
            self._observation = None
            if self._station is None:
                errors[CONF_STATION_ID] = "invalid_station"
            elif station_already_configured(self.hass.config_entries.async_entries(DOMAIN),
                                            self._station.id, entry.entry_id if entry else None):
                errors[CONF_STATION_ID] = "already_configured"
            else:
                try:
                    obs_id = observation_number(user_input.get(CONF_OBSERVATION))
                except ValueError:
                    errors[CONF_OBSERVATION] = "invalid_observation"
                else:
                    try:
                        valid_forecast = await self._client.validate_forecast(self._station.id)
                    except BlikaError:
                        errors["base"] = "cannot_connect"
                    else:
                        if not valid_forecast:
                            errors[CONF_STATION_ID] = "no_forecast"
                        elif obs_id is None:
                            return await self._finish(None)
                        elif self._station.id == previous_station.get("id") and obs_id == previous_observation:
                            # An unchanged observation station need not be re-confirmed.
                            return await self._finish(obs_id)
                        else:
                            try:
                                self._observation = await self._client.observation(obs_id)
                            except BlikaError:
                                errors[CONF_OBSERVATION] = "observation_unavailable"
                            else:
                                if self._observation is None:
                                    errors[CONF_OBSERVATION] = "invalid_observation"
                                else:
                                    return await self.async_step_confirm_observation()

        suggested = {}
        if previous_station:
            suggested[CONF_STATION_ID] = str(previous_station["id"])
        if previous_observation is not None:
            suggested[CONF_OBSERVATION] = str(previous_observation)
        suggested.update(self._selected_input)
        schema = vol.Schema({
            vol.Required(CONF_STATION_ID): SelectSelector(SelectSelectorConfig(
                options=self._station_options, mode=SelectSelectorMode.DROPDOWN,
            )),
            vol.Optional(CONF_OBSERVATION): TextSelector(),
        })
        return self.async_show_form(step_id=step,
                                    data_schema=self.add_suggested_values_to_schema(schema, suggested),
                                    errors=errors)

    async def async_step_confirm_observation(self, user_input: dict[str, Any] | None = None):
        assert self._station is not None and self._observation is not None
        if user_input is not None:
            if user_input.get("confirm"):
                return await self._finish(self._observation.id)
            self._observation = None
            return await self._station_form(None, self._form_step, self._editing_entry)
        observation = self._observation
        return self.async_show_form(
            step_id="confirm_observation",
            description_placeholders={
                "forecast": self._station.label,
                "observation": f"{observation.name} (#{observation.id})",
                "observed_at": observation.time.isoformat(),
            },
            data_schema=vol.Schema({vol.Required("confirm", default=False): bool}),
        )

    def _settings(self, observation_id: int | None) -> dict[str, Any]:
        assert self._station is not None
        return {CONF_STATION: self._station.to_dict(), CONF_OBSERVATION: observation_id}


class BlikaConfigFlow(_StationForm, ConfigFlow, domain=DOMAIN):
    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry):
        return BlikaOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        return await self._station_form(user_input, "user", None)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        return await self._station_form(user_input, "reconfigure", self._get_reconfigure_entry())

    async def _finish(self, observation_id: int | None):
        assert self._station is not None
        # Check again after the observation confirmation or concurrent config flows.
        if station_already_configured(self.hass.config_entries.async_entries(DOMAIN), self._station.id,
                                      self._editing_entry.entry_id if self._editing_entry else None):
            return self.async_abort(reason="already_configured")
        title = f"Blika {self._station.search_name}"
        if self._editing_entry is not None:
            return self.async_update_reload_and_abort(
                self._editing_entry, title=title,
                data_updates={**self._settings(observation_id), CONF_ENTITY_UID: entity_uid(self._editing_entry.data)},
                options={}, reload_even_if_entry_is_unchanged=False,
            )
        instance_id, data = new_entry_settings(self._station, observation_id)
        await self.async_set_unique_id(instance_id)
        return self.async_create_entry(title=title, data=data)


class BlikaOptionsFlow(_StationForm, OptionsFlowWithReload):
    """The Configure button opens the same searchable picker, saving options in place."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        return await self._station_form(user_input, "init", self.config_entry)

    async def _finish(self, observation_id: int | None):
        assert self._station is not None
        if station_already_configured(self.hass.config_entries.async_entries(DOMAIN),
                                      self._station.id, self.config_entry.entry_id):
            return self.async_abort(reason="already_configured")
        self.hass.config_entries.async_update_entry(
            self.config_entry, title=f"Blika {self._station.search_name}"
        )
        # OptionsFlowWithReload automatically reloads only when options change.
        # The entry and its weather entity retain their original stable identities.
        return self.async_create_entry(title="", data=self._settings(observation_id))
