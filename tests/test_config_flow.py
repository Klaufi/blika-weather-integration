"""Offline config-flow logic tests with a small Home Assistant interface mock.

These exercise the real flow methods, but do not replace Home Assistant runtime tests.
"""
from datetime import UTC, datetime
import importlib
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

from test_blika import AKUREYRI, raw_station
from blika_under_test.model import BlikaError, Observation, Station, parse_catalog
from blika_under_test.configuration import Location, effective_settings, locations_from_settings


class FakeSchema:
    def __init__(self, schema):
        self.schema = schema
        self.suggested = {}


class FakeSelector:
    def __init__(self, config=None):
        self.config = config


class FakeFlow:
    def __init_subclass__(cls, domain=None, **kwargs):
        super().__init_subclass__(**kwargs)

    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}

    def add_suggested_values_to_schema(self, schema, values):
        schema.suggested = values
        return schema

    def async_abort(self, **kwargs):
        return {"type": "abort", **kwargs}

    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}

    async def async_set_unique_id(self, unique_id):
        self.unique_id = unique_id

    def _get_reconfigure_entry(self):
        return self.config_entry

    def async_update_reload_and_abort(self, entry, **kwargs):
        return {"type": "update_existing", "entry": entry, **kwargs}


def key(name, **kwargs):
    return name


def module(name, **attrs):
    m = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(m, key, value)
    return m


def load_flow():
    mocked = {
        "voluptuous": module("voluptuous", Schema=FakeSchema, Required=key, Optional=key),
        "homeassistant": module("homeassistant"),
        "homeassistant.config_entries": module("homeassistant.config_entries",
                                               ConfigEntry=object, ConfigFlow=FakeFlow,
                                               OptionsFlowWithReload=FakeFlow),
        "homeassistant.core": module("homeassistant.core", callback=lambda f: f),
        "homeassistant.helpers": module("homeassistant.helpers"),
        "homeassistant.helpers.aiohttp_client": module("homeassistant.helpers.aiohttp_client",
                                                      async_get_clientsession=lambda hass: None),
        "homeassistant.helpers.selector": module("homeassistant.helpers.selector",
                                                SelectSelector=FakeSelector,
                                                SelectSelectorConfig=lambda **kw: kw,
                                                SelectSelectorMode=types.SimpleNamespace(DROPDOWN="dropdown"),
                                                TextSelector=FakeSelector),
    }
    with patch.dict(sys.modules, mocked):
        return importlib.import_module("blika_under_test.config_flow")


flow_module = load_flow()
REYKJAVIK = Station(4, "Reykjavík", "Reykjavík", 64.1, -21.9, 99)
HOFSOS = Station(1, "Hofsós", "Hofsós", 65.9, -19.4, 99)


class FakeEntries:
    def __init__(self, entries):
        self.entries = entries

    def async_entries(self, _domain):
        return self.entries

    def async_update_entry(self, entry, **kwargs):
        for key, value in kwargs.items():
            setattr(entry, key, value)
        return True


def existing_entry(station=AKUREYRI, obs=3471):
    return types.SimpleNamespace(entry_id="existing", source="user",
                                 data={"station": station.to_dict(), "observation_id": obs,
                                       "entity_uid": f"blika_{station.id}"},
                                 options={}, title=f"Blika {station.name}")


class ConfigFlowLogicTests(unittest.IsolatedAsyncioTestCase):
    def build_flow(self, cls, entries=(), entry=None):
        client = types.SimpleNamespace(
            catalog=AsyncMock(return_value=[AKUREYRI, REYKJAVIK, HOFSOS]),
            validate_forecast=AsyncMock(return_value=True),
            observation_mapping=AsyncMock(return_value={26:3471,4:1475}),
        )
        flow = cls()
        flow.hass = types.SimpleNamespace(config_entries=FakeEntries(list(entries)))
        if entry is not None:
            flow.config_entry = entry
        cls._client = property(lambda _self: client)
        return flow, client

    async def test_initial_form_is_direct_searchable_multiselector(self):
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        result = await flow.async_step_user()
        selector = result["data_schema"].schema["station_ids"]
        self.assertEqual(selector.config["mode"], "dropdown")
        self.assertTrue(selector.config["multiple"])
        self.assertEqual({x["value"] for x in selector.config["options"]}, {"1","4","26"})
        self.assertTrue(any("OBS #3471" in x["label"] for x in selector.config["options"]))
        self.assertFalse(result["data_schema"].suggested["enable_observations"])
        result = await flow.async_step_user({"station_ids":["26","1","4"],"enable_observations":True})
        self.assertEqual(result["type"],"create_entry")
        self.assertTrue(result["data"]["enable_observations"])
        locations = locations_from_settings(result["data"])
        self.assertEqual([loc.station.id for loc in locations],[26,1,4])
        self.assertEqual(len({loc.uid for loc in locations}),3)
        self.assertEqual(client.validate_forecast.await_count,3)
        client.catalog.assert_awaited_once()

    async def test_configure_adds_and_removes_without_changing_remaining_entity(self):
        entry = existing_entry()
        flow, client = self.build_flow(flow_module.BlikaOptionsFlow,[entry],entry)
        result = await flow.async_step_init()
        self.assertEqual(result["data_schema"].suggested["station_ids"],["26"])
        self.assertTrue(result["data_schema"].suggested["enable_observations"])
        result = await flow.async_step_init({"station_ids":["4","26","1"],"enable_observations":False})
        locations = locations_from_settings(result["data"])
        self.assertEqual(locations[1].uid,"blika_26")
        self.assertEqual(client.validate_forecast.await_count,2)
        entry.options = result["data"]
        first_uid = locations[0].uid
        flow, client = self.build_flow(flow_module.BlikaOptionsFlow,[entry],entry)
        result = await flow.async_step_init({"station_ids":["4","26"],"enable_observations":True})
        locations = locations_from_settings(result["data"])
        self.assertEqual([x.uid for x in locations],[first_uid,"blika_26"])
        client.validate_forecast.assert_not_awaited()

    async def test_reconfigure_effective_old_options_and_single_identity(self):
        entry = existing_entry()
        entry.options = {"station": REYKJAVIK.to_dict(), "observation_id":None}
        flow, _client = self.build_flow(flow_module.BlikaConfigFlow,[entry],entry)
        result = await flow.async_step_reconfigure()
        self.assertEqual(result["data_schema"].suggested["station_ids"],["4"])
        result = await flow.async_step_reconfigure({"station_ids":["1"],"enable_observations":False})
        self.assertEqual(result["type"],"update_existing")
        self.assertIs(result["entry"],entry)
        location = locations_from_settings(result["data_updates"])[0]
        self.assertEqual(location.uid,"blika_26")
        self.assertEqual(location.station.id,1)
        self.assertEqual(result["options"],{})

    async def test_duplicate_invalid_empty_and_no_forecast_validation(self):
        entry = existing_entry()
        flow, client = self.build_flow(flow_module.BlikaConfigFlow,[entry])
        for ids, error in [(["26","1"],"already_configured"),([],"invalid_station"),
                           (["1","1"],"invalid_station"),(["999"],"invalid_station")]:
            result = await flow.async_step_user({"station_ids":ids})
            self.assertEqual(result["errors"]["station_ids"],error)
        client.validate_forecast.assert_not_awaited()
        client.validate_forecast.return_value = False
        result = await flow.async_step_user({"station_ids":["1","4"]})
        self.assertEqual(result["errors"]["station_ids"],"no_forecast")
        self.assertIn("Hofsós",result["description_placeholders"]["problem"])
        self.assertIn("Reykjavík",result["description_placeholders"]["problem"])

    async def test_catalog_error_can_retry_in_place(self):
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        client.catalog.side_effect = [BlikaError("offline"), [AKUREYRI]]
        failed = await flow.async_step_user()
        self.assertEqual(failed["errors"]["base"],"cannot_connect")
        result = await flow.async_step_user({})
        self.assertIn("station_ids",result["data_schema"].schema)

    async def test_observation_mapping_error_does_not_block_forecasts(self):
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        client.observation_mapping.side_effect = BlikaError("offline")
        result = await flow.async_step_user({"station_ids":["1"],"enable_observations":True})
        self.assertEqual(result["type"],"create_entry")

    async def test_towns_and_rural_picker_remain_separately_searchable_and_selectable(self):
        farm = Station(1234, "Hólkot", "Hólkot 620 Dalvík", 65.9, -18.5, 100)
        town = Station(120, "Dalvík", "Dalvík", 65.9, -18.5, 70)
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        client.catalog.return_value = [AKUREYRI, town, farm]
        first = await flow.async_step_user()
        schema = first["data_schema"].schema
        self.assertEqual({x["value"] for x in schema["station_ids"].config["options"]}, {"26","120"})
        self.assertEqual({x["value"] for x in schema["other_station_ids"].config["options"]}, {"1234"})
        self.assertTrue(schema["other_station_ids"].config["multiple"])
        result = await flow.async_step_user({"station_ids":["120"],"other_station_ids":["1234"]})
        self.assertEqual(result["type"],"create_entry")
        self.assertEqual([loc.station.id for loc in locations_from_settings(result["data"])],[120,1234])

    async def test_rural_only_and_saved_selection_prefill(self):
        farm = Station(1234, "Hólkot", "Hólkot 620 Dalvík", 65.9, -18.5, 100)
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        client.catalog.return_value = [AKUREYRI, farm]
        result = await flow.async_step_user({"other_station_ids":["1234"]})
        self.assertEqual(result["type"],"create_entry")
        entry = existing_entry()
        entry.data = result["data"]
        previous_uid = locations_from_settings(entry.data)[0].uid
        flow, client = self.build_flow(flow_module.BlikaOptionsFlow,[entry],entry)
        client.catalog.return_value = [AKUREYRI, farm]
        form = await flow.async_step_init()
        self.assertEqual(form["data_schema"].suggested["station_ids"],[])
        self.assertEqual(form["data_schema"].suggested["other_station_ids"],["1234"])
        result = await flow.async_step_init({"station_ids":["26"],"other_station_ids":["1234"]})
        locs = locations_from_settings(result["data"])
        self.assertEqual(locs[1].uid,previous_uid)

    async def test_maximum_location_limit(self):
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        client.catalog.return_value = parse_catalog([raw_station(i,f"Staður {i}") for i in range(1,22)])
        result = await flow.async_step_user({"station_ids":[str(i) for i in range(1,22)]})
        self.assertEqual(result["errors"]["station_ids"],"too_many_locations")
        client.validate_forecast.assert_not_awaited()
