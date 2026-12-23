"""Async client for the publicly reachable Blika endpoints."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
import json
from typing import Any

import aiohttp

from .const import API_BASE, CATALOG_URL, MODEL_WN3, OBS_MAPPING_URL, MAX_CONCURRENT_REQUESTS
from .model import BlikaError, Hour, Observation, Station, model_for_station, parse_catalog, parse_hours, parse_observations, parse_observation_mapping


class BlikaClient:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self.session = session
        self._request_slots = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    async def _text(self, url: str, max_bytes: int) -> str:
        async with self._request_slots:
            return await self._request_text(url, max_bytes)

    async def _request_text(self, url: str, max_bytes: int) -> str:
        try:
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=25)) as response:
                response.raise_for_status()
                body = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        raise BlikaError("Blika response exceeded the size limit")
                # Catalog and API use UTF-8; a wrong response charset was observed in a browser.
                try:
                    return body.decode("utf-8-sig")
                except UnicodeDecodeError:
                    # Some older endpoints may actually emit a Western European encoding.
                    try:
                        return body.decode("cp1252")
                    except UnicodeDecodeError:
                        return body.decode("latin-1")
        except (aiohttp.ClientError, asyncio.TimeoutError, UnicodeError) as exc:
            raise BlikaError(f"Blika request failed: {exc}") from exc

    async def _json(self, url: str, max_bytes: int) -> Any:
        raw = await self._text(url, max_bytes)
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise BlikaError("Blika returned invalid JSON") from exc

    async def catalog(self) -> list[Station]:
        return parse_catalog(await self._json(CATALOG_URL, 8 * 1024 * 1024))

    async def hours(self, station_id: int, day: date) -> list[Hour]:
        url = f"{API_BASE}/GetWN3ForecastDag/{station_id}/{day.year}/{day.month}/{day.day}/"
        return parse_hours(await self._json(url, 1024 * 1024), station_id, day)

    async def legacy_hours(self, station_id: int) -> list[Hour]:
        """Nationwide legacy hourly forecasts (one request for the full series)."""
        url = f"{API_BASE}/GetBlikaForecast1klst/{station_id}/"
        return parse_hours(await self._json(url, 4 * 1024 * 1024), station_id)

    async def validate_forecast(self, station_id: int, now: datetime | None = None) -> bool:
        """Verify only the chosen station and the correct forecast model."""
        now = now or datetime.now(UTC)
        current = now.replace(minute=0, second=0, microsecond=0)
        if model_for_station(station_id) == MODEL_WN3:
            points = await self.hours(station_id, now.date())
            if not any(point.time >= current for point in points):
                points = await self.hours(station_id, now.date() + timedelta(days=1))
        else:
            points = await self.legacy_hours(station_id)
        return any(current <= point.time < current + timedelta(days=2) for point in points)

    async def observation_mapping(self) -> dict[int, int]:
        return parse_observation_mapping(await self._json(OBS_MAPPING_URL, 8 * 1024 * 1024))

    async def observation(self, station_id: int) -> Observation | None:
        url = f"{API_BASE}/faAthuganir/{station_id}"
        return parse_observations(await self._text(url, 2 * 1024 * 1024), station_id)
