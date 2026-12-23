"""Shared settings and stable identities for setup, Configure, and Reconfigure."""

from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from .const import CONF_ENTITY_UID, CONF_OBSERVATION, CONF_STATION
from .model import Station


def effective_settings(data: Mapping[str, Any], options: Mapping[str, Any]) -> dict[str, Any]:
    """Options change the forecast source; immutable entry identity stays in data."""
    result = dict(data)
    for key in (CONF_STATION, CONF_OBSERVATION):
        if key in options:
            result[key] = options[key]
    return result


def entity_uid(data: Mapping[str, Any]) -> str:
    """Preserve the pre-v2 unique ID for existing dashboards."""
    return data.get(CONF_ENTITY_UID) or f"blika_{data[CONF_STATION]['id']}"


def new_entry_settings(station: Station, observation_id: int | None) -> tuple[str, dict[str, Any]]:
    """New entries have their own identity independent of the selected station."""
    instance_id = uuid4().hex
    return instance_id, {
        CONF_STATION: station.to_dict(),
        CONF_OBSERVATION: observation_id,
        CONF_ENTITY_UID: f"blika_{instance_id}",
    }


def observation_number(value: Any) -> int | None:
    """Optional observation ID: blank means disabled, malformed input is rejected."""
    value = str(value or "").strip()
    if not value:
        return None
    if not value.isascii() or not value.isdecimal() or len(value) > 9 or int(value) == 0:
        raise ValueError("Invalid observation station ID")
    return int(value)


def station_already_configured(entries, station_id: int, exclude_entry_id: str | None = None) -> bool:
    """Do not confuse an entry's original station with its currently configured station."""
    return any(
        entry.entry_id != exclude_entry_id
        and entry.source != "ignore"
        and effective_settings(entry.data, entry.options).get(CONF_STATION, {}).get("id") == station_id
        for entry in entries
    )
