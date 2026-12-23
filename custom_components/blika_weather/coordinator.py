"""Poll and cache forecasts for a single configured Blika station."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BlikaClient
from .const import CONF_OBSERVATION, CONF_STATION, DOMAIN, FORECAST_DAYS, UPDATE_INTERVAL
from .model import BlikaError, Hour, Observation, Station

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
        super().__init__(
            hass, _LOGGER, name=f"{DOMAIN}_{entry.data[CONF_STATION]['id']}",
            config_entry=entry, update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.station = Station(**entry.data[CONF_STATION])
        self.observation_id = entry.data.get(CONF_OBSERVATION)

    async def _async_update_data(self) -> BlikaData:
        today = datetime.now(UTC).date()
        hours: list[Hour] = []
        incomplete: list[str] = []
        for offset in range(FORECAST_DAYS):
            day = today + timedelta(days=offset)
            try:
                points = await self.client.hours(self.station.id, day)
            except BlikaError as exc:
                # Stop after an error rather than hit remaining days on a failing/rate-limited service.
                if not hours:
                    raise UpdateFailed(str(exc)) from exc
                _LOGGER.debug("Forecast truncated at %s: %s", day, exc)
                incomplete.extend((today + timedelta(days=i)).isoformat()
                                  for i in range(offset, FORECAST_DAYS))
                break
            if len(points) != 24:
                incomplete.append(day.isoformat())
            hours.extend(points)
        if not hours:
            raise UpdateFailed("Blika returned no usable forecast hours")

        # Observation failure must not prevent weather forecasts from updating.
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
