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
from blika_under_test.configuration import entity_uid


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
            observation=AsyncMock(return_value=Observation(
                3471, "Akureyri", datetime(2026, 12, 23, tzinfo=UTC),
                1.0, 80.0, 980.0, 3.0, 90.0, 6.0, 65.7, -18.1,
            )),
        )
        flow = cls()
        flow.hass = types.SimpleNamespace(config_entries=FakeEntries(list(entries)))
        if entry is not None:
            flow.config_entry = entry
        cls._client = property(lambda _self: client)
        return flow, client

    async def test_initial_form_is_direct_searchable_selector(self):
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        result = await flow.async_step_user()
        self.assertEqual(result["step_id"], "user")
        selector = result["data_schema"].schema["station_id"]
        self.assertEqual(selector.config["mode"], "dropdown")
        self.assertEqual({x["value"] for x in selector.config["options"]}, {"1", "4", "26"})
        result = await flow.async_step_user({"station_id": "1", "observation_id": ""})
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["data"]["station"]["id"], 1)
        self.assertIsNone(result["data"]["observation_id"])
        client.catalog.assert_awaited_once()
        client.validate_forecast.assert_awaited_once_with(1)

    async def test_configure_changes_station_without_creating_new_entry_identity(self):
        entry = existing_entry()
        flow, client = self.build_flow(flow_module.BlikaOptionsFlow, [entry], entry)
        result = await flow.async_step_init()
        self.assertEqual(result["data_schema"].suggested["station_id"], "26")
        self.assertEqual(result["data_schema"].suggested["observation_id"], "3471")
        result = await flow.async_step_init({"station_id": "4", "observation_id": ""})
        self.assertEqual(result["type"], "create_entry")  # options result, not a new config entry
        self.assertEqual(result["data"]["station"]["id"], 4)
        self.assertIsNone(result["data"]["observation_id"])
        self.assertEqual(entry.title, "Blika Reykjavík")
        self.assertEqual(entity_uid(entry.data), "blika_26")
        client.validate_forecast.assert_awaited_once_with(4)

    async def test_reconfigure_updates_existing_entry_and_clears_old_options(self):
        entry = existing_entry()
        entry.options = {"station": REYKJAVIK.to_dict(), "observation_id": None}
        flow, _client = self.build_flow(flow_module.BlikaConfigFlow, [entry], entry)
        result = await flow.async_step_reconfigure()
        self.assertEqual(result["data_schema"].suggested["station_id"], "4")
        result = await flow.async_step_reconfigure({"station_id": "1"})
        self.assertEqual(result["type"], "update_existing")
        self.assertIs(result["entry"], entry)
        self.assertEqual(result["data_updates"]["entity_uid"], "blika_26")
        self.assertEqual(result["data_updates"]["station"]["id"], 1)
        self.assertEqual(result["options"], {})

    async def test_observation_confirmation_is_required_on_station_change(self):
        entry = existing_entry()
        flow, _client = self.build_flow(flow_module.BlikaOptionsFlow, [entry], entry)
        result = await flow.async_step_init({"station_id": "4", "observation_id": "3471"})
        self.assertEqual(result["step_id"], "confirm_observation")
        self.assertIn("Akureyri", result["description_placeholders"]["observation"])
        self.assertIn("Reykjavík", result["description_placeholders"]["forecast"])
        result = await flow.async_step_confirm_observation({"confirm": False})
        self.assertEqual(result["step_id"], "init")
        self.assertEqual(result["data_schema"].suggested["station_id"], "4")
        self.assertEqual(entry.title, "Blika Akureyri")

    async def test_duplicate_and_unavailable_station_errors(self):
        entry = existing_entry()
        flow, client = self.build_flow(flow_module.BlikaConfigFlow, [entry])
        duplicate = await flow.async_step_user({"station_id": "26"})
        self.assertEqual(duplicate["errors"]["station_id"], "already_configured")
        client.validate_forecast.assert_not_awaited()
        client.validate_forecast.return_value = False
        unavailable = await flow.async_step_user({"station_id": "1"})
        self.assertEqual(unavailable["errors"]["station_id"], "no_forecast")

    async def test_catalog_error_can_retry_in_place(self):
        flow, client = self.build_flow(flow_module.BlikaConfigFlow)
        client.catalog.side_effect = [BlikaError("offline"), [AKUREYRI]]
        failed = await flow.async_step_user()
        self.assertEqual(failed["errors"]["base"], "cannot_connect")
        result = await flow.async_step_user({})
        self.assertEqual(result["step_id"], "user")
        self.assertIn("station_id", result["data_schema"].schema)
