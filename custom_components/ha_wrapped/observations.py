"""Event-driven device removal observations and restart-time Core-version baselines."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from datetime import datetime
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import __version__
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from ._compat import device_config_entry_ids
from .observation_storage import allows_snapshot
from .providers.access import async_source_policy
from .work import async_join

if TYPE_CHECKING:
    from .models import JobManager, WrappedConfigEntry

MAX_SOURCE_REFS = 32
MAX_PENDING = 256
INIT_ERROR = "Live observation storage could not be initialized; collection is paused."
WRITE_ERROR = "Live observations could not be saved; the next registry event will retry."
_LOGGER = logging.getLogger(__name__)


class ObservationCoordinator:
    """Listen only while nightly history is enabled; never poll or write other integrations."""

    def __init__(self, hass: HomeAssistant, entry: WrappedConfigEntry, jobs: JobManager) -> None:
        """Use the same consent and publication lock as daily rollups and opt-out cleanup."""
        self.hass, self.entry, self.jobs = hass, entry, jobs
        self.storage = jobs.observation_storage
        self._remove: list[Callable[[], None]] = []
        self._sources: dict[str, dict[str, Any]] = {}
        self._pending: list[tuple[datetime, dict[str, Any]]] = []
        self._task: asyncio.Task[None] | None = None
        self._start_task: asyncio.Task[None] | None = None
        self._generation = 0
        self.error: str | None = None

    @property
    def status(self) -> dict[str, Any]:
        """Expose health only; never source identifiers, owners or queued payloads."""
        return {"enabled": bool(self._remove), "pending": len(self._pending), "error": self.error}

    @callback
    def async_start(self) -> None:
        """Start collection in an entry-owned task so setup doesn't wait for storage or devices."""
        self._start_task = self.entry.async_create_background_task(
            self.hass, self.async_configure(), "ha_wrapped live observation start"
        )

    async def async_configure(self) -> None:
        """Start after successful setup, or detach immediately when collection is disabled."""
        if not self.jobs.settings.rollups_enabled:
            self.async_stop()
            return
        if self._remove:
            self._request_flush()
            return
        generation = self._generation
        try:
            await self.storage.start(__version__, dt_util.utcnow())
        except (OSError, ValueError):
            # A failed write or a corrupt index/year file pauses collection; the entry still loads.
            if generation == self._generation:
                self.error = INIT_ERROR
            _LOGGER.warning("Live observation storage could not be initialized")
            return
        if generation != self._generation or self._remove:
            return  # Stopped meanwhile, or a concurrent configure already attached.
        if self.error == INIT_ERROR:
            self.error = None
        self._sources.clear()
        devices = dr.async_get(self.hass).devices
        for device in devices.values() if isinstance(devices, Mapping) else devices:
            self._capture(device.id)
        self._remove = [
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._device_changed),
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._entity_changed),
        ]
        self._request_flush()

    @callback
    def async_stop(self) -> None:
        """Detach listeners and discard uncommitted private snapshots when disabled or unloaded."""
        self._generation += 1
        for remove in self._remove:
            remove()
        self._remove.clear()
        self._sources.clear()
        self._pending.clear()

    async def async_flush(self) -> None:
        """Wait for an already-started start or publication before entry task cancellation."""
        tasks = [task for task in (self._start_task, self._task) if task is not None]
        if tasks:
            await async_join(asyncio.gather(*tasks, return_exceptions=True))

    def _capture(self, device_id: str) -> None:
        device = dr.async_get(self.hass).async_get(device_id)
        if device is None:
            return
        old = self._sources.get(device_id, {})
        refs = {key: set(old.get(key, ())) for key in ("entities", "areas", "entries", "owners")}
        refs["entries"].update(device_config_entry_ids(device))
        if device.area_id:
            refs["areas"].add(device.area_id)
        unresolved = bool(old.get("unresolved", False))
        for entity in er.async_entries_for_device(er.async_get(self.hass), device_id):
            refs["entities"].add(entity.entity_id)
            if entity.area_id:
                refs["areas"].add(entity.area_id)
            if entity.domain == "person" or entity.platform == "mobile_app":
                owner = self._entity_owner(entity)
                if isinstance(owner, str):
                    refs["owners"].add(owner)
                else:
                    unresolved = True
        for entry_id in refs["entries"]:
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry and entry.domain == "mobile_app":
                owner = entry.data.get("user_id")
                if isinstance(owner, str):
                    refs["owners"].add(owner)
                else:
                    unresolved = True
        bounded = old.get("bounded", True) and sum(map(len, refs.values())) <= MAX_SOURCE_REFS
        self._sources[device_id] = {
            "device": device_id,
            "bounded": bounded,
            "unresolved": unresolved,
            **{key: sorted(values)[:MAX_SOURCE_REFS] for key, values in refs.items()},
        }

    def _entity_owner(self, entity: er.RegistryEntry) -> str | None:
        if entity.domain == "person":
            state = self.hass.states.get(entity.entity_id)
            owner = state.attributes.get("user_id") if state else None
        else:
            entry = (
                self.hass.config_entries.async_get_entry(entity.config_entry_id)
                if entity.config_entry_id
                else None
            )
            owner = entry.data.get("user_id") if entry else None
        return owner if isinstance(owner, str) else None

    @callback
    def _entity_changed(self, event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        entity = er.async_get(self.hass).async_get(event.data["entity_id"])
        if entity and entity.device_id:
            self._capture(entity.device_id)
        # Removed/renamed entity identifiers remain in the device's exclusion snapshot.

    @callback
    def _device_changed(self, event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        device_id = event.data["device_id"]
        if event.data["action"] != "remove":
            self._capture(device_id)
            return
        source = self._sources.pop(device_id, None)
        if source is None:
            return
        if len(self._pending) >= MAX_PENDING:
            self.error = (
                "Live observations exceeded the pending bound; some removals were not retained."
            )
            return
        self._pending.append((event.time_fired, source))
        self._request_flush()

    @callback
    def _request_flush(self) -> None:
        if self._pending and (self._task is None or self._task.done()):
            self._task = self.entry.async_create_background_task(
                self.hass, self._flush(), "ha_wrapped live observations"
            )

    async def _flush(self) -> None:
        try:
            while self._pending and self._remove:
                item = self._pending[0]
                when, source = item
                async with self.jobs.publication_lock:
                    settings = self.jobs.settings
                    token = settings.privacy_token(0)
                    policy = await async_source_policy(
                        self.hass,
                        "home",
                        None,
                        excluded_users=settings.excluded_users,
                        excluded_entities=settings.excluded_entities,
                        excluded_areas=settings.excluded_areas,
                    )
                    if (
                        self._remove
                        and token == self.jobs.settings.privacy_token(0)
                        and allows_snapshot(source, policy)
                    ):
                        await async_join(self.storage.record_removal(when, source))
                        if self.error == WRITE_ERROR:
                            self.error = None
                if self._pending and self._pending[0] is item:
                    self._pending.pop(0)
                await asyncio.sleep(0)
        except (OSError, ValueError):
            self.error = WRITE_ERROR
            _LOGGER.error(  # noqa: TRY400 -- storage errors can contain source identifiers
                "Live observations could not be saved; collection will retry"
            )
