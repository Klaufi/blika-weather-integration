"""Offline tests for real API field names and representative synthetic edge cases."""
from datetime import UTC, date, datetime, timedelta
import asyncio
import json
from pathlib import Path
import sys
import types
import unittest

# Import the pure data/client modules without loading the HA integration entrypoint.
PACKAGE = Path(__file__).resolve().parents[1] / "custom_components" / "blika_weather"
package = types.ModuleType("blika_under_test")
package.__path__ = [str(PACKAGE)]
sys.modules[package.__name__] = package

from blika_under_test.model import (BlikaError, Station, clean_name, condition,
    current_hour, daily_forecasts, is_night, parse_catalog, parse_hours,
    parse_observations, search_stations)
from blika_under_test.api import BlikaClient

DAY = date(2026, 12, 24)
AKUREYRI = Station(26, "Akureyri", "Akureyri", 65.683, -18.112, 99)


def raw_hour(hour, **kwargs):
    # Field names and representative numeric values verified on WN3, station 26.
    row = {"stodid": 26, "nafn": "Akureyri", "dags_spar": f"2026-12-24T{hour:02d}:00:00",
           "dags_keyrsla": "2026-12-23T00:00:00", "t2": 3.3299206578,
           "slp": 980.3786621094, "f10": 3.4273832135, "d10": 85.449028438,
           "r": .907385517, "rh2": 71.61648, "merki": "chanceflurries",
           "tcc": 99.8811798096, "upplausn": 2.5}
    row.update(kwargs)
    return row


def raw_station(sid, name, label=None, priority=99):
    return {"stodid": sid, "nafn": name, "nafnleit": label or name,
            "lat": 65.6, "lon": -18.1, "forgangur": priority}


class CatalogTests(unittest.TestCase):
    def test_utf8_and_mojibake(self):
        pairs = [("HofsÃ³s", "Hofsós"), ("Ã“lafsfjÃ¶rÃ°ur", "Ólafsfjörður"),
                 ("Ã\x81rbÃ¦jarhverfi", "Árbæjarhverfi"),
                 ("ReykjavÃ­k", "Reykjavík"), ("ReyÃ°arfjÃ¶rÃ°ur", "Reyðarfjörður"),
                 ("BrekkuÃ¾orp", "Brekkuþorp"), ("Seyðisfjörður", "Seyðisfjörður"),
                 ("Þórshöfn", "Þórshöfn"), ("Ólafsfjörður", "Ólafsfjörður"),
                 ("Ã“lafur Ã\x81rni", "Ólafur Árni")]
        for bad, good in pairs:
            with self.subTest(bad=bad):
                self.assertEqual(clean_name(bad), good)

    def test_search_and_ids(self):
        stations = parse_catalog([raw_station(4, "ReykjavÃ­k"), raw_station(26, "Akureyri"),
                                  raw_station(7, "Reykholt", "Reykholt 801 Selfoss"),
                                  raw_station(8, "Reykholt", "Reykholt 320 Reykholt"),
                                  raw_station(11, "ÃžorshÃ¶fn"), raw_station(20, "ReyÃ°arfjÃ¶rÃ°ur")])
        self.assertEqual(search_stations(stations, "Reykjavik")[0].id, 4)
        self.assertEqual(search_stations(stations, "reykholt 801")[0].id, 7)
        self.assertEqual(search_stations(stations, "#26")[0].id, 26)
        self.assertEqual(search_stations(stations, "Thorshofn")[0].id, 11)
        self.assertEqual(search_stations(stations, "Reydarfjordur")[0].id, 20)
        self.assertEqual(len(search_stations(stations, "Reykholt")), 2)
        self.assertEqual(search_stations(stations, "Zzzzz"), [])
        self.assertEqual(search_stations(stations, ""), [])

    def test_does_not_limit_catalog(self):
        catalog = parse_catalog([raw_station(i, f"Staður {i}", priority=i % 100)
                                 for i in range(1, 9328)])
        self.assertEqual(len(catalog), 9327)
        self.assertEqual(search_stations(catalog, "#9327")[0].id, 9327)
        self.assertEqual(len(search_stations(catalog, "Stadur")), 80)

    def test_invalid_catalog(self):
        with self.assertRaises(BlikaError):
            parse_catalog({"error":"not list"})
        with self.assertRaises(BlikaError):
            parse_catalog([raw_station(-1, "invalid")])


class ForecastTests(unittest.TestCase):
    def test_hour_fields_and_utc(self):
        point = parse_hours([raw_hour(12)], 26, DAY)[0]
        output = point.forecast(AKUREYRI)
        self.assertEqual(output["datetime"], "2026-12-24T12:00:00+00:00")
        self.assertEqual(output["condition"], "snowy")
        self.assertAlmostEqual(output["native_temperature"], 3.3299206578)
        self.assertAlmostEqual(output["native_wind_speed"], 3.4273832135)
        self.assertEqual(point.run.tzinfo, UTC)

    def test_full_day_high_low_precipitation(self):
        points = parse_hours([raw_hour(i, t2=i-12, r=0.1) for i in range(24)], 26, DAY)
        output = daily_forecasts(points, datetime(2026, 12, 24, 12, tzinfo=UTC))
        self.assertEqual(len(output), 1)
        self.assertEqual(output[0]["native_templow"], -12)
        self.assertEqual(output[0]["native_temperature"], 11)
        self.assertAlmostEqual(output[0]["native_precipitation"], 2.4)

    def test_incomplete_day_omitted(self):
        points = parse_hours([raw_hour(i) for i in range(6, 24)], 26, DAY)
        self.assertEqual(daily_forecasts(points, datetime(2026, 12, 24, 12, tzinfo=UTC)), [])

    def test_earliest_and_future_not_current(self):
        points = parse_hours([raw_hour(6), raw_hour(8)], 26, DAY)
        self.assertIsNone(current_hour(points, datetime(2026, 12, 24, 7, 30, tzinfo=UTC)))
        self.assertEqual(current_hour(points, datetime(2026, 12, 24, 8, 59, tzinfo=UTC)).time.hour, 8)

    def test_invalid_wrong_station_and_date(self):
        for row in (raw_hour(12, stodid=4), raw_hour(12, dags_spar="2026-12-25T12:00:00"),
                    raw_hour(12, t2="nan"), raw_hour(12, t2=-9999)):
            with self.subTest(row=row):
                with self.assertRaises(BlikaError):
                    parse_hours([row], 26, DAY)
        self.assertEqual(parse_hours([], 26, DAY), [])

    def test_duplicate_newest_model_run(self):
        points = parse_hours([raw_hour(12, t2=3), raw_hour(12, t2=2, dags_keyrsla="2026-12-23T06:00:00")], 26, DAY)
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0].temperature, 2)

    def test_missing_optional_values_omitted(self):
        point = parse_hours([raw_hour(12, rh2=None, d10=-999, r=None, merki="new-symbol")], 26, DAY)[0]
        output = point.forecast(AKUREYRI)
        for key in ("humidity", "wind_bearing", "native_precipitation", "condition"):
            self.assertNotIn(key, output)

    def test_sunrise_and_symbol(self):
        self.assertTrue(is_night(datetime(2026, 12, 24, 3, tzinfo=UTC), AKUREYRI))
        self.assertFalse(is_night(datetime(2026, 12, 24, 13, tzinfo=UTC), AKUREYRI))
        self.assertEqual(condition("clear", nighttime=True), "clear-night")
        self.assertEqual(condition("nt_clear"), "clear-night")
        self.assertEqual(condition("chancesleet"), "snowy-rainy")
        self.assertIsNone(condition("unknown"))


class ObservationTests(unittest.TestCase):
    def test_observation_is_separate_number_system(self):
        csv = ("vistod,dags,nafn,t,d,f,fg,rh,p,r,lat,lon\n"
               "3471,2026-12-23T06:20:00,Akureyri,-0.1,20,1.3,1.8,96,982,0,65.7,-18.1\n"
               "26,2026-12-23T06:40:00,Villustöð,9,20,2,3,70,980,0,65.7,-18.1\n"
               "3471,2026-12-23T06:30:00,Akureyri,-0.034,18,1.28,1.829,96.3,982.4349,0,65.7,-18.1\n")
        item = parse_observations(csv, 3471)
        self.assertEqual(item.name, "Akureyri")
        self.assertEqual(item.time.minute, 30)
        self.assertAlmostEqual(item.temperature, -0.034)
        self.assertTrue(item.is_fresh(datetime(2026, 12, 23, 7, tzinfo=UTC)))
        self.assertFalse(item.is_fresh(datetime(2026, 12, 23, 9, tzinfo=UTC)))
        self.assertFalse(item.is_fresh(datetime(2026, 12, 23, 5, tzinfo=UTC)))
        self.assertIsNone(parse_observations(csv, 9999))

    def test_bad_csv(self):
        with self.assertRaises(BlikaError):
            parse_observations("<html>error</html>", 3471)


class FakeContent:
    def __init__(self, body):
        self.body = body
    async def iter_chunked(self, _size):
        yield self.body


class FakeResponse:
    def __init__(self, body):
        self.content = FakeContent(body)
    async def __aenter__(self):
        return self
    async def __aexit__(self, *_args):
        pass
    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, body):
        self.body = body
        self.calls = []
    def get(self, url, **_kwargs):
        self.calls.append(url)
        return FakeResponse(self.body)


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_encoding_and_url(self):
        raw = json.dumps([raw_station(4, "Reykjavík"), raw_station(1, "HofsÃ³s")], ensure_ascii=False)
        session = FakeSession(raw.encode("utf-8"))
        points = await BlikaClient(session).catalog()
        self.assertEqual([p.name for p in points], ["Reykjavík", "Hofsós"])
        self.assertEqual(session.calls[0], "https://static.blika.is/stodvar.json")

    async def test_other_station_request(self):
        session = FakeSession(json.dumps([raw_hour(12, stodid=4, nafn="Reykjavík")]).encode("utf-8"))
        result = await BlikaClient(session).hours(4, DAY)
        self.assertEqual(len(result), 1)
        self.assertEqual(session.calls[0], "https://api.blika.is/GetWN3ForecastDag/4/2026/12/24/")

    async def test_non_utf8_and_malformed(self):
        payload = json.dumps([raw_station(1, "Hofsós")], ensure_ascii=False).encode("cp1252")
        self.assertEqual((await BlikaClient(FakeSession(payload)).catalog())[0].name, "Hofsós")
        with self.assertRaises(BlikaError):
            await BlikaClient(FakeSession(b"<html>error</html>")).catalog()

    async def test_response_size_limit(self):
        with self.assertRaises(BlikaError):
            await BlikaClient(FakeSession(b"x" * 20))._text("https://example.invalid", 10)


if __name__ == "__main__":
    unittest.main()
