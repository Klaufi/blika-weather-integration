"""Poll and cache forecasts from the applicable Blika model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BlikaClient
from .configuration import effective_settings, entity_uid
from .const import CONF_OBSERVATION, CONF_STATION, DOMAIN, FORECAST_DAYS, MODEL_WN3, UPDATE_INTERVAL
from .model import BlikaError, Hour, Observation, Station, model_for_station

_LOGGER = logging.getLogger(__name__)


@dataclass
class BlikaData:
    hours: list[Hour]
    observation: Observation | None
    updated_at: datetime
    incomplete_dates: list[str]
    observation_error: bool


class BlikaCoordinator(DataUpdateCoordinator[BlikaData]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: BlikaClient) -> None:
        settings = effective_settings(entry.data, entry.options)
        self.client = client
        self.station = Station(**settings[CONF_STATION])
        self.observation_id = settings.get(CONF_OBSERVATION)
        self.entity_uid = entity_uid(entry.data)
        self.model = model_for_station(self.station.id)
        super().__init__(
            hass, _LOGGER, name=f"{DOMAIN}_{self.station.id}",
            config_entry=entry, update_interval=UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> BlikaData:
        now = datetime.now(UTC)
        today = now.date()
        hours: list[Hour] = []
        days = [today + timedelta(days=offset) for offset in range(FORECAST_DAYS)]
        if self.model == MODEL_WN3:
            for day in days:
                try:
                    hours.extend(await self.client.hours(self.station.id, day))
                except BlikaError as exc:
                    if not hours:
                        raise UpdateFailed(str(exc)) from exc
                    _LOGGER.debug("WN3 forecast truncated at %s: %s", day, exc)
                    break
        else:
            try:
                hours = [point for point in await self.client.legacy_hours(self.station.id)
                         if today <= point.time.date() <= days[-1]]
            except BlikaError as exc:
                raise UpdateFailed(str(exc)) from exc
            # The older feed can begin with the next forecast hour. Keep the still
            # valid current-hour point from our prior fetch, if one exists.
            current = now.replace(minute=0, second=0, microsecond=0)
            if not any(point.time == current for point in hours) and self.data:
                previous = next((p for p in self.data.hours if p.time == current), None)
                if previous:
                    hours.insert(0, previous)

        current = now.replace(minute=0, second=0, microsecond=0)
        if not any(point.time >= current for point in hours):
            raise UpdateFailed("Blika returned no usable current or future forecast hours")
        incomplete = [day.isoformat() for day in days if
                      len({p.time.hour for p in hours if p.time.date() == day}) != 24]

        observation = None
        obs_error = False
        if self.observation_id:
            try:
                observation = await self.client.observation(self.observation_id)
            except BlikaError as exc:
                obs_error = True
                _LOGGER.debug("Observation request failed: %s", exc)
            obs_error = obs_error or observation is None
        return BlikaData(hours, observation, datetime.now(UTC), incomplete, obs_error)
