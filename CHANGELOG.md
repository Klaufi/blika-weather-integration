# Changelog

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
