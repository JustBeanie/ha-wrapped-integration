"""Versioned recaps in lazy per-year Home Assistant Store files."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .models import Recap, RecapKey


class RecapStorage:
    """Keep every committed version, loading only requested years."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Use entry-specific storage so remove/re-add cannot mix users or versions."""
        self.hass = hass
        self.entry_id = entry_id
        self._stores: dict[int, Store[list[dict[str, Any]]]] = {}
        self._years: dict[int, list[dict[str, Any]]] = {}
        self._index: Store[list[int]] = Store(hass, 1, f"{DOMAIN}/{entry_id}/index")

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
        items = await self._load_year(key.year)
        matching = [
            item
            for item in items
            if all(item.get(k) == v for k, v in key.as_dict().items())
            and all(item.get(k) == getattr(key, k) for k in ("month", "start", "end"))
        ]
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
        )

    async def save(self, recap: Recap) -> None:
        """Commit storage before publishing readiness; a failed write preserves prior data."""
        items = await self._load_year(recap.key.year)
        years = await self._index.async_load() or []
        if recap.key.year not in years:
            await self._index.async_save(sorted([*years, recap.key.year]))
        updated = [*items, recap.as_dict()]
        await self._stores[recap.key.year].async_save(updated)
        self._years[recap.key.year] = updated

    async def remove(self) -> None:
        """Remove only this integration entry's recap files when it is deleted."""
        for year in await self._index.async_load() or []:
            await self._load_year(year)
            await self._stores[year].async_remove()
        await self._index.async_remove()
