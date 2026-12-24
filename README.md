# Blika Weather for Home Assistant

**0.1.0-beta.5** · [Íslenskar leiðbeiningar](README.is.md)

An unofficial Home Assistant integration for weather forecasts from [Blika.is](https://www.blika.is/). The project maintainer has obtained permission for API use. This is an independent project, not an official Blika product.

## Features

- Prioritise towns and villages in the first searchable picker; the second optional picker contains every other catalogue location. Search by Icelandic name, unaccented spelling, postal code (when present in the label) or forecast ID.
- Select up to 20 locations at once in one entry; each gets its own weather entity and device.
- Change, add or remove locations and enable optional observed-weather sensors via **Configure** or **Reconfigure**, without reinstalling.
- Automatically select WN3 for the five supported cities and the older 3/9 km model elsewhere.
- Optional real weather observations, **separate from forecasts**. Explicit Blika station links are looked up automatically; there is no manual observation ID.
- Hourly/daily forecasts, Icelandic and English configuration, independent updates per location.

## Install or update

This is a custom HACS repository (not yet in the default HACS catalogue).

1. In HACS → ⋮ → Custom repositories, add `https://github.com/Klaufi/blika-weather-integration` as **Integration**.
2. Download Blika Weather (choose `main` if no release is available).
3. Restart Home Assistant.
4. Settings → Devices & services → Add integration → Blika Weather.
5. Search and select one or more towns in the first picker, or use the optional second picker for farms, streets and remaining forecast points. Repeat to add more locations. Remove a selected chip to deselect a location. Use the observation toggle if desired.
6. Submit. Each selected location appears as its own device and weather entity.

For an existing beta.1 or beta.2 installation, redownload `main` in HACS and restart; **do not remove the existing config entry**. The migration preserves the original registered weather entity identifier, uses the effective previously selected location, and carries forward observation opt-in. Any old manually entered observation ID is discarded and replaced only by an explicit Blika link.

Manual installation: copy `custom_components/blika_weather/` from the repository ZIP into `/config/custom_components/`, restart, and add the integration. Target: Home Assistant 2025.12 or newer; full runtime verification is pending.

## Configure locations

Open Settings → Devices & services → Blika Weather → Configure (or entry menu → Reconfigure). Both pickers are searchable and support multiple selected chips. The first contains the five WN3 cities and canonical town/village names matched against the live catalogue; the second contains every remaining row. This separation prevents Home Assistant's built-in fuzzy search from mixing rural addresses into the primary town picker. Ambiguous duplicate town names are ranked using provider priority and plain labels; alternate records remain available in the second picker. Existing selections are automatically placed in the appropriate picker. No config or entity migration is required for beta.3. Locations can be added and removed without deleting the integration. The same location cannot be configured twice across entries. A maximum of 20 locations per entry limits accidental mass API requests; additional groups can be configured separately.

Retained locations keep their registered entity IDs; changing a single-location entry to another single location retains the original weather entity ID. Removing a location removes its registered weather and measurement entities and device; re-adding it may create a new identity. Changing a group does not repurpose a removed location's identity for a different one. Turning off observations removes the optional measurement entities; turning them back on can recreate them. Entity IDs can differ based on language and existing entities.

## Forecast versus measurements

| Location | Forecast ID | Model |
|---|---:|---|
| Reykjavík | 4 | WN3 |
| Selfoss | 13 | WN3 |
| Akureyri | 26 | WN3 |
| Ísafjörður | 37 | WN3 |
| Egilsstaðir | 52 | WN3 |
| Other locations | — | Legacy 3/9 km |

The weather entity always uses forecast values, including the current modeled temperature. The optional toggle (off by default) creates separate sensors for each selected location with an explicit positive observation mapping from [Blika](https://api.blika.is/faGGstodvar). Linked locations are tagged OBS in the picker. For example, Akureyri forecast ID 26 links to observation station 3471 (Krossanesbraut); Húsavík forecast ID 81 links to observation station 3696. No link is guessed for other locations. If no link is published, the forecast still works without observation sensors.

Optional sensors: measured temperature, humidity, pressure, wind speed, gusts, wind direction and timestamp of the last usable measurement. Actual data never falls back to model values. A field that is absent or older than 90 minutes becomes unavailable. The timestamp can remain available for an old reading; a request failure makes the associated sensors unavailable until the next successful update. The exact entity IDs depend on the HA language and registry. No measured precipitation sensor is exposed until the API's accumulation interval is confirmed.

New measured wind speed and gust sensors default to m/s. Existing sensors retain their saved units; change the unit in entity settings if needed. The weather entity reports native m/s; Home Assistant controls the displayed forecast wind unit in its weather entity settings.

## Data and update policy

- [Forecast catalogue](https://static.blika.is/stodvar.json) is queried when configuring locations; only newly selected locations are verified individually.
- WN3: `GetWN3ForecastDag`, up to six requests per hourly refresh, current day + five following days.
- Legacy: `GetBlikaForecast1klst`, one request per hourly refresh clipped to the same days. Next-hour fallback is marked `forecast_next_hour` when the exact current hour is absent and there is no cached point.
- Linked observations: `faAthuganir/{id}` CSV, refreshed every ten minutes; shared links within an entry use one poll. The observation map is checked when the form opens and during setup if enabled. Cached verified links are retained during a mapping outage. If there is no cached link, reload when the service recovers. Three concurrent HTTP requests per client at most.
- Each forecast and observation source has independent availability. A failed location does not block others. No extra requests on dashboard queries.
- Whole-day forecasts are calculated from 24 hourly points. Incomplete days are omitted; daily symbols are aggregated. Forecast precipitation field `r` is provisionally interpreted as mm/hour, pending confirmation. Total cloud coverage is exposed only if reported by the API.

Weather diagnostics include `forecast_station_id`, `forecast_model`, `forecast_resolution_km`, `current_data_source`, `forecast_valid_at`, `incomplete_forecast_dates`, `observation_station_id` and `observation_status` (separate_sensors, not_configured, no_link, mapping_unavailable). Observation sensors include the originating station ID and timestamp.

A built-in dashboard example (adjust the entity ID):

```yaml
type: weather-forecast
entity: weather.blika_akureyri
show_current: true
show_forecast: true
forecast_type: daily
```

[Bubble Card example](examples/bubble-card.yaml) requires the Bubble Card weather_forecast module.

Each weather entity exposes `forecast_url` (the permanent forecast-location page) and `forecast_today_url` (the detailed forecast for the current Icelandic date). The device configuration link uses the permanent page. For dashboard buttons, copy `forecast_url` from your chosen entity into both URL actions; use `forecast_today_url` only with a frontend card that supports dynamic URL templates.

## Development and beta status

49 offline tests cover parsing, station mapping, multi-selection, migration, simulated HA setup, independent failures, entity identity and observation freshness. The Home Assistant selector and platform API were checked against HA 2025.12 source. No real HA runtime test has been performed yet; nationwide forecast and observation availability are not guaranteed.

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Report problems in [GitHub issues](https://github.com/Klaufi/blika-weather-integration/issues) with HA version, selected IDs, integration version and redacted logs.

Weather data and trademarks belong to their respective rights holders. The icon is an original generic weather illustration, not Blika's logo.
