"""Verify durable JSON commits instead of treating a completed Store call as success."""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from collections.abc import Iterable, Mapping, Sequence
import json
import operator
from typing import Any

from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.storage import Store

from .work import async_join


def _normalized(data: object) -> Any:
    return json.loads(json.dumps(data, allow_nan=False))


class VerifiedStore[T: Mapping[str, Any] | Sequence[Any]](Store[T]):
    """Read back each completed write before callers acknowledge or expose its data."""

    async def async_save(self, data: T) -> None:
        """Drain a started commit and reject silent failures or deferred shutdown writes."""
        await async_join(self._async_save_verified(data))

    async def _async_save_verified(self, data: T) -> None:
        stopping = {CoreState.stopping, CoreState.final_write, CoreState.stopped}
        if self.hass.state in stopping:
            raise OSError("Wrapped storage writes stopped during shutdown")
        expected = await self.hass.async_add_executor_job(_normalized, data)
        if self.hass.state in stopping:
            raise OSError("Wrapped storage writes stopped during shutdown")
        await super().async_save(data)
        reloaded: Store[T] = Store(
            self.hass, self.version, self.key, minor_version=self.minor_version
        )
        loaded = await reloaded.async_load()
        # A whole year of recaps is large: compare off the event loop.
        if await self.hass.async_add_executor_job(operator.ne, loaded, expected):
            raise OSError("Wrapped storage write could not be verified")


class PeriodStorage[P, T: Mapping[str, Any] | Sequence[Any], I: Mapping[str, Any] | Sequence[Any]](
    ABC
):
    """An entry's index file plus lazily loaded per-period files (years or days)."""

    def __init__(self, hass: HomeAssistant, entry_id: str, index: VerifiedStore[I]) -> None:
        """Serialize every read and commit of this entry's index and period files."""
        self.hass, self.entry_id = hass, entry_id
        self._lock = asyncio.Lock()
        self._index = index

    @abstractmethod
    async def _periods(self) -> Iterable[P]:
        """Return the indexed periods that may have a file."""

    @abstractmethod
    def _store(self, period: P) -> VerifiedStore[T]:
        """Return the file holding one period."""

    @abstractmethod
    async def _without_user(self, data: T, user_id: str) -> T | None:
        """Return the period without this user's data, or None when nothing belonged to them."""

    async def _load(self, period: P) -> T | None:
        return await self._store(period).async_load()

    async def _commit(self, period: P, data: T) -> None:
        await self._store(period).async_save(data)

    def _removed(self) -> None:  # noqa: B027 -- optional hook; most stores cache nothing
        """Forget cached state once every file is deleted."""

    async def purge_user(self, user_id: str) -> None:
        """Remove every saved period's data belonging to an opted-out user."""
        async with self._lock:
            for period in await self._periods():
                data = await self._load(period)
                if data is not None:
                    updated = await self._without_user(data, user_id)
                    if updated is not None:
                        await self._commit(period, updated)
                await asyncio.sleep(0)

    async def remove(self) -> None:
        """Delete only this config entry's indexed period files and index."""
        async with self._lock:
            for period in await self._periods():
                await self._store(period).async_remove()
            await self._index.async_remove()
            self._removed()
