"""Exercise real runtime and entity logic using an offline Home Assistant interface mock."""
import importlib
import sys
import types
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from test_blika import AKUREYRI, raw_hour
from test_config_flow import module
from blika_under_test.configuration import Location
from blika_under_test.model import BlikaError, Observation, Station, parse_hours

HUSAVIK = Station(81, "Húsavík", "Húsavík", 66.04, -17.34, 99)
DALVIK = Station(90, "Dalvík", "Dalvík", 65.97, -18.53, 99)  # synthetic ID for offline tests

class UpdateFailed(Exception):
    pass

class Coordinator:
    @classmethod
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, hass, logger, **kwargs):
        self.data = None
        self.last_update_success = True
        self.update_interval = kwargs["update_interval"]
        self.hass = hass

    async def async_refresh(self):
        try:
            self.data = await self._async_update_data()
        except UpdateFailed:
            self.last_update_success = False
        else:
            self.last_update_success = True

class CoordinatorEntity:
    @classmethod
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return self.coordinator.last_update_success

class WeatherEntity:
    pass

class SensorEntity:
    pass

def namespace(*keys):
    return types.SimpleNamespace(**{k:k for k in keys})

def description(**kwargs):
    return types.SimpleNamespace(**kwargs)

class Registry:
    def __init__(self, entries=()):
        self.entries = list(entries)
        self.removed = []

    def async_remove(self, entity_id):
        self.removed.append(entity_id)

    def async_remove_device(self, device_id):
        self.removed.append(device_id)

def load_runtime():
    mock = {
        "homeassistant": module("homeassistant"),
        "homeassistant.config_entries": module("homeassistant.config_entries", ConfigEntry=object),
        "homeassistant.const": module("homeassistant.const", Platform=namespace("WEATHER","SENSOR"),
            UnitOfLength=namespace("MILLIMETERS"), UnitOfTemperature=namespace("CELSIUS"),
            UnitOfPressure=namespace("HPA"), UnitOfSpeed=namespace("METERS_PER_SECOND"), DEGREE="°", PERCENTAGE="%"),
        "homeassistant.core": module("homeassistant.core", HomeAssistant=object, callback=lambda f:f),
        "homeassistant.helpers": module("homeassistant.helpers"),
        "homeassistant.helpers.aiohttp_client": module("homeassistant.helpers.aiohttp_client",async_get_clientsession=lambda hass:None),
        "homeassistant.helpers.device_registry": module("homeassistant.helpers.device_registry",
            DeviceInfo=lambda **kw:kw, DeviceEntryType=namespace("SERVICE"),async_get=lambda hass:hass.devices,
            async_entries_for_config_entry=lambda registry,entry_id:list(registry.entries)),
        "homeassistant.helpers.entity_registry": module("homeassistant.helpers.entity_registry",
            async_get=lambda hass:hass.entities, async_entries_for_config_entry=lambda registry,entry_id:list(registry.entries)),
        "homeassistant.helpers.update_coordinator": module("homeassistant.helpers.update_coordinator",
            DataUpdateCoordinator=Coordinator, CoordinatorEntity=CoordinatorEntity, UpdateFailed=UpdateFailed),
        "homeassistant.helpers.entity_platform": module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object),
        "homeassistant.helpers.event": module("homeassistant.helpers.event", async_track_utc_time_change=lambda *args,**kwargs:None),
        "homeassistant.components": module("homeassistant.components"),
        "homeassistant.components.weather": module("homeassistant.components.weather",
            Forecast=dict,WeatherEntity=WeatherEntity,
            WeatherEntityFeature=types.SimpleNamespace(FORECAST_DAILY=1,FORECAST_HOURLY=2)),
        "homeassistant.components.sensor": module("homeassistant.components.sensor",
            SensorEntity=SensorEntity, SensorEntityDescription=description,
            SensorDeviceClass=namespace("TEMPERATURE","HUMIDITY","ATMOSPHERIC_PRESSURE","WIND_SPEED","TIMESTAMP"),
            SensorStateClass=namespace("MEASUREMENT")),
    }
    with patch.dict(sys.modules,mock):
        runtime = importlib.import_module("blika_under_test.__init__")
        weather = importlib.import_module("blika_under_test.weather")
        sensor = importlib.import_module("blika_under_test.sensor")
    return runtime, weather, sensor

runtime_module, weather_module, sensor_module = load_runtime()

class Entries:
    def async_update_entry(self, entry, **kwargs):
        for key,val in kwargs.items():
            setattr(entry,key,val)
    async_forward_entry_setups = AsyncMock()
    async_unload_platforms = AsyncMock(return_value=True)

def entry_for(stations, enabled=True):
    return types.SimpleNamespace(entry_id="test", version=3, options={},
           data={"locations":[Location(s,f"uid_{s.id}").to_dict() for s in stations],"enable_observations":enabled})

def hass_for():
    return types.SimpleNamespace(config_entries=Entries(),entities=Registry(),devices=Registry())

def make_observation(station_id, *, when=None, temperature=9.0, wind_speed=1.0):
    return Observation(station_id,"Measurement",when or datetime.now(UTC),temperature,80.0,981.0,wind_speed,180.0,3.0,None,None)

def make_hours(station_id, day):
    now = datetime.now(UTC)
    return parse_hours([raw_hour(h,stodid=station_id,t2=2.0,dags_spar=f"{day.isoformat()}T{h:02d}:00:00")
                        for h in range(24)],station_id,day)

class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    def client(self):
        async def legacy(station_id):
            return make_hours(station_id,datetime.now(UTC).date())
        async def daily(station_id,day):
            return make_hours(station_id,day)
        async def observation(station_id):
            return make_observation(station_id)
        return types.SimpleNamespace(hours=AsyncMock(side_effect=daily),legacy_hours=AsyncMock(side_effect=legacy),
            observation_mapping=AsyncMock(return_value={26:3471,81:3696}),
            observation=AsyncMock(side_effect=observation))

    async def setup(self,entry,hass,client):
        with patch.object(runtime_module,"BlikaClient",return_value=client):
            self.assertTrue(await runtime_module.async_setup_entry(hass,entry))

    async def test_three_forecasts_and_two_observation_sources(self):
        entry,hass,client=entry_for([AKUREYRI,DALVIK,HUSAVIK]),hass_for(),self.client()
        await self.setup(entry,hass,client)
        runtime=entry.runtime_data
        self.assertEqual(len(runtime.forecasts),3)
        self.assertEqual(set(runtime.observations),{26,81})
        self.assertEqual(client.observation.await_count,2)
        self.assertEqual(client.legacy_hours.await_count,2)
        cards=[]
        await weather_module.async_setup_entry(hass,entry,cards.extend)
        self.assertEqual(len(cards),3)
        self.assertTrue(all(c.native_temperature==2.0 for c in cards))
        self.assertTrue(all(c.extra_state_attributes["current_data_source"]=="forecast" for c in cards))
        sensors=[]
        await sensor_module.async_setup_entry(hass,entry,sensors.extend)
        self.assertEqual(len(sensors),14)
        self.assertEqual(len({s._attr_unique_id for s in sensors}),14)
        temps=[s for s in sensors if s.entity_description.key=="temperature"]
        self.assertTrue(all(s.native_value==9.0 for s in temps))
        self.assertTrue(all(s.coordinator.update_interval==timedelta(minutes=10) for s in sensors))

    async def test_station_urls_use_forecast_ids_and_current_icelandic_date(self):
        entry,hass,client=entry_for([AKUREYRI,HUSAVIK]),hass_for(),self.client()
        await self.setup(entry,hass,client)
        cards=[]
        await weather_module.async_setup_entry(hass,entry,cards.extend)
        for card, station_id in zip(cards, (26, 81)):
            base = f"https://www.blika.is/spa/{station_id}"
            self.assertEqual(card.coordinator.device_info["configuration_url"], base)
            for date, suffix in (
                (datetime(2026,12,31,23,59,tzinfo=UTC), "/2026/12/31"),
                (datetime(2027,1,1,0,0,tzinfo=UTC), "/2027/1/1"),
            ):
                with patch.object(weather_module, "datetime", wraps=datetime) as clock:
                    clock.now.return_value = date
                    attrs = card.extra_state_attributes
                    self.assertEqual(attrs["forecast_url"], base)
                    self.assertEqual(attrs["forecast_today_url"], base + suffix)
                    self.assertEqual(attrs["forecast_station_id"], station_id)

    async def test_wind_sensors_suggest_meters_per_second_without_scaling(self):
        entry,hass,client=entry_for([AKUREYRI]),hass_for(),self.client()
        await self.setup(entry,hass,client)
        sensors=[]
        await sensor_module.async_setup_entry(hass,entry,sensors.extend)
        wind={s.entity_description.key:s for s in sensors
              if s.entity_description.key in {"wind_speed","wind_gust"}}
        self.assertEqual(set(wind),{"wind_speed","wind_gust"})
        for key,sensor in wind.items():
            self.assertEqual(sensor.entity_description.native_unit_of_measurement,"METERS_PER_SECOND")
            self.assertEqual(sensor.entity_description.suggested_unit_of_measurement,"METERS_PER_SECOND")
            self.assertEqual(sensor.native_value,getattr(sensor.coordinator.data,key))
        self.assertEqual(wind["wind_speed"].native_value,1.0)
        self.assertEqual(wind["wind_gust"].native_value,3.0)

    async def test_forecast_and_observation_failures_are_isolated(self):
        entry,hass,client=entry_for([AKUREYRI,DALVIK,HUSAVIK]),hass_for(),self.client()
        async def legacy(station_id):
            if station_id==DALVIK.id:
                raise BlikaError("offline station")
            return make_hours(station_id,datetime.now(UTC).date())
        async def observation(station_id):
            if station_id==3471:
                raise BlikaError("offline observation")
            return make_observation(station_id)
        client.legacy_hours.side_effect=legacy
        client.observation.side_effect=observation
        await self.setup(entry,hass,client)
        cards=[]
        await weather_module.async_setup_entry(hass,entry,cards.extend)
        self.assertEqual([c.available for c in cards],[True,False,True])
        self.assertIsNone(cards[1].native_temperature)
        self.assertEqual(cards[0].native_temperature,2.0)
        self.assertFalse(entry.runtime_data.observations[26].last_update_success)
        self.assertTrue(entry.runtime_data.observations[81].last_update_success)

    async def test_disabled_observations_do_not_call_api_and_cleanup_deselected_entities(self):
        entry,hass,client=entry_for([AKUREYRI],enabled=False),hass_for(),self.client()
        hass.entities.entries=[types.SimpleNamespace(domain="weather",platform="blika_weather",unique_id="uid_26",entity_id="weather.keep"),
                              types.SimpleNamespace(domain="weather",platform="blika_weather",unique_id="uid_81",entity_id="weather.remove"),
                              types.SimpleNamespace(domain="sensor",platform="blika_weather",unique_id="uid_26_obs_3471_temperature",entity_id="sensor.remove"),
                              types.SimpleNamespace(domain="sensor",platform="other",unique_id="x",entity_id="sensor.keep")]
        await self.setup(entry,hass,client)
        client.observation_mapping.assert_not_awaited()
        client.observation.assert_not_awaited()
        self.assertEqual(hass.entities.removed,["weather.remove","sensor.remove"])

    async def test_mapping_outage_uses_cached_links_and_preserves_other_active_sensors(self):
        entry,hass,client=entry_for([AKUREYRI,HUSAVIK]),hass_for(),self.client()
        entry.data["observation_mapping"]={"26":3471}
        client.observation_mapping.side_effect=BlikaError("mapping unavailable")
        hass.entities.entries=[types.SimpleNamespace(domain="sensor",platform="blika_weather",unique_id="uid_81_obs_3696_temperature",entity_id="sensor.husavik")]
        await self.setup(entry,hass,client)
        self.assertEqual(set(entry.runtime_data.observations),{26})
        self.assertFalse(entry.runtime_data.mapping_available)
        self.assertEqual(hass.entities.removed,[])

    async def test_shared_observation_downloaded_once(self):
        entry,hass,client=entry_for([AKUREYRI,HUSAVIK]),hass_for(),self.client()
        client.observation_mapping.return_value={26:3471,81:3471}
        await self.setup(entry,hass,client)
        client.observation.assert_awaited_once_with(3471)
        self.assertIs(entry.runtime_data.observations[26],entry.runtime_data.observations[81])

    async def test_stale_and_missing_fields_are_not_substituted(self):
        entry,hass,client=entry_for([AKUREYRI]),hass_for(),self.client()
        await self.setup(entry,hass,client)
        sensors=[]
        await sensor_module.async_setup_entry(hass,entry,sensors.extend)
        temp=next(s for s in sensors if s.entity_description.key=="temperature")
        timestamp=next(s for s in sensors if s.entity_description.key=="observation_time")
        temp.coordinator.data=make_observation(3471,when=datetime.now(UTC)-timedelta(hours=2))
        self.assertFalse(temp.available)
        self.assertIsNone(temp.native_value)
        self.assertTrue(timestamp.available)
        temp.coordinator.data=make_observation(3471,temperature=None)
        self.assertFalse(temp.available)
        self.assertIsNone(temp.native_value)

    async def test_migrate_v2_options_preserves_historical_weather_uid(self):
        hass=hass_for()
        entry=types.SimpleNamespace(version=2,data={"station":AKUREYRI.to_dict(),"entity_uid":"blika_26","observation_id":3471},
            options={"station":HUSAVIK.to_dict(),"observation_id":3471}) # mismatched old manual ID discarded
        self.assertTrue(await runtime_module.async_migrate_entry(hass,entry))
        self.assertEqual(entry.version,3)
        self.assertEqual(entry.options,{})
        self.assertEqual(entry.data["locations"][0]["station"]["id"],81)
        self.assertEqual(entry.data["locations"][0]["entity_uid"],"blika_26")
        self.assertTrue(entry.data["enable_observations"])
        self.assertNotIn("observation_id",entry.data)
