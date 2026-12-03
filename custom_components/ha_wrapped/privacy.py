"""Persistent per-user opt-outs, separate from administrator-owned options."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN

SIGNAL_PRIVACY_CHANGED = f"{DOMAIN}_privacy_changed"


class PrivacyPreferences:
    """Commit a privacy revision before making a successful preference change visible."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Use only this config entry's storage namespace."""
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}/{entry_id}/privacy")
        self._lock = asyncio.Lock()
        self._loaded = False
        self.opted_out: frozenset[str] = frozenset()
        self.revision = 0

    async def _load(self) -> None:
        if not self._loaded:
            data = await self._store.async_load() or {}
            self.opted_out = frozenset(data.get("opted_out", []))
            self.revision = int(data.get("revision", 0))
            self._loaded = True

    async def async_load(self) -> None:
        """Load preferences before exposing synchronous info or permission checks."""
        async with self._lock:
            await self._load()

    async def async_set(self, user_id: str, opted_out: bool) -> None:
        """Save only an authenticated caller's own preference, serialized across connections."""
        async with self._lock:
            await self._load()
            updated = (self.opted_out | {user_id}) if opted_out else (self.opted_out - {user_id})
            if updated == self.opted_out:
                return
            revision = self.revision + 1
            await self._store.async_save({"opted_out": sorted(updated), "revision": revision})
            self.opted_out, self.revision = frozenset(updated), revision

    async def async_remove(self) -> None:
        """Remove this entry's preferences when the integration is deleted."""
        await self._store.async_remove()
