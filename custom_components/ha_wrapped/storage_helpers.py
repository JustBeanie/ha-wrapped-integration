"""Verify durable JSON commits instead of treating a completed Store call as success."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
import operator
from typing import Any

from homeassistant.core import CoreState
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
