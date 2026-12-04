"""Opt-in ready notifications to the authenticated user's registered Companion devices."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import logging
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, PANEL_URL_PATH
from .permissions import PermissionDeniedError, check_view, eligible_user
from .storage_helpers import VerifiedStore as Store
from .work import async_join

if TYPE_CHECKING:
    from .models import Job, JobManager, RecapKey, WrappedConfigEntry

_LOGGER = logging.getLogger(__name__)
MAX_TARGETS = 10
MAX_SEEN = 128


class NotificationPreferences:
    """Store only selected config-entry IDs, separately from source-consent revisions."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Keep all preferences in this integration entry's own namespace."""
        self._store: Store[dict[str, list[str]]] = Store(
            hass, 1, f"{DOMAIN}/{entry_id}/notifications"
        )
        self._lock = asyncio.Lock()

    async def _load(self) -> dict[str, list[str]]:
        reader: Store[dict[str, list[str]]] = Store(self._store.hass, 1, self._store.key)
        data = await reader.async_load() or {}
        if not isinstance(data, dict) or any(
            not isinstance(user_id, str)
            or not isinstance(targets, list)
            or len(targets) > MAX_TARGETS
            or any(not isinstance(target, str) for target in targets)
            for user_id, targets in data.items()
        ):
            raise ValueError("Invalid notification preferences")
        return data

    async def get(self, user_id: str) -> tuple[str, ...]:
        """Return just one user's saved devices, without registration credentials."""
        async with self._lock:
            return tuple((await self._load()).get(user_id, ()))

    async def set(self, user_id: str, targets: tuple[str, ...]) -> None:
        """Commit the preference before acknowledging it; an empty list means off."""
        if len(targets) > MAX_TARGETS:
            raise ValueError("Too many notification targets")
        async with self._lock:
            data = await self._load()
            if targets:
                data[user_id] = sorted(set(targets))
            else:
                data.pop(user_id, None)
            await self._store.async_save(data)

    async def remove(self) -> None:
        """Erase this entry's preferences on integration removal."""
        async with self._lock:
            await self._store.async_remove()


@dataclass(frozen=True, slots=True)
class NotificationTarget:
    """An actual registered service, without a push token or webhook in our payload."""

    service: str
    name: str


@callback
def owned_targets(hass: HomeAssistant, user_id: str) -> dict[str, NotificationTarget]:
    """Resolve actual Mobile App registrations and current ownership, never guess service slugs."""
    data = hass.data.get("mobile_app", {})
    # Read only the already-loaded registration maps. Importing mobile_app.const also
    # imports that optional integration's package and unrelated cloud/camera dependencies.
    entries = data.get("config_entries", {})
    service = data.get("notify")
    registered = getattr(service, "registered_targets", {})
    if not isinstance(entries, Mapping) or not isinstance(registered, Mapping):
        return {}
    result = {}
    for name, registration in registered.items():
        entry = entries.get(registration)
        if (
            isinstance(name, str)
            and isinstance(entry, ConfigEntry)
            and entry.domain == "mobile_app"
            and hass.config_entries.async_get_entry(entry.entry_id) is entry
            and entry.data.get("user_id") == user_id
            and hass.services.has_service("notify", name)
        ):
            result[entry.entry_id] = NotificationTarget(name, entry.title)
    return result


def panel_url(key: RecapKey) -> str:
    """Open the caller's authorized scope/period without putting an owner ID in the link."""
    values = {name: value for name, value in key.as_dict().items() if value is not None}
    values.pop("user_id", None)
    return f"/{PANEL_URL_PATH}?{urlencode(values)}"


class NotificationCoordinator:
    """Listen only for new finalized jobs; never replay saved stories on enable or reload."""

    def __init__(self, hass: HomeAssistant, entry: WrappedConfigEntry, jobs: JobManager) -> None:
        """Share publication checks and keep delivery tasks owned by this runtime."""
        self.hass, self.entry, self.jobs = hass, entry, jobs
        self._tasks: set[asyncio.Task[None]] = set()
        self._seen: list[str] = []
        self._remove: Callable[[], None] | None = jobs.async_subscribe(self._updated)
        self._stopped = False

    @callback
    def _updated(self, job: Job) -> None:
        if self._stopped or job.state != "ready" or job.finished is None or job.id in self._seen:
            return
        self._seen = [*self._seen[-(MAX_SEEN - 1) :], job.id]
        task = self.entry.async_create_background_task(
            self.hass, self._deliver(job), "ha_wrapped ready notification", eager_start=False
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _deliver(self, job: Job) -> None:
        try:
            for user in await self.hass.auth.async_get_users():
                if not eligible_user(user) or (
                    job.key.scope == "user" and job.key.user_id != user.id
                ):
                    continue
                targets = await self.jobs.notification_preferences.get(user.id)
                for target_id in targets:
                    await self._send(job, user.id, target_id)
        except (OSError, ValueError, HomeAssistantError) as err:
            self._failed(err)

    async def _send(self, job: Job, user_id: str, target_id: str) -> None:
        try:
            user = await self.hass.auth.async_get_user(user_id)
            await self.jobs.privacy.async_load()
            if self._stopped or user is None or not eligible_user(user):
                return
            check_view(user, self.jobs.settings, job.key)
            if user_id in self.jobs.settings.excluded_users:
                return
            if target_id not in await self.jobs.notification_preferences.get(user_id):
                return
            recap = await self.jobs.async_get_recap(job.key)
            target = owned_targets(self.hass, user_id).get(target_id)
            if recap is None or target is None or self._stopped:
                return
            url = panel_url(job.key)
            await self.hass.services.async_call(
                "notify",
                target.service,
                {
                    "title": "HA Wrapped",
                    "message": "Your Wrapped is ready. Open Home Assistant to read it.",
                    "data": {"url": url, "clickAction": url},
                },
                blocking=True,
                context=Context(user_id=user_id),
            )
        except PermissionDeniedError:
            return
        except (OSError, ValueError, HomeAssistantError) as err:
            self._failed(err)

    @staticmethod
    def _failed(err: Exception) -> None:
        _LOGGER.warning("Wrapped ready notification unavailable (%s)", type(err).__name__)

    @callback
    def async_stop(self) -> None:
        """Stop accepting completions; leave started service calls to drain."""
        self._stopped = True
        if self._remove:
            self._remove()
            self._remove = None

    async def async_wait_stopped(self) -> None:
        """Wait for accepted delivery tasks before runtime teardown."""
        if self._tasks:
            await async_join(asyncio.gather(*self._tasks, return_exceptions=True))
