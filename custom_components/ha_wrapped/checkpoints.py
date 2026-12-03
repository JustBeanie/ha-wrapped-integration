"""Bounded, entry-owned computation checkpoints, distinct from published recaps."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import hashlib
import json
import logging
import re
from typing import Any

from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .work import async_join

FORMAT = 1
MAX_ATTEMPTS = 8
MAX_FILES = 128
MAX_ENTITIES = 4096
_LOGGER = logging.getLogger(__name__)


def digest(value: object) -> str:
    """Hash deterministic descriptors without putting identifiers in file paths."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class CheckpointStorage:
    """Index files before writing them; eviction and removal touch only this entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Bind an index and a transaction lock without loading any payloads."""
        self.hass = hass
        self.prefix = f"{DOMAIN}/{entry_id}/computations"
        self.index: Store[dict[str, list[str]]] = Store(hass, FORMAT, f"{self.prefix}/index")
        self.lock = asyncio.Lock()

    def _store(self, attempt: str, source: str, month: str) -> Store[dict[str, Any]]:
        if not (
            re.fullmatch(r"[a-f0-9]{64}", attempt)
            and re.fullmatch(r"S[0-9]+", source)
            and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month)
        ):
            raise ValueError("Invalid computation checkpoint key")
        return Store(self.hass, FORMAT, f"{self.prefix}/{attempt}/{source}/{month}")

    async def _save[T: dict[str, Any]](self, store: Store[T], data: T) -> None:
        # Store defers writes during stopping and may log/suppress disk write errors.
        # A checkpoint index must be durable before any private payload is written.
        if self.hass.state in {CoreState.stopping, CoreState.final_write, CoreState.stopped}:
            raise OSError("Computation checkpoint writes stopped during shutdown")
        await store.async_save(data)
        reloaded: Store[T] = Store(self.hass, FORMAT, store.key)
        if await reloaded.async_load() != data:
            raise OSError("Computation checkpoint write could not be verified")

    async def get(self, attempt: str, source: str, month: str) -> dict[str, Any]:
        """Load one provider/month, never an entire year or every abandoned attempt."""
        async with self.lock:
            return await self._store(attempt, source, month).async_load() or {}

    async def put(self, attempt: str, source: str, month: str, data: dict[str, Any]) -> None:
        """Persist completed entity reductions with index-first crash discoverability."""
        store = self._store(attempt, source, month)
        if len(data) > MAX_ENTITIES:
            raise ValueError("Computation checkpoint entity bound exceeded")
        file = f"{source}/{month}"
        async with self.lock:
            index = await self.index.async_load() or {}
            files = index.setdefault(attempt, [])
            if file not in files:
                if len(files) >= MAX_FILES:
                    raise ValueError("Computation checkpoint file bound exceeded")
                files.append(file)
                await self._save(self.index, index)
            # Keep interrupted evictions discoverable until their files are deleted.
            while len(index) > MAX_ATTEMPTS:
                oldest = next(key for key in index if key != attempt)
                await self._remove_attempt(oldest, index[oldest])
                del index[oldest]
                await self._save(self.index, index)
            await self._save(store, data)

    async def _remove_attempt(self, attempt: str, files: list[str]) -> None:
        for file in files:
            source, month = file.split("/")
            await self._store(attempt, source, month).async_remove()

    async def remove(self) -> None:
        """Erase all computation reductions on opt-out or config-entry removal."""
        async with self.lock:
            for attempt, files in (await self.index.async_load() or {}).items():
                await self._remove_attempt(attempt, files)
            await self.index.async_remove()


class CheckpointSession:
    """Reuse one unfinished version only while the full current privacy snapshot agrees."""

    def __init__(
        self,
        *,
        storage: CheckpointStorage,
        key: dict[str, Any],
        privacy_token: str,
        version: int,
        publication_lock: asyncio.Lock,
        guard: Callable[[], Awaitable[None]],
    ) -> None:
        """Separate scope, period, consent, topology, timezone and next recap version."""
        self.storage = storage
        self.attempt = digest([FORMAT, key, privacy_token, version])
        self.publication_lock = publication_lock
        self.guard = guard
        self.failed = False

    async def get(self, source: str, month: str) -> dict[str, Any]:
        """Read optional checkpoints without making recorder data depend on cache availability."""
        await self.guard()
        if self.failed:
            return {}
        try:
            data = await self.storage.get(self.attempt, source, month)
        except (OSError, ValueError, TypeError) as err:
            self._fail(err)
            return {}
        if not isinstance(data, dict) or len(data) > MAX_ENTITIES:
            self._fail(ValueError("Invalid computation checkpoint shape or bound"))
            return {}
        await self.guard()
        return data

    async def put(self, source: str, month: str, data: dict[str, Any]) -> None:
        """Keep the privacy lock until a started checkpoint write finishes or fails."""
        if self.failed:
            return
        async with self.publication_lock:
            await self.guard()
            try:
                await async_join(self.storage.put(self.attempt, source, month, data))
            except (OSError, ValueError, TypeError) as err:
                self._fail(err)
            await self.guard()

    def _fail(self, err: Exception) -> None:
        self.failed = True
        _LOGGER.warning(
            "Computation checkpoints unavailable (%s); continuing from recorder", type(err).__name__
        )
