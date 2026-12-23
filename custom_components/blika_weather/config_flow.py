"""Set up a station by name or forecast ID, with optional observed conditions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from .api import BlikaClient
from .const import CONF_OBSERVATION, CONF_STATION, DOMAIN
from .model import BlikaError, Observation, Station, search_stations

SEARCH = "search"
STATION_ID = "station_id"
RESEARCH = "__search_again__"


class BlikaConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self.catalog: list[Station] | None = None
        self.matches: list[Station] = []
        self.station: Station | None = None
        self.observation: Observation | None = None
        self.query = ""

    @property
    def client(self) -> BlikaClient:
        return BlikaClient(async_get_clientsession(self.hass))

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            self.query = user_input[SEARCH].strip()
            if not self.query:
                errors[SEARCH] = "no_results"
            else:
                try:
                    if self.catalog is None:
                        self.catalog = await self.client.catalog()
                    self.matches = search_stations(self.catalog, self.query)
                except BlikaError:
                    errors["base"] = "cannot_connect"
                else:
                    if not self.matches:
                        errors[SEARCH] = "no_results"
                    else:
                        return await self.async_step_select_station()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(SEARCH, default=self.query): str}),
            errors=errors,
        )

    async def async_step_select_station(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            if user_input[STATION_ID] == RESEARCH:
                return await self.async_step_user()
            self.station = next((s for s in self.matches if str(s.id) == user_input[STATION_ID]), None)
            if self.station is None:
                errors[STATION_ID] = "no_results"
            else:
                await self.async_set_unique_id(str(self.station.id))
                self._abort_if_unique_id_configured()
                try:
                    # Verify the selected location actually has forecast data.
                    today = datetime.now(UTC).date()
                    points = await self.client.hours(self.station.id, today)
                    if not points:
                        points = await self.client.hours(self.station.id, today + timedelta(days=1))
                except BlikaError:
                    errors["base"] = "cannot_connect"
                else:
                    if points:
                        return await self.async_step_observation()
                    errors["base"] = "no_forecast"
        options = [{"value": str(s.id), "label": s.label} for s in self.matches]
        options.append({"value": RESEARCH, "label": "↩ Search again / Leita aftur"})
        return self.async_show_form(
            step_id="select_station",
            description_placeholders={"search": self.query},
            data_schema=vol.Schema({vol.Required(STATION_ID): SelectSelector(
                SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
            )}),
            errors=errors,
        )

    async def async_step_observation(self, user_input: dict[str, Any] | None = None):
        assert self.station is not None
        errors = {}
        if user_input is not None:
            value = str(user_input.get(CONF_OBSERVATION, "")).strip()
            if not value:
                return self._finish()
            if not value.isascii() or not value.isdecimal() or len(value) > 9 or not 0 < int(value) < 1_000_000_000:
                errors[CONF_OBSERVATION] = "invalid_observation"
            else:
                try:
                    self.observation = await self.client.observation(int(value))
                except BlikaError:
                    errors["base"] = "cannot_connect"
                else:
                    if self.observation is None:
                        errors[CONF_OBSERVATION] = "invalid_observation"
                    else:
                        return await self.async_step_confirm_observation()
        return self.async_show_form(
            step_id="observation",
            description_placeholders={"station": self.station.label},
            data_schema=vol.Schema({vol.Optional(CONF_OBSERVATION): str}),
            errors=errors,
        )

    async def async_step_confirm_observation(self, user_input: dict[str, Any] | None = None):
        assert self.station is not None and self.observation is not None
        if user_input is not None:
            if user_input["confirm"]:
                return self._finish(self.observation.id)
            self.observation = None
            return await self.async_step_observation()
        obs = self.observation
        return self.async_show_form(
            step_id="confirm_observation",
            description_placeholders={
                "forecast": self.station.label,
                "observation": f"{obs.name} (#{obs.id})",
                "observed_at": obs.time.isoformat(),
            },
            data_schema=vol.Schema({vol.Required("confirm", default=False): bool}),
        )

    def _finish(self, observation_id: int | None = None):
        assert self.station is not None
        return self.async_create_entry(
            title=f"Blika {self.station.search_name}",
            data={CONF_STATION: self.station.to_dict(), CONF_OBSERVATION: observation_id},
        )
