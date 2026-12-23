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
