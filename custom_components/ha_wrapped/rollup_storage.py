"""Lazy daily Home Assistant Store files, indexed without loading a whole year."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .rollup_data import purge_user
from .storage_helpers import VerifiedStore as Store

# Index values are a day's timezone once its file is committed. This prefix marks an entry
# written before its file (an interrupted commit) or inherited from index 1.1, which never
# recorded whether the file write finished; such a day is confirmed by loading it once.
UNCONFIRMED = "?"


def _timezone(value: str | None) -> str | None:
    return value.removeprefix(UNCONFIRMED) if value is not None else None


class _IndexStore(Store[dict[str, str]]):
    """Index 1.2 records which days' files are known to be committed."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, str]
    ) -> dict[str, str]:
        return {
            day: value if value.startswith(UNCONFIRMED) else f"{UNCONFIRMED}{value}"
            for day, value in old_data.items()
        }


class RollupStorage:
    """Replace a day's aggregates atomically; retrying a day can never append duplicates."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Keep only a small date/timezone index in memory, never loaded day contents."""
        self.hass, self.entry_id = hass, entry_id
        self._lock = asyncio.Lock()
        self._index = _IndexStore(hass, 1, f"{DOMAIN}/{entry_id}/rollups/index", minor_version=2)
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
            return {
                day: value.removeprefix(UNCONFIRMED)
                for day, value in (await self._load_index()).items()
            }

    async def committed(self, timezone: str) -> set[str]:
        """Days saved under this timezone, from the index alone once each day is confirmed."""
        async with self._lock:
            dates = await self._load_index()
            confirmed: dict[str, str] = {}
            for day, value in dates.items():
                if value == f"{UNCONFIRMED}{timezone}":
                    data = await self._store(day).async_load()
                    if data and data.get("timezone") == timezone:
                        confirmed[day] = timezone
                    await asyncio.sleep(0)
            if confirmed:
                dates = {**dates, **confirmed}
                await self._index.async_save(dates)
                self._dates = dates
            return {day for day, value in dates.items() if value == timezone}

    async def get(self, day: str, timezone: str) -> dict[str, Any] | None:
        """Never reinterpret local-hour aggregates recorded under a different timezone."""
        async with self._lock:
            if _timezone((await self._load_index()).get(day)) != timezone:
                return None
            data = await self._store(day).async_load()
            return data if data and data.get("timezone") == timezone else None

    async def put(self, day: str, data: dict[str, Any]) -> None:
        """Index first so an interrupted/failed commit is discoverable for retry and removal.

        The entry stays unconfirmed until the file is verified, so catch-up can trust the
        index without loading days. Rewriting an already committed day needs no marker: the
        file is replaced atomically and the old version stays valid if the write fails.
        """
        timezone = data["timezone"]
        async with self._lock:
            dates = await self._load_index()
            if dates.get(day) == timezone:
                await self._store(day).async_save(data)
                return
            if dates.get(day) != f"{UNCONFIRMED}{timezone}":
                dates = {**dates, day: f"{UNCONFIRMED}{timezone}"}
                await self._index.async_save(dates)
                self._dates = dates
            await self._store(day).async_save(data)
            dates = {**dates, day: timezone}
            await self._index.async_save(dates)
            self._dates = dates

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
