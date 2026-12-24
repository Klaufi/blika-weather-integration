"""Pure data parsing and forecast conversion for Blika."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
import io
import math
import unicodedata
from typing import Any

from .const import MODEL_LEGACY, MODEL_WN3, OBS_MAX_AGE, WEBSITE_BASE, WN3_STATIONS
from .towns import TOWN_NAMES


class BlikaError(Exception):
    """An unexpected API response or failed request."""


def station_forecast_url(station_id: int, day: date | None = None) -> str:
    """Return the public forecast page, optionally for an Icelandic date."""
    url = f"{WEBSITE_BASE}/{station_id}"
    if day is not None:
        url += f"/{day.year}/{day.month}/{day.day}"
    return url


def number(value: Any) -> float | None:
    """Return a finite number or None, including missing CSV values."""
    if isinstance(value, bool):
        return None
    try:
        val = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return val if math.isfinite(val) else None


def bounded(value: Any, lo: float, hi: float) -> float | None:
    val = number(value)
    return val if val is not None and lo <= val <= hi else None


def stamp(value: Any) -> datetime | None:
    """Blika's naive timestamps represent Icelandic time (UTC)."""
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return result.replace(tzinfo=UTC) if result.tzinfo is None else result.astimezone(UTC)
    except ValueError:
        return None


def clean_name(value: Any) -> str:
    """Handle valid UTF-8 and the occasional Latin-1/Windows-1252 mojibake."""
    text = str(value or "").strip()
    if "Ã" in text or "Â" in text or "â" in text:
        # Browser decoding may use a combination of Windows-1252 and
        # Latin-1 C1 characters. Recover the original UTF-8 bytes.
        for encoding in ("latin-1", "cp1252"):
            try:
                return text.encode(encoding).decode("utf-8")
            except UnicodeError:
                continue
        try:
            raw = bytearray()
            for character in text:
                try:
                    raw.extend(character.encode("cp1252"))
                except UnicodeEncodeError:
                    raw.extend(character.encode("latin-1"))
            return raw.decode("utf-8")
        except UnicodeError:
            pass
    return text


def normalize(value: str) -> str:
    """Make search robust to omitted Icelandic accents."""
    value = value.casefold().replace("þ", "th").replace("ð", "d").replace("æ", "ae")
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value)
                            if not unicodedata.combining(c)).split())


@dataclass(frozen=True)
class Station:
    id: int
    name: str
    search_name: str
    latitude: float
    longitude: float
    priority: int

    @property
    def label(self) -> str:
        return f"{self.search_name} (#{self.id})"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def model_for_station(station_id: int) -> str:
    """WN3 for five named cities; the nationwide legacy hourly model otherwise."""
    return MODEL_WN3 if station_id in WN3_STATIONS else MODEL_LEGACY


def primary_town_ids(stations: list[Station]) -> set[int]:
    """Select a canonical forecast row for each named town/village.

    Always include the five explicitly known WN3 stations. For other towns
    prefer an exact name match and Blika's priority over similarly-named
    addresses. Duplicate town names/aliases remain in other stations.
    """
    aliases = {normalize(name): (group, index)
               for group, names in enumerate(TOWN_NAMES) for index, name in enumerate(names)}
    best: dict[int, tuple[tuple, Station]] = {}
    primary = {s.id for s in stations if s.id in WN3_STATIONS}
    for station in stations:
        name = normalize(station.name)
        match = aliases.get(name)
        if match is None:
            continue
        group, alias_index = match
        label = normalize(station.search_name)
        # An explicit city ID takes precedence over duplicate catalogue rows.
        # For ambiguous place names, use provider priority and the plain town
        # label, rather than a farm/street label mentioning that town.
        key = (station.id not in WN3_STATIONS, alias_index, -station.priority,
               label != name, station.id)
        if group not in best or key < best[group][0]:
            best[group] = (key, station)
    primary.update(station.id for _, station in best.values())
    return primary


def station_options(stations: list[Station], observation_links: dict[int, int] | None = None) -> list[dict[str, str]]:
    """Rank canonical towns first, then all remaining catalogue entries."""
    primary = primary_town_ids(stations)
    ordered = sorted(stations, key=lambda s: (
        s.id not in WN3_STATIONS, s.id not in primary,
        -s.priority if s.id not in primary else 0, normalize(s.search_name), s.id
    ))
    options = []
    for station in ordered:
        model_label = "WN3 · 2.5 km" if model_for_station(station.id) == MODEL_WN3 else "3/9 km"
        alias = normalize(station.search_name)
        suffix = f" · {alias}" if alias != station.search_name.casefold() else ""
        link = (observation_links or {}).get(station.id)
        obs_label = f" · OBS #{link}" if link else ""
        options.append({"value": str(station.id), "label": f"{station.label} · {model_label}{obs_label}{suffix}"})
    return options


def station_option_groups(stations: list[Station], observation_links: dict[int, int] | None = None):
    """Separate native search controls: HA fuzzy search cannot mix the groups."""
    primary = primary_town_ids(stations)
    towns, other = [], []
    for option in station_options(stations, observation_links):
        (towns if int(option["value"]) in primary else other).append(option)
    return towns, other


def parse_catalog(payload: Any) -> list[Station]:
    if not isinstance(payload, list):
        raise BlikaError("Station catalog is not a list")
    stations: dict[int, Station] = {}
    for row in payload:
        if not isinstance(row, dict):
            continue
        sid = number(row.get("stodid"))
        lat, lon = bounded(row.get("lat"), -90, 90), bounded(row.get("lon"), -180, 180)
        name = clean_name(row.get("nafn"))
        if sid is None or sid <= 0 or not sid.is_integer() or not name or lat is None or lon is None:
            continue
        stations[int(sid)] = Station(int(sid), name, clean_name(row.get("nafnleit")) or name,
                                    lat, lon, int(number(row.get("forgangur")) or 0))
    if not stations:
        raise BlikaError("Station catalog contains no valid stations")
    return list(stations.values())


def parse_observation_mapping(payload: Any) -> dict[int, int]:
    """Trust explicit, positive observation links from Blika, not nearest sites."""
    if not isinstance(payload, list):
        raise BlikaError("Invalid observation mapping")
    mappings: dict[int, int] = {}
    ambiguous: set[int] = set()
    for row in payload:
        if not isinstance(row, dict) or number(row.get("vedurstod")) != 1:
            continue
        forecast = number(row.get("stodid"))
        observation = number(row.get("stodvarnr"))
        if (forecast is None or observation is None or forecast <= 0 or observation <= 0
                or not forecast.is_integer() or not observation.is_integer()):
            continue
        fid, oid = int(forecast), int(observation)
        if fid in mappings and mappings[fid] != oid:
            ambiguous.add(fid)
        mappings[fid] = oid
    links = {fid: oid for fid, oid in mappings.items() if fid not in ambiguous}
    if not links:
        raise BlikaError("Observation catalogue has no usable explicit links")
    return links


def search_stations(stations: list[Station], query: str, limit: int = 80) -> list[Station]:
    """Exact ID/name first, then prefix, then token matches, ranked by priority."""
    q = normalize(query.strip().lstrip("#"))
    if not q:
        return []
    if q.isdecimal():
        exact = [station for station in stations if str(station.id) == q]
        if exact:
            return exact
    ranked = []
    for station in stations:
        name, label = normalize(station.name), normalize(station.search_name)
        if q == name or q == label:
            rank = 0
        elif name.startswith(q):
            rank = 1
        elif all(token in label for token in q.split()):
            rank = 2
        else:
            continue
        ranked.append((rank, -station.priority, label, station.id, station))
    ranked.sort(key=lambda item: item[:4])
    return [item[-1] for item in ranked[:limit]]


# Blika's web symbols and their equivalent Home Assistant conditions.
_CONDITIONS = {
    "clear": "sunny", "sunny": "sunny", "mostly sunny": "partlycloudy",
    "mostlysunny": "partlycloudy", "partlysunny": "partlycloudy",
    "partlycloudy": "partlycloudy", "mostlycloudy": "cloudy",
    "cloudy": "cloudy", "overcast": "cloudy", "fog": "fog", "hazy": "fog",
    "rain": "rainy", "chancerain": "rainy", "showers": "rainy",
    "drizzle": "rainy", "flurries": "snowy", "chanceflurries": "snowy",
    "snow": "snowy", "chancesnow": "snowy", "sleet": "snowy-rainy",
    "chancesleet": "snowy-rainy", "rainandsnow": "snowy-rainy",
    "freezingrain": "rainy", "hail": "hail", "tstorms": "lightning-rainy",
    "chancetstorms": "lightning-rainy", "thunderstorm": "lightning-rainy",
    "nt_clear": "clear-night", "nt_sunny": "clear-night",
    "windy": "windy", "pouring": "pouring",
}


def condition(symbol: Any, *, nighttime: bool = False) -> str | None:
    if not isinstance(symbol, str):
        return None
    key = symbol.strip().lower()
    result = _CONDITIONS.get(key)
    if result is None and key.startswith("nt_"):
        result = _CONDITIONS.get(key[3:])
    if result == "sunny" and nighttime:
        return "clear-night"
    return result


def is_night(when: datetime, station: Station) -> bool:
    """Approximate solar altitude at the forecast station, not HA's home."""
    when = when.astimezone(UTC)
    hour = when.hour + when.minute / 60
    gamma = 2 * math.pi / 365 * (when.timetuple().tm_yday - 1 + (hour - 12) / 24)
    equation = 229.18 * (0.000075 + 0.001868 * math.cos(gamma)
                         - 0.032077 * math.sin(gamma) - 0.014615 * math.cos(2 * gamma)
                         - 0.040849 * math.sin(2 * gamma))
    decl = (0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
            - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
            - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma))
    angle = math.radians((hour * 60 + equation + 4 * station.longitude) / 4 - 180)
    lat = math.radians(station.latitude)
    sin_alt = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(angle)
    return sin_alt < math.sin(math.radians(-0.833))


@dataclass(frozen=True)
class Hour:
    time: datetime
    run: datetime | None
    symbol: str | None
    temperature: float | None
    humidity: float | None
    pressure: float | None
    wind_speed: float | None
    wind_bearing: float | None
    precipitation: float | None
    cloud: float | None
    resolution_km: float | None = None

    def forecast(self, station: Station) -> dict[str, Any]:
        data = {
            "datetime": self.time.isoformat(),
            "condition": condition(self.symbol, nighttime=is_night(self.time, station)),
            "native_temperature": self.temperature,
            "humidity": self.humidity,
            "native_pressure": self.pressure,
            "native_wind_speed": self.wind_speed,
            "wind_bearing": self.wind_bearing,
            "native_precipitation": self.precipitation,
            "cloud_coverage": self.cloud,
        }
        return {key: value for key, value in data.items() if value is not None}


def parse_hours(payload: Any, station_id: int, day: date | None = None) -> list[Hour]:
    if not isinstance(payload, list):
        raise BlikaError("Hourly forecast is not a list")
    hours: dict[datetime, Hour] = {}
    for row in payload:
        if not isinstance(row, dict) or number(row.get("stodid")) != station_id:
            continue
        when = stamp(row.get("dags_spar"))
        temp = bounded(row.get("t2"), -90, 70)
        if when is None or (day is not None and when.date() != day) or when.minute or when.second or temp is None:
            continue
        item = Hour(
            when, stamp(row.get("dags_keyrsla")), row.get("merki"), temp,
            bounded(row.get("rh2"), 0, 100), bounded(row.get("slp"), 800, 1150),
            bounded(row.get("f10"), 0, 150), bounded(row.get("d10"), 0, 360),
            bounded(row.get("r"), 0, 1000), bounded(row.get("tcc"), 0, 100),
            bounded(row.get("upplausn"), 0.1, 100),
        )
        prev = hours.get(when)
        if prev is None or (item.run or when) >= (prev.run or when):
            hours[when] = item
    if payload and not hours:
        raise BlikaError("Forecast contained no valid hours for the requested station and day")
    return sorted(hours.values(), key=lambda item: item.time)


def current_hour(hours: list[Hour], now: datetime) -> Hour | None:
    """Use the current hour only; do not present old or future forecasts as current."""
    target = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    return next((hour for hour in hours if hour.time == target), None)


def display_hour(hours: list[Hour], now: datetime, *, allow_next: bool = False) -> Hour | None:
    """Use the exact hour, or explicitly permit a next-hour estimate for legacy data."""
    point = current_hour(hours, now)
    if point is not None or not allow_next:
        return point
    next_hour = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return next((hour for hour in hours if hour.time == next_hour), None)


def daily_forecasts(hours: list[Hour], now: datetime) -> list[dict[str, Any]]:
    """Combine only complete UTC days. Never report partial-day high/low as full-day."""
    groups: dict[date, list[Hour]] = defaultdict(list)
    for hour in hours:
        if hour.time.date() >= now.astimezone(UTC).date():
            groups[hour.time.date()].append(hour)
    result = []
    for day, points in sorted(groups.items()):
        if len({p.time.hour for p in points}) != 24:
            continue
        temperatures = [p.temperature for p in points if p.temperature is not None]
        if len(temperatures) != 24:
            continue
        # Use most frequent daytime symbol; break ties using proximity to noon.
        daytime = sorted((p for p in points if 8 <= p.time.hour < 20), key=lambda p: abs(p.time.hour - 12))
        symbols = [condition(p.symbol) for p in daytime]
        frequencies = Counter(symbol for symbol in symbols if symbol)
        record: dict[str, Any] = {
            "datetime": datetime.combine(day, datetime.min.time(), tzinfo=UTC).isoformat(),
            "native_temperature": max(temperatures),
            "native_templow": min(temperatures),
        }
        if frequencies:
            record["condition"] = frequencies.most_common(1)[0][0]
        if all(p.precipitation is not None for p in points):
            record["native_precipitation"] = sum(p.precipitation for p in points)
        result.append(record)
    return result


@dataclass(frozen=True)
class Observation:
    id: int
    name: str
    time: datetime
    temperature: float | None
    humidity: float | None
    pressure: float | None
    wind_speed: float | None
    wind_bearing: float | None
    wind_gust: float | None
    latitude: float | None
    longitude: float | None

    def is_fresh(self, now: datetime) -> bool:
        return timedelta(minutes=-5) <= now - self.time <= OBS_MAX_AGE


def parse_observations(payload: str, station_id: int) -> Observation | None:
    """Select the newest usable record from a CSV with explicit station ID."""
    reader = csv.DictReader(io.StringIO(payload.lstrip("\ufeff")))
    if not reader.fieldnames or not {"vistod", "dags", "t"}.issubset(reader.fieldnames):
        raise BlikaError("Invalid observation CSV header")
    newest = None
    for row in reader:
        if number(row.get("vistod")) != station_id:
            continue
        when = stamp(row.get("dags"))
        temp = bounded(row.get("t"), -90, 70)
        if when is None:
            continue
        item = Observation(
            station_id, clean_name(row.get("nafn")), when, temp, bounded(row.get("rh"), 0, 100),
            bounded(row.get("p"), 800, 1150), bounded(row.get("f"), 0, 150),
            bounded(row.get("d"), 0, 360), bounded(row.get("fg"), 0, 150),
            bounded(row.get("lat"), -90, 90), bounded(row.get("lon"), -180, 180),
        )
        if all(getattr(item, field) is None for field in (
                "temperature", "humidity", "pressure", "wind_speed", "wind_bearing", "wind_gust")):
            continue
        if newest is None or newest.time < item.time:
            newest = item
    return newest
