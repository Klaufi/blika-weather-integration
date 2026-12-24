"""Independent forecast and observed-weather polling per location/source."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.device_registry import DeviceInfo, DeviceEntryType

from .api import BlikaClient
from .configuration import Location
from .const import DOMAIN, FORECAST_DAYS, MODEL_WN3, UPDATE_INTERVAL, OBS_UPDATE_INTERVAL
from .model import BlikaError, Hour, Observation, model_for_station, station_forecast_url

_LOGGER = logging.getLogger(__name__)


@dataclass
class BlikaData:
    hours: list[Hour]
    updated_at: datetime
    incomplete_dates: list[str]


class BlikaCoordinator(DataUpdateCoordinator[BlikaData]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: BlikaClient,
                 location: Location) -> None:
        self.client = client
        self.location = location
        self.station = location.station
        self.entity_uid = location.uid
        self.model = model_for_station(self.station.id)
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, location.uid)},
            name=f"Blika {self.station.search_name}",
            manufacturer="Blika",
            model="Weather forecast",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=station_forecast_url(self.station.id),
        )
        super().__init__(
            hass, _LOGGER, name=f"{DOMAIN}_forecast_{self.station.id}",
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
        return BlikaData(hours, datetime.now(UTC), incomplete)


class ObservationCoordinator(DataUpdateCoordinator[Observation]):
    """One ten-minute poll per distinct physical station, even for shared links."""
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: BlikaClient,
                 station_id: int) -> None:
        self.client = client
        self.station_id = station_id
        super().__init__(hass, _LOGGER, name=f"{DOMAIN}_observation_{station_id}",
                         config_entry=entry, update_interval=OBS_UPDATE_INTERVAL)

    async def _async_update_data(self) -> Observation:
        try:
            item = await self.client.observation(self.station_id)
        except BlikaError as exc:
            raise UpdateFailed(str(exc)) from exc
        if item is None:
            raise UpdateFailed(f"No valid measurements for station {self.station_id}")
        return item


@dataclass
class BlikaRuntime:
    forecasts: list[BlikaCoordinator]
    observations: dict[int, ObservationCoordinator]  # keyed by forecast location ID
    observations_enabled: bool
    mapping_available: bool
