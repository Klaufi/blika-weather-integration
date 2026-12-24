# Changelog

## 0.1.0-beta.6

- Link each forecast device to its own permanent Blika station page, including locations using the legacy forecast model.
- Add `forecast_url` and `forecast_today_url` weather attributes; the detailed daily URL advances using Icelandic time (UTC).
- Update the Bubble Card example to open Akureyri directly without a hardcoded date.

## 0.1.0-beta.5

- Suggest m/s as the initial display unit for measured wind speed and gusts while preserving existing entity registry choices and raw values.
- Forecast wind units remain configurable in Home Assistant; the native unit is already m/s.
- 49 offline tests, including suggestions and unchanged wind measurement values.

## 0.1.0-beta.4

- Separate searchable multi-select for canonical towns and villages at the top of the configuration screen; all other forecast points remain available in a second optional picker.
- WN3 cities first, followed by curated Icelandic town names matched to the live Blika catalogue. Duplicate/alternate records remain searchable.
- Preserve existing selections and entity IDs; no config entry version change.
- 48 offline tests, including a 9,000-rural-record stress case, mixed selections and rural-only configuration.

## 0.1.0-beta.3

- Searchable multi-select configuration (up to 20 locations per entry), with one independent weather entity/device per selected location.
- Configure/Reconfigure can add or remove locations while preserving retained entity identities. Automatic v1/v2 migration.
- Remove manual observation ID; use explicit provider mappings and an opt-in observation toggle.
- Independent ten-minute actual-measurement sensors (temperature, humidity, pressure, wind, gust, direction, timestamp); forecast entities no longer mix source data.
- Isolate source failures, share measurement polls within an entry, cache validated links and bound HTTP concurrency.
- Update English/Icelandic translations and documentation; 45 offline tests including simulated multi-location setup.

## 0.1.0-beta.2

- Single native searchable station dropdown, with the complete live catalogue, Icelandic/ASCII aliases, model labels and no separate search step.
- Configure and Reconfigure now support changing the forecast location and the optional measurement station in place.
- Stable weather entity identity, including automatic migration from beta.1.
- WN3 only for Reykjavík, Selfoss, Akureyri, Ísafjörður and Egilsstaðir; legacy hourly forecast for other locations.
- Expose model/resolution and explicitly identify next-hour forecast fallback.
- Updated Icelandic and English configuration translations and documentation.
- 33 offline tests, including simulated config and options flows; runtime verification in Home Assistant pending.

## 0.1.0-beta.1

- First public beta of the unofficial Blika Weather integration.
- Nationwide, live forecast location search, with Icelandic encoding correction.
- Current, hourly and daily weather entities; optional measurement station.
- HACS custom repository metadata, original icon, English and Icelandic documentation.
- Offline parser and mock HTTP tests. Home Assistant runtime validation pending.
