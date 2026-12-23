"""Seasonal and optional monthly generation, serialized with manual work and restart recovery."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, tzinfo
import logging
import re
from typing import TYPE_CHECKING, Any

from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .checkpoints import digest
from .const import DOMAIN
from .helpers import InvalidRequestError
from .models import AlreadyRunningError, JobState, RecapKey
from .permissions import PermissionDeniedError, eligible_user
from .privacy import SIGNAL_PRIVACY_CHANGED
from .storage_helpers import VerifiedStore as Store
from .work import async_join

if TYPE_CHECKING:
    from .models import Job, JobManager, WrappedConfigEntry

_LOGGER = logging.getLogger(__name__)
DECEMBER = 12
MAX_PHASES = 12
MAX_TARGETS = 4096
# Only the monthly schedule runs on other first days, and it queues one Home Wrapped.
MAX_MONTHLY_TARGETS = 1
# Every source checkbox saves by itself; wait until someone is done before remaking recaps.
PRIVACY_SETTLE_SECONDS = 60


def due_phase(now: datetime, zone: tzinfo) -> tuple[date, int, datetime] | None:
    """Catch up the latest preview/final season, starting at 00:10 local on its first day."""
    local = now.astimezone(zone)
    month = DECEMBER if local.month == DECEMBER else 1
    day = date(local.year, month, 1)
    boundary = datetime.combine(day, time(0, 10), zone)
    if local < boundary:
        return None
    return day, local.year if month == DECEMBER else local.year - 1, boundary


def due_month(now: datetime, zone: tzinfo) -> tuple[date, RecapKey, datetime] | None:
    """Catch up the previous calendar month, starting at 00:10 local on this month's first day."""
    local = now.astimezone(zone)
    day = date(local.year, local.month, 1)
    boundary = datetime.combine(day, time(0, 10), zone)
    if local < boundary:
        return None
    last = day - timedelta(days=1)
    return day, RecapKey("home", last.year, month=last.month), boundary


def _seasonal(day: str) -> bool:
    """Validate a phase date: seasonal first days, or other first days for monthly work."""
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        raise ValueError("Invalid schedule receipt date") from None
    if parsed.isoformat() != day or parsed.day != 1:
        raise ValueError("Invalid schedule receipt date")
    return parsed.month in (1, DECEMBER)


def _receipt_limit(day: str) -> int:
    """Seasonal first days hold every recipient; other first days are monthly-only."""
    return MAX_TARGETS if _seasonal(day) else MAX_MONTHLY_TARGETS


class ScheduleStorage:
    """Bounded successful phase receipts, without saved facts or recipient names."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Bind only this entry's verified schedule ledger."""
        self._store: Store[dict[str, list[str]]] = Store(hass, 1, f"{DOMAIN}/{entry_id}/schedule")

    async def _load(self) -> dict[str, list[str]]:
        reader: Store[dict[str, list[str]]] = Store(self._store.hass, 1, self._store.key)
        data = await reader.async_load() or {}
        if (
            not isinstance(data, dict)
            or len(data) > MAX_PHASES
            or any(
                not isinstance(day, str)
                or not isinstance(keys, list)
                or len(keys) > MAX_TARGETS
                or any(
                    not isinstance(key, str) or re.fullmatch(r"[a-f0-9]{64}", key) is None
                    for key in keys
                )
                for day, keys in data.items()
            )
        ):
            raise ValueError("Invalid schedule receipts")
        for day, keys in data.items():
            if len(keys) > _receipt_limit(day):
                raise ValueError("Invalid schedule receipts")
        return data

    async def contains(self, day: str, key: str) -> bool:
        """Keep completed scheduled work from regenerating on reload."""
        return key in (await self._load()).get(day, ())

    async def mark(self, day: str, key: str) -> None:
        """Record a verified completion; retain only the twelve newest phase dates.

        A monthly-only day keeps just its newest receipt, so a time zone change replaces it.
        """
        data = await self._load()
        seasonal = _seasonal(day)
        data[day] = sorted(set(data.get(day, ())) | {key}) if seasonal else [key]
        if len(data[day]) > _receipt_limit(day):
            raise ValueError("Schedule receipt bound exceeded")
        await self._store.async_save({item: data[item] for item in sorted(data)[-MAX_PHASES:]})

    async def remove(self) -> None:
        """Remove only this entry's ledger when the integration is removed."""
        await self._store.async_remove()


class ScheduleCoordinator:
    """One queue for seasonal and monthly work; receipts and publications survive restarts."""

    def __init__(self, hass: HomeAssistant, entry: WrappedConfigEntry, jobs: JobManager) -> None:
        """Use normal generation, authorization, recovery and publication boundaries."""
        self.hass, self.entry, self.jobs = hass, entry, jobs
        self.storage = ScheduleStorage(hass, entry.entry_id)
        self._remove_timer: Callable[[], None] | None = None
        self._remove_start: Callable[[], None] | None = None
        self._remove_config: Callable[[], None] | None = None
        self._remove_privacy: Callable[[], None] | None = None
        self._remove_settle: Callable[[], None] | None = None
        self._declined: set[str] = set()
        self._task: asyncio.Task[None] | None = None
        self._again = False
        self._timezone = hass.config.time_zone
        self._stopped = True
        self.error: str | None = None

    @property
    def status(self) -> dict[str, Any]:
        """Expose queue health without recipient IDs or preference contents."""
        return {
            "enabled": self._enabled(),
            "running": self._task is not None and not self._task.done(),
            "error": self.error,
        }

    def _enabled(self) -> bool:
        settings = self.jobs.settings
        return settings.auto_generate or settings.auto_generate_monthly

    def _active(self, monthly: bool = False) -> bool:
        settings = self.jobs.settings
        enabled = settings.auto_generate_monthly if monthly else settings.auto_generate
        return not self._stopped and enabled

    @callback
    def async_configure(self) -> None:
        """Apply the options immediately without replacing a running generation."""
        if not self._enabled():
            self.async_stop()
            return
        self._stopped = False
        if self._remove_timer is None:
            self._remove_timer = async_track_time_change(
                self.hass, self._scheduled, hour=0, minute=10, second=0
            )
            self._remove_config = self.hass.bus.async_listen(
                EVENT_CORE_CONFIG_UPDATE, self._config_changed
            )
            self._remove_privacy = async_dispatcher_connect(
                self.hass, SIGNAL_PRIVACY_CHANGED, self._privacy_changed
            )
        if self.hass.is_running:
            self.async_request()
        elif self._remove_start is None:
            self._remove_start = async_at_started(self.hass, self._started)

    @callback
    def _started(self, _hass: HomeAssistant) -> None:
        self._remove_start = None
        self.async_request()

    @callback
    def _scheduled(self, _now: datetime) -> None:
        """Start new work on the 1st; on other days only make up for missing recaps."""
        self.async_request()

    @callback
    def _privacy_changed(self) -> None:
        """Remake the recaps a privacy or source change just hid, once the changes settle."""
        if self._remove_settle:
            self._remove_settle()
        self._remove_settle = async_call_later(
            self.hass, PRIVACY_SETTLE_SECONDS, self._privacy_settled
        )

    @callback
    def _privacy_settled(self, _now: datetime) -> None:
        self._remove_settle = None
        self.async_request()

    @callback
    def _config_changed(self, _event: Event) -> None:
        if self.hass.config.time_zone != self._timezone:
            self._timezone = self.hass.config.time_zone
            self.async_request()

    @callback
    def async_request(self) -> None:
        """Coalesce startup/timer/option requests; never poll or run parallel generators."""
        if self._stopped:
            return
        if self._task is not None and not self._task.done():
            self._again = True
            return
        self._task = self.entry.async_create_background_task(
            self.hass, self._run(), "ha_wrapped scheduled generation", eager_start=False
        )
        self._task.add_done_callback(self._finished)

    @callback
    def _finished(self, task: asyncio.Task[None]) -> None:
        if self._task is task:
            self._task = None
        if self._again and not self._stopped and self._enabled():
            self._again = False
            self.async_request()

    async def _phases(self) -> list[tuple[date, datetime, list[RecapKey], bool]]:
        """List due work: seasonal Home and My Wrapped first, then last month's Home Wrapped."""
        now, zone = dt_util.utcnow(), dt_util.get_default_time_zone()
        phases: list[tuple[date, datetime, list[RecapKey], bool]] = []
        if self.jobs.settings.auto_generate and (season := due_phase(now, zone)) is not None:
            day, year, boundary = season
            users = await self.hass.auth.async_get_users()
            keys = [RecapKey("home", year)] + [
                RecapKey("user", year, user.id)
                for user in sorted(users, key=lambda user: user.id)
                if eligible_user(user)
            ]
            phases.append((day, boundary, keys, False))
        if self.jobs.settings.auto_generate_monthly and (month := due_month(now, zone)):
            day, key, boundary = month
            phases.append((day, boundary, [key], True))
        return phases

    async def _run(self) -> None:
        timezone, failed = self.hass.config.time_zone, False
        try:
            for day, boundary, keys, monthly in await self._phases():
                for key in keys:
                    if not self._active(monthly) or self.hass.config.time_zone != timezone:
                        break
                    await self.jobs.async_wait_stopped()
                    if not self._active(monthly) or self.hass.config.time_zone != timezone:
                        break
                    await self.jobs.privacy.async_load()
                    if key.scope == "user" and key.user_id in self.jobs.settings.excluded_users:
                        continue
                    receipt = digest([key.as_dict(), timezone])
                    done = await self.storage.contains(day.isoformat(), receipt)
                    try:
                        # A receipt alone isn't enough: a later privacy change hides the recap.
                        if receipt in self._declined or (
                            done and await self.jobs.async_get_recap(key) is not None
                        ):
                            continue
                        job = await self._generate(key, boundary, monthly)
                        if job is not None and job.stopped_by_user:
                            self._declined.add(receipt)
                        failed |= job is not None and job.state is JobState.ERROR
                        recap = await self.jobs.async_get_recap(key)
                    except (PermissionDeniedError, InvalidRequestError):
                        continue
                    if not done and recap is not None and recap.generated >= boundary:
                        await self.storage.mark(day.isoformat(), receipt)
            self.error = (
                "An automatic Wrapped could not be made. It is tried again every night."
                if failed
                else None
            )
        except (OSError, ValueError, HomeAssistantError) as err:
            self.error = "Automatic Wrapped generation is unavailable. Try generating manually."
            _LOGGER.warning("Wrapped schedule unavailable (%s)", type(err).__name__)

    async def _generate(self, key: RecapKey, boundary: datetime, monthly: bool) -> Job | None:
        try:
            recap = await self.jobs.async_get_recap(key)
            if recap is not None and recap.generated >= boundary:
                return None
            while self._active(monthly):
                try:
                    job = self.jobs.async_start(key)
                    break
                except AlreadyRunningError:
                    await self.jobs.async_wait_stopped()
            else:
                return None
            await self.jobs.async_wait_stopped()
            if job.state is not JobState.READY:
                _LOGGER.warning("An automatic Wrapped generation did not complete")
        except (PermissionDeniedError, InvalidRequestError):
            return None
        return job

    @callback
    def async_stop(self) -> None:
        """Remove future triggers and stop queued work, letting the current job finish."""
        self._stopped = True
        self._again = False
        if self._remove_timer:
            self._remove_timer()
            self._remove_timer = None
        if self._remove_start:
            self._remove_start()
            self._remove_start = None
        if self._remove_config:
            self._remove_config()
            self._remove_config = None
        if self._remove_privacy:
            self._remove_privacy()
            self._remove_privacy = None
        if self._remove_settle:
            self._remove_settle()
            self._remove_settle = None

    async def async_wait_stopped(self) -> None:
        """Join the queue after the job manager has drained on unload/shutdown."""
        while (task := self._task) is not None:
            await async_join(asyncio.gather(task, return_exceptions=True))
            if self._task is task:
                break
