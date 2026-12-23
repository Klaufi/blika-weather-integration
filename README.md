# Blika Weather for Home Assistant

**Early beta (0.1.0-beta.1)** · [Íslenskar leiðbeiningar →](README.is.md)

An unofficial Home Assistant integration for weather forecasts from [Blika.is](https://www.blika.is/), supporting forecast locations throughout Iceland. The project maintainer has obtained permission for API use. This is an independent project, not an official Blika product; weather data is provided by Blika.

## Features

- Search the live station catalogue by name, postal code or exact forecast location ID (9,327 forecast locations at the time of inspection).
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
6. Search for a location, select it, then optionally enter an observation station ID.

Target: Home Assistant 2025.12 or newer. Actual runtime compatibility has not yet been verified in a running Home Assistant instance.

### Manual installation

Download the repository ZIP and copy `custom_components/blika_weather/` into your Home Assistant `/config/custom_components/` directory. Restart Home Assistant and add the integration through the UI.

### Choosing a location

Find the place by its Icelandic name, an unaccented spelling, postal code, or forecast ID. Add further locations by repeating the integration setup.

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

The integration uses Blika's [forecast location catalogue](https://static.blika.is/stodvar.json), its WN3 hourly forecast endpoint, and its optional observation endpoint. It requests forecasts only for the selected location, once an hour, with the current day plus five subsequent days. Forecasts are cached, and querying a weather card does not trigger extra downloads. No API key or precise Home Assistant home coordinates are needed for this implementation.

Daily high/low temperatures are calculated from full 24-hour forecast days; incomplete days are omitted rather than presented as complete. Daily weather symbols are an aggregation of hourly symbols, not necessarily identical to the website. The precipitation field `r` is provisionally interpreted as millimetres per hour, pending confirmation of the API field semantics.

By default, current values come from the current forecast hour. A configured observation station supplies current measurements if a usable reading is no more than 90 minutes old; the weather condition and cloud coverage still come from the forecast. If measurements are unavailable or stale, the current values fall back to the forecast. Check the `current_data_source`, `observation_status`, `forecast_model_run` and `incomplete_forecast_dates` entity attributes for details.

## Status and development

The original data parser and HTTP-client tests pass with synthetic fixtures and representative API field names. Full Home Assistant runtime and nationwide forecast availability remain to be tested. If you encounter an error, open an [issue](https://github.com/Klaufi/blika-weather-integration/issues) with your HA version, the selected station ID and relevant (redacted) logs.

Run the offline tests with Python 3.11+ and aiohttp:

```sh
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

More details: [Icelandic documentation](README.is.md).

Blika's weather data and trademarks remain the property of their respective rights holders. The included icon is an original generic weather illustration, not the official Blika logo.
