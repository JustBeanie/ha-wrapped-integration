"""Versioned recaps in lazy per-year Home Assistant Store files."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .models import Recap, RecapKey
from .storage_helpers import VerifiedStore as Store

# Regenerating a period appends a full card set; older versions are only history, so keep a few.
MAX_RECAP_VERSIONS = 3


class RecapStorage:
    """Keep the newest committed versions of each recap, loading only requested years."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Use entry-specific storage so remove/re-add cannot mix users or versions."""
        self.hass = hass
        self.entry_id = entry_id
        self._stores: dict[int, Store[list[dict[str, Any]]]] = {}
        self._years: dict[int, list[dict[str, Any]]] = {}
        self._index: Store[list[int]] = Store(hass, 1, f"{DOMAIN}/{entry_id}/index")
        self._lock = asyncio.Lock()

    async def _load_year(self, year: int) -> list[dict[str, Any]]:
        if year not in self._years:
            store: Store[list[dict[str, Any]]] = Store(
                self.hass, 1, f"{DOMAIN}/{self.entry_id}/{year}.recaps"
            )
            self._stores[year] = store
            self._years[year] = await store.async_load() or []
        return self._years[year]

    async def get(self, key: RecapKey) -> Recap | None:
        """Return the latest saved version for this exact scope and owner."""
        async with self._lock:
            return await self._get(key)

    async def _get(self, key: RecapKey) -> Recap | None:
        items = await self._load_year(key.year)
        matching = [item for item in items if _matches(item, key)]
        if not matching:
            return None
        item = max(matching, key=lambda value: int(value["version"]))
        generated = dt_util.parse_datetime(item["generated"])
        if generated is None:
            raise ValueError("Invalid recap generation timestamp")
        return Recap(
            key,
            generated,
            int(item["version"]),
            tuple(item["cards"]),
            item.get("skipped", {}),
            tuple(item.get("capabilities", [])),
            item.get("unavailable", {}),
            item.get("_privacy_token", ""),
            item.get("narration"),
            int(item.get("engine", 0)),
        )

    async def save(self, recap: Recap) -> None:
        """Commit storage before publishing readiness; a failed write preserves prior data."""
        async with self._lock:
            await self._save(recap)

    async def _save(self, recap: Recap) -> None:
        items = await self._load_year(recap.key.year)
        years = await self._index.async_load() or []
        if recap.key.year not in years:
            await self._index.async_save(sorted([*years, recap.key.year]))
        updated = [
            *_pruned(items, recap.key),
            {**recap.as_dict(), "_privacy_token": recap.privacy_token},
        ]
        await self._stores[recap.key.year].async_save(updated)
        self._years[recap.key.year] = updated

    async def purge_user(self, user_id: str) -> None:
        """Remove every saved period and version belonging to an opted-out user."""
        async with self._lock:
            for year in await self._index.async_load() or []:
                items = await self._load_year(year)
                updated = await self.hass.async_add_executor_job(_without_user, items, user_id)
                if updated is not None:
                    await self._stores[year].async_save(updated)
                    self._years[year] = updated

    async def remove(self) -> None:
        """Remove only this integration entry's recap files when it is deleted."""
        async with self._lock:
            await self._remove()

    async def _remove(self) -> None:
        for year in await self._index.async_load() or []:
            await self._load_year(year)
            await self._stores[year].async_remove()
        await self._index.async_remove()


def _matches(item: dict[str, Any], key: RecapKey) -> bool:
    """Return whether a stored version belongs to this exact scope, period and owner."""
    return all(item.get(k) == v for k, v in key.as_dict().items()) and all(
        item.get(k) == getattr(key, k) for k in ("month", "start", "end")
    )


def _pruned(items: list[dict[str, Any]], key: RecapKey) -> list[dict[str, Any]]:
    """Drop this key's oldest versions so a new one keeps it at MAX_RECAP_VERSIONS."""
    versions = sorted(int(item["version"]) for item in items if _matches(item, key))
    stale = set(versions[: max(len(versions) - MAX_RECAP_VERSIONS + 1, 0)])
    return [item for item in items if not (_matches(item, key) and int(item["version"]) in stale)]


def _without_user(items: list[dict[str, Any]], user_id: str) -> list[dict[str, Any]] | None:
    """Return the year without this user's recaps, or None when nothing belonged to them."""
    updated = [
        item
        for item in items
        if not (item.get("scope") == "user" and item.get("user_id") == user_id)
    ]
    return updated if len(updated) != len(items) else None
