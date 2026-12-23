"""Blika Weather: one config entry can contain multiple independent locations."""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .api import BlikaClient
from .configuration import effective_settings, locations_from_settings
from .const import CONF_ENABLE_OBSERVATIONS, CONF_OBSERVATION_MAPPING, DOMAIN, OBS_FIELDS
from .coordinator import BlikaCoordinator, BlikaRuntime, ObservationCoordinator
from .model import BlikaError

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.WEATHER, Platform.SENSOR]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Preserve existing weather entity IDs and effective settings on upgrade."""
    if entry.version > 3:
        return False
    if entry.version < 3:
        settings = effective_settings(entry.data, entry.options)
        hass.config_entries.async_update_entry(entry, version=3, data=settings, options={})
    return True


def _remove_obsolete_entities(hass: HomeAssistant, entry: ConfigEntry, runtime: BlikaRuntime) -> None:
    """Only remove entities of this entry that were deselected in configuration."""
    registry = er.async_get(hass)
    active_weather = {c.entity_uid for c in runtime.forecasts}
    active_sensors = {
        f"{c.entity_uid}_obs_{runtime.observations[c.station.id].station_id}_{field}"
        for c in runtime.forecasts if c.station.id in runtime.observations
        for field in OBS_FIELDS
    }
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.platform != DOMAIN:
            continue
        if entity.domain == "weather" and entity.unique_id not in active_weather:
            registry.async_remove(entity.entity_id)
        elif entity.domain == "sensor" and entity.unique_id not in active_sensors:
            # A mapping outage is not consent to delete active locations' sensors.
            if (runtime.observations_enabled and not runtime.mapping_available
                    and any(entity.unique_id.startswith(f"{uid}_obs_") for uid in active_weather)):
                continue
            registry.async_remove(entity.entity_id)
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        owner = getattr(device, "config_entry_id", None)
        owned_only = (owner == entry.entry_id if owner is not None
                      else device.config_entries == {entry.entry_id})
        if (owned_only
                and any(d == DOMAIN for d, _ in device.identifiers)
                and not any((DOMAIN, uid) in device.identifiers for uid in active_weather)):
            devices.async_remove_device(device.id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    settings = effective_settings(entry.data, entry.options)
    locations = locations_from_settings(settings)
    client = BlikaClient(async_get_clientsession(hass))
    forecasts = [BlikaCoordinator(hass, entry, client, loc) for loc in locations]
    enabled = settings[CONF_ENABLE_OBSERVATIONS]
    mapping = {}
    mapping_available = not enabled
    if enabled:
        # This mapping is independent of forecast access. Do not let an
        # observation catalogue outage prevent the forecasts from working.
        try:
            mapping = await client.observation_mapping()
        except BlikaError as exc:
            _LOGGER.warning("Cannot retrieve Blika observation links: %s", exc)
            mapping = {int(k): int(v) for k, v in entry.data.get(CONF_OBSERVATION_MAPPING, {}).items()}
        else:
            mapping_available = True
            saved = {str(k): v for k, v in mapping.items()
                     if k in {loc.station.id for loc in locations}}
            if saved != entry.data.get(CONF_OBSERVATION_MAPPING, {}):
                hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_OBSERVATION_MAPPING: saved})

    obs_sources = {
        oid: ObservationCoordinator(hass, entry, client, oid)
        for oid in {mapping[loc.station.id] for loc in locations if loc.station.id in mapping}
    }
    observations = {loc.station.id: obs_sources[mapping[loc.station.id]]
                    for loc in locations if loc.station.id in mapping}
    runtime = BlikaRuntime(forecasts, observations, enabled, mapping_available)
    entry.runtime_data = runtime

    # Individual polling failures must not block unrelated forecasts or
    # measurements. Register even unavailable entities, which retry on schedule.
    await asyncio.gather(*(c.async_refresh() for c in [*forecasts, *obs_sources.values()]))
    _remove_obsolete_entities(hass, entry, runtime)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
