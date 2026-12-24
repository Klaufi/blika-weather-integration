"""Standard Home Assistant weather entity: current, hourly and daily forecasts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.weather import Forecast, WeatherEntity, WeatherEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength, UnitOfPressure, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, MODEL_LEGACY
from .coordinator import BlikaCoordinator, BlikaRuntime
from .model import condition, daily_forecasts, display_hour, is_night, station_forecast_url


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([BlikaWeather(c, entry.runtime_data) for c in entry.runtime_data.forecasts])


class BlikaWeather(CoordinatorEntity[BlikaCoordinator], WeatherEntity):
    """One entity per chosen forecast point."""

    _attr_has_entity_name = False
    _attr_attribution = ATTRIBUTION
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.METERS_PER_SECOND
    _attr_native_precipitation_unit = UnitOfLength.MILLIMETERS
    _attr_supported_features = WeatherEntityFeature.FORECAST_DAILY | WeatherEntityFeature.FORECAST_HOURLY

    def __init__(self, coordinator: BlikaCoordinator, runtime: BlikaRuntime) -> None:
        super().__init__(coordinator)
        self._runtime = runtime
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = coordinator.entity_uid
        self._attr_name = f"Blika {coordinator.station.search_name}"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Advance current-hour model weather from cached data even if hourly
        # polling is not aligned with the exact beginning of the hour.
        self.async_on_remove(async_track_utc_time_change(
            self.hass, self._async_hour_changed, minute=0, second=5
        ))

    @callback
    def _async_hour_changed(self, _now: datetime) -> None:
        self._handle_coordinator_update()

    @property
    def _hour(self):
        data = self.coordinator.data
        return display_hour(data.hours, datetime.now(UTC),
                            allow_next=self.coordinator.model == MODEL_LEGACY) if data else None

    def _value(self, field: str):
        # Weather entity is always model data. All observations remain separate.
        return getattr(self._hour, field, None)

    @property
    def condition(self) -> str | None:
        hour = self._hour
        return condition(hour.symbol, nighttime=is_night(hour.time, self.coordinator.station)) if hour else None

    @property
    def native_temperature(self) -> float | None:
        return self._value("temperature")

    @property
    def humidity(self) -> float | None:
        return self._value("humidity")

    @property
    def native_pressure(self) -> float | None:
        return self._value("pressure")

    @property
    def native_wind_speed(self) -> float | None:
        return self._value("wind_speed")

    @property
    def native_wind_gust_speed(self) -> float | None:
        return self._value("wind_gust")

    @property
    def wind_bearing(self) -> float | None:
        return self._value("wind_bearing")

    @property
    def cloud_coverage(self) -> float | None:
        return self._hour.cloud if self._hour else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data, station = self.coordinator.data, self.coordinator.station
        hour = self._hour
        source = self._runtime.observations.get(station.id)
        current = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        forecast_source = ("forecast_next_hour" if hour and hour.time > current
                           else "forecast" if hour else "unavailable")
        return {
            "forecast_station_id": station.id,
            "forecast_station": station.search_name,
            "forecast_url": station_forecast_url(station.id),
            "forecast_today_url": station_forecast_url(station.id, current.date()),
            "forecast_model": self.coordinator.model,
            "forecast_resolution_km": hour.resolution_km if hour else None,
            "current_data_source": forecast_source,
            "condition_data_source": forecast_source,
            "forecast_model_run": hour.run.isoformat() if hour and hour.run else None,
            "forecast_valid_at": hour.time.isoformat() if hour else None,
            "forecast_symbol": hour.symbol if hour else None,
            "observation_station_id": source.station_id if source else None,
            "observation_status": (
                "separate_sensors" if source else "not_configured" if not self._runtime.observations_enabled
                else "mapping_unavailable" if not self._runtime.mapping_available else "no_link"),
            "last_fetch": data.updated_at.isoformat() if data else None,
            "incomplete_forecast_dates": data.incomplete_dates if data else [],
        }

    async def async_forecast_hourly(self) -> list[Forecast] | None:
        now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        if not self.coordinator.last_update_success or self.coordinator.data is None:
            return None
        return [hour.forecast(self.coordinator.station) for hour in self.coordinator.data.hours
                if hour.time >= now]

    async def async_forecast_daily(self) -> list[Forecast] | None:
        if not self.coordinator.last_update_success or self.coordinator.data is None:
            return None
        return daily_forecasts(self.coordinator.data.hours, datetime.now(UTC))

    @callback
    def _handle_coordinator_update(self) -> None:
        super()._handle_coordinator_update()
        self.hass.async_create_task(self.async_update_listeners(None))
