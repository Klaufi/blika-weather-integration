"""Versioned multi-location configuration and stable identities."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from .const import CONF_ENTITY_UID, CONF_OBSERVATION, CONF_STATION, CONF_LOCATIONS, CONF_ENABLE_OBSERVATIONS
from .model import Station


@dataclass(frozen=True)
class Location:
    station: Station
    uid: str

    def to_dict(self) -> dict[str, Any]:
        return {CONF_STATION: self.station.to_dict(), CONF_ENTITY_UID: self.uid}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> Location:
        return cls(Station(**value[CONF_STATION]), value[CONF_ENTITY_UID])


def effective_settings(data: Mapping[str, Any], options: Mapping[str, Any]) -> dict[str, Any]:
    """Read beta.3 settings, or migrate effective beta.1/beta.2 settings."""
    if CONF_LOCATIONS in options or CONF_LOCATIONS in data:
        return {
            CONF_LOCATIONS: options.get(CONF_LOCATIONS, data.get(CONF_LOCATIONS, [])),
            CONF_ENABLE_OBSERVATIONS: options.get(
                CONF_ENABLE_OBSERVATIONS, data.get(CONF_ENABLE_OBSERVATIONS, False)),
        }
    # Old Configure stored changes in options. Preserve the original unique ID,
    # not the (potentially changed) forecast station's ID.
    old_station = data[CONF_STATION]
    selected = options.get(CONF_STATION, old_station)
    uid = data.get(CONF_ENTITY_UID) or f"blika_{old_station['id']}"
    return {
        CONF_LOCATIONS: [Location(Station(**selected), uid).to_dict()],
        # Preserve opt-in, but never trust a previously entered arbitrary
        # measurement ID. Resolve it against Blika's own mapping at setup.
        CONF_ENABLE_OBSERVATIONS: bool(options.get(CONF_OBSERVATION, data.get(CONF_OBSERVATION))),
    }


def locations_from_settings(settings: Mapping[str, Any]) -> list[Location]:
    return [Location.from_dict(item) for item in settings[CONF_LOCATIONS]]


def updated_locations(old: list[Location], selected: list[Station]) -> list[Location]:
    """Keep selected locations' identities; retain the original single-slot UX."""
    previous = {loc.station.id: loc.uid for loc in old}
    if len(old) == len(selected) == 1:
        # Changing the only station continues to control the existing entity.
        return [Location(selected[0], old[0].uid)]
    result = []
    for station in selected:
        result.append(Location(station, previous.get(station.id) or f"blika_{uuid4().hex}"))
    return result


def configured_station_ids(entries, exclude_entry_id: str | None = None) -> set[int]:
    return {
        loc.station.id
        for entry in entries
        if entry.entry_id != exclude_entry_id and entry.source != "ignore"
        for loc in locations_from_settings(effective_settings(entry.data, entry.options))
    }


def group_title(locations: list[Location]) -> str:
    if len(locations) == 1:
        return f"Blika {locations[0].station.search_name}"
    if len(locations) <= 3:
        return "Blika " + ", ".join(loc.station.search_name for loc in locations)
    return f"Blika · {len(locations)}"
