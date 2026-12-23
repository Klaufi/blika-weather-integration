# Blika Weather for Home Assistant

**Early beta (0.1.0-beta.2)** · [Íslenskar leiðbeiningar →](README.is.md)

An unofficial Home Assistant integration for weather forecasts from [Blika.is](https://www.blika.is/), supporting forecast locations throughout Iceland. The project maintainer has obtained permission for API use. This is an independent project, not an official Blika product; weather data is provided by Blika.

## Features

- A single native searchable location dropdown, with all 9,327 catalogue locations (at the time of inspection), searchable by name, postal code or forecast location ID.
- Change the forecast location or optional observation ID via **Configure** or **Reconfigure**, without removing the integration or changing the registered weather entity ID.
- Automatic model selection: WN3 for five supported cities, and Blika's 3/9 km hourly forecast for other locations.
- Icelandic place-name encoding repair and accent-insensitive search.
- One standard `weather` entity per configured location.
- Hourly and daily forecasts, including temperature, humidity, wind, pressure and cloud coverage when available.
- Optional current weather observations from a separately selected measurement station.
- Cached hourly refreshes; Icelandic and English configuration screens.

## Install with HACS

This is a **custom repository**, not yet in the default HACS catalogue.

1. Open **HACS → ⋮ → Custom repositories**.
2. Enter `https://github.com/Klaufi/blika-weather-integration` and select **Integration**.
3. Find **Blika Weather**, choose **Download**, and use the default branch (`main`) if a release is not available.
4. Restart Home Assistant.
5. Open **Settings → Devices & services → Add integration → Blika Weather**.
6. Open the forecast location dropdown, type a name or number, choose a location, optionally enter a separate observation station ID, and submit.

Target: Home Assistant 2025.12 or newer. Actual runtime compatibility has not yet been verified in a running Home Assistant instance.

### Manual installation

Download the repository ZIP and copy `custom_components/blika_weather/` into your Home Assistant `/config/custom_components/` directory. Restart Home Assistant and add the integration through the UI.

### Choosing a location

Find the place directly inside the dropdown by its Icelandic name, an unaccented spelling, postal code (when included in the catalogue label), or forecast ID. The five WN3 locations appear first and each option displays its model. There is no separate search step or 80-result limit. Add further locations by repeating the integration setup.

To change an existing location, open **Settings → Devices & services → Blika Weather → Configure** (or the entry's **⋮ → Reconfigure**). Select the new location, update or clear the optional observation ID, and submit. The integration reloads automatically. The entry and its registered weather entity keep their identities, including a previously assigned entity ID such as `weather.blika_akureyri`; the display name follows the selected location. If swapping locations, do not select one already configured in another entry.

Existing beta.1 entries are migrated automatically when Home Assistant loads the update. HACS users can redownload `main` and restart without deleting their entries.

For example, Akureyri uses forecast location **26**. The independent observation station ID for Akureyri is **3471**. **These ID systems differ.** Do not assume that a forecast ID is also an observation ID. Leave the observation field blank unless you know its correct ID.

### Dashboard

Use the built-in weather card, replacing the entity ID if necessary:

```yaml
type: weather-forecast
entity: weather.blika_akureyri
show_current: true
show_forecast: true
forecast_type: daily
```

A [Bubble Card example](examples/bubble-card.yaml) is also included; it requires the Bubble Card `weather_forecast` module.

## Data and update policy

The integration uses Blika's [forecast location catalogue](https://static.blika.is/stodvar.json) and automatically selects the forecast endpoint:

| Forecast location | ID | Model |
|---|---:|---|
| Reykjavík | 4 | WN3 |
| Selfoss | 13 | WN3 |
| Akureyri | 26 | WN3 |
| Ísafjörður | 37 | WN3 |
| Egilsstaðir | 52 | WN3 |
| Other locations | — | Legacy 3/9 km |

WN3 uses up to six daily requests per hourly refresh (`GetWN3ForecastDag`); the older model uses one hourly-series request (`GetBlikaForecast1klst`) clipped to the same current day plus five subsequent days. An optional observation station adds one request. Only the selected location is validated and polled; forecast availability is not guaranteed for every catalogue row. Forecasts are cached, and querying a weather card does not trigger extra downloads. No API key or precise Home Assistant home coordinates are needed for this implementation.

Daily high/low temperatures are calculated from full 24-hour forecast days; incomplete days are omitted rather than presented as complete. Daily weather symbols are an aggregation of hourly symbols, not necessarily identical to the website. The precipitation field `r` is provisionally interpreted as millimetres per hour, pending confirmation of the API field semantics.

By default, current values come from the current forecast hour. If the older model starts at the next hour, a cached current-hour point is preferred; otherwise the next hour is used and marked `forecast_next_hour`. A configured observation station supplies current measurements if a usable reading is no more than 90 minutes old; the weather condition and cloud coverage still come from the forecast. If measurements are unavailable or stale, the current values fall back to the forecast. Check `forecast_model` (WN3 or legacy), `forecast_resolution_km` (when reported by the API), `current_data_source`, `observation_status`, `forecast_model_run` and `incomplete_forecast_dates` for details. Cloud coverage is exposed only if the API provides total cloud coverage.

## Status and development

All 33 offline tests pass, including the forecast model routing, native selector configuration, simulated setup/reconfiguration flows, and preservation of entity identity. Live API samples for Akureyri and Hofsós informed the parsers. Full Home Assistant runtime and nationwide forecast availability remain to be tested. If you encounter an error, open an [issue](https://github.com/Klaufi/blika-weather-integration/issues) with your HA version, the selected station ID and relevant (redacted) logs.

Run the offline tests with Python 3.11+ and aiohttp:

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

More details: [Icelandic documentation](README.is.md).

Blika's weather data and trademarks remain the property of their respective rights holders. The included icon is an original generic weather illustration, not the official Blika logo.
