"""Lazy daily Home Assistant Store files, indexed without loading a whole year."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .rollup_data import purge_user
from .storage_helpers import VerifiedStore as Store


class RollupStorage:
    """Replace a day's aggregates atomically; retrying a day can never append duplicates."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Keep only a small date/timezone index in memory, never loaded day contents."""
        self.hass, self.entry_id = hass, entry_id
        self._lock = asyncio.Lock()
        self._index: Store[dict[str, str]] = Store(hass, 1, f"{DOMAIN}/{entry_id}/rollups/index")
        self._dates: dict[str, str] | None = None

    async def _load_index(self) -> dict[str, str]:
        if self._dates is None:
            self._dates = await self._index.async_load() or {}
        return self._dates

    def _store(self, day: str) -> Store[dict[str, Any]]:
        parsed = date.fromisoformat(day)
        return Store(
            self.hass,
            1,
            f"{DOMAIN}/{self.entry_id}/rollups/{parsed.year}/{parsed.isoformat()}.day",
        )

    async def dates(self) -> dict[str, str]:
        """Read the index only; generations can stream one requested day at a time."""
        async with self._lock:
            return dict(await self._load_index())

    async def get(self, day: str, timezone: str) -> dict[str, Any] | None:
        """Never reinterpret local-hour aggregates recorded under a different timezone."""
        async with self._lock:
            if (await self._load_index()).get(day) != timezone:
                return None
            data = await self._store(day).async_load()
            return data if data and data.get("timezone") == timezone else None

    async def put(self, day: str, data: dict[str, Any]) -> None:
        """Index first so an interrupted/failed commit is discoverable for retry and removal."""
        async with self._lock:
            dates = await self._load_index()
            if dates.get(day) != data["timezone"]:
                updated = {**dates, day: data["timezone"]}
                await self._index.async_save(updated)
                self._dates = updated
            await self._store(day).async_save(data)

    async def purge_user(self, user_id: str) -> None:
        """Remove every saved actor/private-source reduction belonging to an opted-out user."""
        async with self._lock:
            for day in await self._load_index():
                data = await self._store(day).async_load()
                if data is not None:
                    changed = await self.hass.async_add_executor_job(purge_user, data, user_id)
                    if changed:
                        await self._store(day).async_save(data)
                await asyncio.sleep(0)

    async def remove(self) -> None:
        """Delete only this config entry's indexed daily files and index."""
        async with self._lock:
            for day in await self._load_index():
                await self._store(day).async_remove()
            await self._index.async_remove()
            self._dates = {}
