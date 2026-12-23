"""Constants for Blika Weather."""

from datetime import timedelta

DOMAIN = "blika_weather"
ATTRIBUTION = "Veðurspá: Blika (blika.is)"
CATALOG_URL = "https://static.blika.is/stodvar.json"
API_BASE = "https://api.blika.is"
CONF_STATION = "station"
CONF_OBSERVATION = "observation_id"
FORECAST_DAYS = 6
UPDATE_INTERVAL = timedelta(hours=1)
OBS_MAX_AGE = timedelta(minutes=90)

# WN3 is offered only for these five flagship forecast locations.
# IDs checked against the live Blika catalogue (not observation IDs).
WN3_STATIONS = frozenset({4, 13, 26, 37, 52})
MODEL_WN3 = "WN3"
MODEL_LEGACY = "legacy"
CONF_ENTITY_UID = "entity_uid"
CONF_STATION_ID = "station_id"
