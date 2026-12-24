"""Optional real observations, never replaced by model values."""
from datetime import UTC, datetime
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorDeviceClass, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, UnitOfPressure, UnitOfSpeed, DEGREE, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import BlikaCoordinator, ObservationCoordinator

DESCRIPTIONS = (
    SensorEntityDescription(key="temperature", translation_key="temperature",
                            device_class=SensorDeviceClass.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                            state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1),
    SensorEntityDescription(key="humidity", translation_key="humidity",
                            device_class=SensorDeviceClass.HUMIDITY, native_unit_of_measurement=PERCENTAGE,
                            state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1),
    SensorEntityDescription(key="pressure", translation_key="pressure",
                            device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE, native_unit_of_measurement=UnitOfPressure.HPA,
                            state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1),
    SensorEntityDescription(key="wind_speed", translation_key="wind_speed",
                            device_class=SensorDeviceClass.WIND_SPEED, native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
                            suggested_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
                            state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1),
    SensorEntityDescription(key="wind_gust", translation_key="wind_gust",
                            device_class=SensorDeviceClass.WIND_SPEED, native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
                            suggested_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
                            state_class=SensorStateClass.MEASUREMENT, suggested_display_precision=1),
    SensorEntityDescription(key="wind_bearing", translation_key="wind_bearing",
                            native_unit_of_measurement=DEGREE, icon="mdi:compass-outline", suggested_display_precision=0),
    SensorEntityDescription(key="observation_time", translation_key="observation_time",
                            device_class=SensorDeviceClass.TIMESTAMP),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    runtime = entry.runtime_data
    async_add_entities([
        BlikaObservationSensor(forecast, runtime.observations[forecast.station.id], description)
        for forecast in runtime.forecasts if forecast.station.id in runtime.observations
        for description in DESCRIPTIONS
    ])


class BlikaObservationSensor(CoordinatorEntity[ObservationCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = "Veðurathuganir í gegnum Blika (blika.is)"

    def __init__(self, forecast: BlikaCoordinator, coordinator: ObservationCoordinator,
                 description: SensorEntityDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._forecast = forecast
        self._attr_device_info = forecast.device_info
        self._attr_unique_id = f"{forecast.entity_uid}_obs_{coordinator.station_id}_{description.key}"

    @property
    def available(self) -> bool:
        observation = self.coordinator.data
        if not super().available or observation is None:
            return False
        if self.entity_description.key == "observation_time":
            # Report the last usable timestamp even when the measurement is stale.
            return True
        return observation.is_fresh(datetime.now(UTC)) and self.native_value is not None

    @property
    def native_value(self):
        observation = self.coordinator.data
        if observation is None:
            return None
        if self.entity_description.key == "observation_time":
            return observation.time
        if not observation.is_fresh(datetime.now(UTC)):
            return None
        return getattr(observation, self.entity_description.key, None)

    @property
    def extra_state_attributes(self):
        observation = self.coordinator.data
        return {
            "forecast_station_id": self._forecast.station.id,
            "observation_station_id": self.coordinator.station_id,
            "observation_station": observation.name if observation else None,
            "observed_at": observation.time.isoformat() if observation else None,
            "data_source": "observation",
        }
