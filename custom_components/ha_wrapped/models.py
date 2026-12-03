"""Runtime models for HA Wrapped: settings, recap keys, jobs and recaps."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
import hashlib
import json
import logging
from threading import Event
from typing import TYPE_CHECKING, Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .checkpoints import CheckpointSession, CheckpointStorage
from .const import (
    CONF_ADMINS_VIEW_USERS,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_PATTERNS,
    CONF_EXCLUDED_USERS,
    CONF_HOME_VISIBILITY,
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    CONF_ROLLUPS,
    DEFAULT_OPTIONS,
    VISIBILITY_EVERYONE,
)
from .engine.types import Period
from .privacy import SIGNAL_PRIVACY_CHANGED, PersonalSources, PrivacyPreferences
from .work import WorkCancelledError, async_join, cancel_signal, work_completed

if TYPE_CHECKING:
    from .observations import ObservationCoordinator
    from .rollup import RollupCoordinator

MONTHS_IN_YEAR = 12
WORK_UPDATE_INTERVAL = 0.25

_LOGGER = logging.getLogger(__name__)

type WrappedConfigEntry = ConfigEntry[WrappedData]


@dataclass(frozen=True, slots=True)
class Settings:
    """Options that decide who may see and generate what."""

    home_visible_to_everyone: bool
    admins_can_view_user_wrapped: bool
    excluded_users: frozenset[str]
    excluded_entities: tuple[str, ...] = ()
    excluded_areas: frozenset[str] = frozenset()
    rollups_enabled: bool = True
    indoor_temperatures: tuple[str, ...] = ()
    outdoor_temperatures: tuple[str, ...] = ()

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> Settings:
        """Build settings from config entry options, filling defaults."""
        merged = {**DEFAULT_OPTIONS, **options}
        return cls(
            home_visible_to_everyone=merged[CONF_HOME_VISIBILITY] == VISIBILITY_EVERYONE,
            admins_can_view_user_wrapped=bool(merged[CONF_ADMINS_VIEW_USERS]),
            excluded_users=frozenset(merged[CONF_EXCLUDED_USERS]),
            excluded_entities=tuple(
                sorted(set(merged[CONF_EXCLUDED_ENTITIES]) | set(merged[CONF_EXCLUDED_PATTERNS]))
            ),
            excluded_areas=frozenset(merged[CONF_EXCLUDED_AREAS]),
            rollups_enabled=bool(merged[CONF_ROLLUPS]),
            indoor_temperatures=tuple(sorted(set(merged[CONF_INDOOR_TEMPERATURES]))),
            outdoor_temperatures=tuple(sorted(set(merged[CONF_OUTDOOR_TEMPERATURES]))),
        )

    def privacy_token(self, revision: int) -> str:
        """Invalidate cached data when exclusions or personal consent change."""
        if not (
            revision
            or self.excluded_users
            or self.excluded_entities
            or self.excluded_areas
            or self.indoor_temperatures
            or self.outdoor_temperatures
        ):
            return ""
        raw = json.dumps(
            [
                revision,
                sorted(self.excluded_users),
                sorted(self.excluded_entities),
                sorted(self.excluded_areas),
                self.indoor_temperatures,
                self.outdoor_temperatures,
            ]
        )
        return hashlib.sha256(raw.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class RecapKey:
    """Identifies one recap: a scope, a year and (for user recaps) a user id."""

    scope: str
    year: int
    user_id: str | None = None
    month: int | None = None
    start: str | None = None
    end: str | None = None

    def period(self, timezone: str) -> Period:
        """Resolve calendar boundaries in the home's timezone."""
        zone = ZoneInfo(timezone)
        if self.start is not None and self.end is not None:
            start = datetime.fromisoformat(self.start).replace(tzinfo=zone)
            end = datetime.fromisoformat(self.end).replace(tzinfo=zone)
        elif self.month is not None:
            start = datetime(self.year, self.month, 1, tzinfo=zone)
            end = datetime(
                self.year + int(self.month == MONTHS_IN_YEAR),
                self.month % MONTHS_IN_YEAR + 1,
                1,
                tzinfo=zone,
            )
        else:
            start, end = (
                datetime(self.year, 1, 1, tzinfo=zone),
                datetime(self.year + 1, 1, 1, tzinfo=zone),
            )
        return Period(start.astimezone(UTC), end.astimezone(UTC), timezone)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dict."""
        result: dict[str, Any] = {"scope": self.scope, "year": self.year, "user_id": self.user_id}
        if self.month is not None:
            result["month"] = self.month
        if self.start is not None:
            result.update(start=self.start, end=self.end)
        return result


class JobState(StrEnum):
    """Lifecycle of a generation job."""

    GENERATING = "generating"
    READY = "ready"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass(slots=True)
class Job:
    """One generation job."""

    key: RecapKey
    state: JobState = JobState.GENERATING
    progress: float = 0.0
    started: datetime = field(default_factory=dt_util.utcnow)
    finished: datetime | None = None
    id: str = field(default_factory=lambda: uuid4().hex)
    cancel_requested: bool = False
    publishing: bool = False
    work_units: int = 0
    signal: Event = field(default_factory=Event, repr=False)
    snapshot: str = field(default="", repr=False)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dict."""
        return {
            **self.key.as_dict(),
            "state": self.state.value,
            "progress": self.progress,
            "started": self.started.isoformat(),
            "finished": self.finished.isoformat() if self.finished else None,
            "job_id": self.id,
            "cancel_requested": self.cancel_requested,
            "can_cancel": self.state is JobState.GENERATING
            and not self.publishing
            and not self.cancel_requested,
            "work_units": self.work_units,
        }


@dataclass(frozen=True, slots=True)
class Recap:
    """A finished recap. Immutable once written."""

    key: RecapKey
    generated: datetime
    version: int
    cards: tuple[dict[str, Any], ...] = ()
    skipped: dict[str, str] = field(default_factory=dict)
    capabilities: tuple[str, ...] = ()
    unavailable: dict[str, str] = field(default_factory=dict)
    privacy_token: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dict."""
        return {
            **self.key.as_dict(),
            "generated": self.generated.isoformat(),
            "version": self.version,
            "cards": list(self.cards),
            "skipped": self.skipped,
            "capabilities": list(self.capabilities),
            "unavailable": self.unavailable,
        }


class AlreadyRunningError(Exception):
    """Raised when a job is requested while another one runs."""


type JobListener = Callable[[Job], None]


class JobManager:
    """Runs one generation job at a time and keeps finished recaps.

    Facts and story order are deterministic; completed versions are committed
    before subscribers see readiness.
    """

    def __init__(self, hass: HomeAssistant, entry: WrappedConfigEntry) -> None:
        """Initialise the manager."""
        from .observation_storage import ObservationStorage  # noqa: PLC0415
        from .rollup_storage import RollupStorage  # noqa: PLC0415
        from .storage import RecapStorage  # noqa: PLC0415

        self._hass = hass
        self._entry = entry
        self._listeners: list[JobListener] = []
        self.jobs: dict[RecapKey, Job] = {}
        self.recaps: dict[RecapKey, Recap] = {}
        self._running: Job | None = None
        self._task: asyncio.Task[None] | None = None
        self._stopping = False
        self._last_work_update = 0.0
        self._storage = RecapStorage(hass, entry.entry_id)
        self.privacy = PrivacyPreferences(hass, entry.entry_id)
        self.publication_lock = asyncio.Lock()
        self.work_lock = asyncio.Lock()
        self.rollup_storage = RollupStorage(hass, entry.entry_id)
        self.observation_storage = ObservationStorage(hass, entry.entry_id)
        self.checkpoint_storage = CheckpointStorage(hass, entry.entry_id)

    @property
    def settings(self) -> Settings:
        """Combine administrator exclusions with persistent personal opt-outs."""
        settings = Settings.from_options(self._entry.options)
        return replace(settings, excluded_users=settings.excluded_users | self.privacy.opted_out)

    @property
    def privacy_token(self) -> str:
        """Return the privacy snapshot required by every published recap."""
        return self.settings.privacy_token(self.privacy.revision)

    async def _async_privacy_token(self, key: RecapKey) -> str:
        from .permissions import PermissionDeniedError  # noqa: PLC0415
        from .providers.access import async_source_policy  # noqa: PLC0415

        settings, base = self.settings, self.privacy_token
        timezone = self._hass.config.time_zone
        policy = await async_source_policy(
            self._hass,
            key.scope,
            key.user_id,
            excluded_users=settings.excluded_users,
            excluded_entities=settings.excluded_entities,
            excluded_areas=settings.excluded_areas,
        )
        if base != self.privacy_token or timezone != self._hass.config.time_zone:
            raise PermissionDeniedError("privacy_changed")
        topology = [
            sorted(policy.owners.items()),
            sorted(policy.blocked),
            sorted(policy.blocked_devices),
            sorted(policy.blocked_entries),
            sorted(policy.unreadable),
            sorted(policy.excluded_users),
            sorted(policy.eligible_users or ()),
        ]
        if key.scope == "user":
            topology.append(sorted(policy.known_entities or ()))
        return hashlib.sha256(json.dumps([base, topology, timezone]).encode()).hexdigest()

    def _check_target(self, key: RecapKey) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        if key.scope == "user" and key.user_id in self.settings.excluded_users:
            raise PermissionDeniedError("user_excluded")

    async def async_set_opt_out(self, user_id: str, opted_out: bool) -> None:
        """Revoke reads first, then serialize deletion against a job's publication."""
        await async_join(self._async_set_opt_out(user_id, opted_out))

    async def _async_set_opt_out(self, user_id: str, opted_out: bool) -> None:
        await self.privacy.async_load()
        revision = self.privacy.revision
        await self.privacy.async_set(user_id, opted_out)
        if self.privacy.revision != revision:
            self.async_cancel()
        self.recaps.clear()
        async_dispatcher_send(self._hass, SIGNAL_PRIVACY_CHANGED)
        if opted_out:
            async with self.publication_lock:
                await self._storage.purge_user(user_id)
                await self.rollup_storage.purge_user(user_id)
                await self.observation_storage.purge_user(user_id)
                await self.checkpoint_storage.remove()

    async def async_set_sources(self, user_id: str, sources: PersonalSources) -> None:
        """Persist selections before invalidating stories generated with previous consent."""
        await async_join(self._async_set_sources(user_id, sources))

    async def _async_set_sources(self, user_id: str, sources: PersonalSources) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        if user_id in self.settings.excluded_users:
            raise PermissionDeniedError("user_excluded")
        await self.privacy.async_load()
        revision = self.privacy.revision
        await self.privacy.async_set_sources(user_id, sources)
        if self.privacy.revision != revision:
            self.async_cancel()
        self.recaps.clear()
        async_dispatcher_send(self._hass, SIGNAL_PRIVACY_CHANGED)

    async def async_get_recap(self, key: RecapKey) -> Recap | None:
        """Load only the requested year, preserving scope and owner separation."""
        await self.privacy.async_load()
        self._check_target(key)
        if key not in self.recaps and (recap := await self._storage.get(key)) is not None:
            self.recaps[key] = recap
        self._check_target(key)
        recap = self.recaps.get(key)
        return (
            recap if recap and recap.privacy_token == await self._async_privacy_token(key) else None
        )

    @property
    def running(self) -> Job | None:
        """Return the job in progress, if any."""
        return self._running

    @callback
    def async_subscribe(self, listener: JobListener) -> Callable[[], None]:
        """Call `listener` on every job update. Returns an unsubscribe callback."""
        self._listeners.append(listener)

        @callback
        def _unsubscribe() -> None:
            self._listeners.remove(listener)

        return _unsubscribe

    @callback
    def _async_notify(self, job: Job) -> None:
        for listener in list(self._listeners):
            try:
                listener(job)
            except Exception as err:  # noqa: BLE001 -- one disconnected subscriber cannot fail a job
                _LOGGER.error(  # noqa: TRY400 -- listener payloads may contain private identifiers
                    "A Wrapped job subscriber failed (%s)", type(err).__name__
                )

    @callback
    def async_start(self, key: RecapKey) -> Job:
        """Start a job for `key`. Raises AlreadyRunningError if one is running."""
        self._check_target(key)
        if self._running is not None or self._stopping:
            raise AlreadyRunningError
        job = Job(key=key)
        self._last_work_update = 0.0
        self._running = job
        self.jobs[key] = job
        self._task = self._entry.async_create_background_task(
            self._hass,
            self._async_run(job),
            f"ha_wrapped generate {key.scope} {key.year}",
            eager_start=False,
        )
        self._task.add_done_callback(lambda task: self._cancelled_before_start(job, task))
        self._async_notify(job)
        return job

    async def _async_run(self, job: Job) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        @callback
        def completed() -> None:
            job.work_units += 1
            now = self._hass.loop.time()
            if now - self._last_work_update >= WORK_UPDATE_INTERVAL:
                self._last_work_update = now
                self._async_notify(job)

        context = work_completed.set(completed)
        cancellation = cancel_signal.set(job.signal)
        try:
            await self.privacy.async_load()
            self._check_target(job.key)
            async with self.work_lock:
                token = await self._async_privacy_token(job.key)
                job.snapshot = token
                recap = await self._async_build(job)
            async with self.publication_lock:
                job.publishing = True
                self._async_notify(job)
                recap = await async_join(self._async_publish(job, recap, token))
        except (asyncio.CancelledError, WorkCancelledError):
            if job.state is not JobState.READY:
                job.state = JobState.CANCELLED
        except PermissionDeniedError:
            job.state = JobState.CANCELLED
        except Exception as err:  # noqa: BLE001 -- fail the job without logging private source payloads
            _LOGGER.error(  # noqa: TRY400 -- source exceptions can contain private data
                "Generating the %s recap for %s failed (%s)",
                job.key.scope,
                job.key.year,
                type(err).__name__,
            )
            job.state = JobState.ERROR
        finally:
            work_completed.reset(context)
            cancel_signal.reset(cancellation)
            self._finish(job)

    async def _async_publish(self, job: Job, recap: Recap, token: str) -> Recap:
        await self._async_check_privacy(job.key, token)
        recap = replace(recap, privacy_token=token)
        await self._storage.save(recap)
        await self._async_check_privacy(job.key, token)
        self.recaps[job.key] = recap
        job.state = JobState.READY
        job.progress = 1.0
        return recap

    @callback
    def _finish(self, job: Job) -> None:
        job.finished = dt_util.utcnow()
        if self._running is job:
            self._running = None
        self._async_notify(job)

    @callback
    def _cancelled_before_start(self, job: Job, task: asyncio.Task[None]) -> None:
        if task.cancelled() and job.finished is None:
            job.state = JobState.CANCELLED
            self._finish(job)

    async def _async_check_privacy(self, key: RecapKey, token: str) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        if token != await self._async_privacy_token(key):
            raise PermissionDeniedError("privacy_changed")

    async def _async_build(self, job: Job) -> Recap:
        from .engine.runner import generate  # noqa: PLC0415

        previous = await self._storage.get(job.key)
        version = previous.version + 1 if previous else 1
        checkpoints = CheckpointSession(
            storage=self.checkpoint_storage,
            key=job.key.as_dict(),
            privacy_token=job.snapshot,
            version=version,
            publication_lock=self.publication_lock,
            guard=lambda: self._async_check_privacy(job.key, job.snapshot),
        )

        @callback
        def progress(value: float) -> None:
            job.progress = value
            self._async_notify(job)

        story = await generate(
            self._hass,
            job.key.scope,
            job.key.year,
            progress,
            period=job.key.period(self._hass.config.time_zone),
            excluded_users=self.settings.excluded_users,
            excluded_entities=self.settings.excluded_entities,
            excluded_areas=self.settings.excluded_areas,
            indoor_temperatures=self.settings.indoor_temperatures,
            outdoor_temperatures=self.settings.outdoor_temperatures,
            user_id=job.key.user_id,
            personal_sources=self.privacy.sources.get(job.key.user_id or "", PersonalSources()),
            comparison_consent=frozenset(
                user_id
                for user_id, value in self.privacy.sources.items()
                if value.share_manual_actions
            ),
            rollup_storage=self.rollup_storage,
            observation_storage=self.observation_storage,
            checkpoints=checkpoints,
        )
        return Recap(
            key=job.key,
            generated=dt_util.utcnow(),
            version=version,
            cards=story.cards,
            skipped=story.skipped,
            capabilities=story.capabilities,
            unavailable=story.unavailable,
        )

    @callback
    def async_cancel(self, key: RecapKey | None = None, job_id: str | None = None) -> bool:
        """Request cancellation of this exact job, retaining its slot until workers drain."""
        job = self._running
        if (
            job is None
            or (key is not None and key != job.key)
            or (job_id is not None and job_id != job.id)
            or job.publishing
        ):
            return False
        if not job.cancel_requested:
            job.cancel_requested = True
            job.signal.set()
            if self._task is not None:
                self._task.cancel()
            self._async_notify(job)
        return True

    async def async_wait_stopped(self) -> None:
        """Join the job before config-entry task cancellation or recorder shutdown."""
        if self._task is not None:
            await async_join(asyncio.gather(self._task, return_exceptions=True))

    @callback
    def async_prepare_stop(self) -> None:
        """Reject new requests while unloading and request a safe stop of current work."""
        self._stopping = True
        self.async_cancel()


@dataclass(slots=True)
class WrappedData:
    """Runtime data stored on the config entry."""

    entry: WrappedConfigEntry
    jobs: JobManager
    schema_version: int
    schema_supported: bool
    dialect: str | None
    bundle_url: str
    rollups: RollupCoordinator | None = None
    observations: ObservationCoordinator | None = None

    @property
    def settings(self) -> Settings:
        """Return the current settings, read from the entry's options."""
        return self.jobs.settings
