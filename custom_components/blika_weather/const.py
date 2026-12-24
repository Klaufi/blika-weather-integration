"""Constants for Blika Weather."""

from datetime import timedelta

DOMAIN = "blika_weather"
ATTRIBUTION = "Veðurspá: Blika (blika.is)"
CATALOG_URL = "https://static.blika.is/stodvar.json"
API_BASE = "https://api.blika.is"
WEBSITE_BASE = "https://www.blika.is/spa"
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

CONF_LOCATIONS = "locations"
CONF_STATION_IDS = "station_ids"
CONF_ENABLE_OBSERVATIONS = "enable_observations"
OBS_UPDATE_INTERVAL = timedelta(minutes=10)
OBS_MAPPING_URL = f"{API_BASE}/faGGstodvar"
MAX_CONCURRENT_REQUESTS = 3
OBS_FIELDS = ("temperature", "humidity", "pressure", "wind_speed", "wind_gust", "wind_bearing", "observation_time")
CONF_OBSERVATION_MAPPING = "observation_mapping"
MAX_LOCATIONS = 20

CONF_OTHER_STATION_IDS = "other_station_ids"
