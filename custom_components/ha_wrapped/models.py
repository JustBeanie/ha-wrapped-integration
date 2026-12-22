"""Runtime models for HA Wrapped: settings, recap keys, jobs and recaps."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, tzinfo
from enum import StrEnum
from functools import partial
import hashlib
import json
import logging
from threading import Event
from typing import TYPE_CHECKING, Any, TypedDict
from uuid import uuid4

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .checkpoints import CheckpointSession, CheckpointStorage
from .const import (
    CONF_ADMINS_VIEW_USERS,
    CONF_AI_INCLUDE_NAMES,
    CONF_AI_TASK_ENTITY,
    CONF_AI_TONE,
    CONF_AUTO_GENERATE,
    CONF_AUTO_GENERATE_MONTHLY,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_PATTERNS,
    CONF_EXCLUDED_USERS,
    CONF_HOME_VISIBILITY,
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    CONF_ROLLUPS,
    DEFAULT_OPTIONS,
    ENGINE_REVISION,
    VISIBILITY_EVERYONE,
)
from .engine.types import Period
from .privacy import SIGNAL_PRIVACY_CHANGED, PersonalSources, PrivacyPreferences
from .recovery import PendingGeneration, RecoveryStorage
from .work import WorkCancelledError, async_join, cancel_signal, work_checkpoint, work_completed

if TYPE_CHECKING:
    from .notifications import NotificationCoordinator
    from .observations import ObservationCoordinator
    from .rollup import RollupCoordinator
    from .schedule import ScheduleCoordinator

MONTHS_IN_YEAR = 12
WORK_UPDATE_INTERVAL = 0.25

_LOGGER = logging.getLogger(__name__)

type WrappedConfigEntry = ConfigEntry[WrappedData]


class SourceExclusions(TypedDict):
    """The privacy exclusions every source policy is built from."""

    excluded_users: frozenset[str]
    excluded_entities: tuple[str, ...]
    excluded_areas: frozenset[str]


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
    auto_generate: bool = True
    auto_generate_monthly: bool = False
    ai_task_entity: str | None = None
    ai_tone: str = "friendly"
    ai_include_names: bool = False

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
            auto_generate=bool(merged[CONF_AUTO_GENERATE]),
            auto_generate_monthly=bool(merged[CONF_AUTO_GENERATE_MONTHLY]),
            ai_task_entity=merged.get(CONF_AI_TASK_ENTITY) or None,
            ai_tone=str(merged[CONF_AI_TONE]),
            ai_include_names=bool(merged[CONF_AI_INCLUDE_NAMES]),
        )

    @property
    def source_exclusions(self) -> SourceExclusions:
        """Return the exclusions to pass to `async_source_policy` or `generate`."""
        return SourceExclusions(
            excluded_users=self.excluded_users,
            excluded_entities=self.excluded_entities,
            excluded_areas=self.excluded_areas,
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

    def period(self, zone: tzinfo) -> Period:
        """Resolve calendar boundaries in the home's time zone."""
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
        return Period(start.astimezone(UTC), end.astimezone(UTC), zone)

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
    request_id: str = field(default_factory=lambda: uuid4().hex, repr=False)
    actor_id: str | None = field(default=None, repr=False)
    source_snapshot: str = field(default="", repr=False)
    target_version: int = field(default=0, repr=False)
    begun: bool = field(default=False, repr=False)
    preserve_request: bool = field(default=False, repr=False)
    stopped_by_user: bool = field(default=False, repr=False)
    resumed: bool = False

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
            "resumed": self.resumed,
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
    narration: dict[str, Any] | None = None
    engine: int = ENGINE_REVISION

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dict."""
        return {
            **self.key.as_dict(),
            "generated": self.generated.isoformat(),
            "version": self.version,
            "engine": self.engine,
            "cards": list(self.cards),
            "skipped": self.skipped,
            "capabilities": list(self.capabilities),
            "unavailable": self.unavailable,
            "narration": self.narration,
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
        from .notifications import NotificationPreferences  # noqa: PLC0415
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
        self.notification_preferences = NotificationPreferences(hass, entry.entry_id)
        self.publication_lock = asyncio.Lock()
        self.work_lock = asyncio.Lock()
        self.rollup_storage = RollupStorage(hass, entry.entry_id)
        self.observation_storage = ObservationStorage(hass, entry.entry_id)
        from .media_library import MediaLibrary  # noqa: PLC0415 -- it imports RecapKey from here

        self.media = MediaLibrary(hass, entry.entry_id)
        self.checkpoint_storage = CheckpointStorage(hass, entry.entry_id)
        self.recovery_storage = RecoveryStorage(hass, entry.entry_id)
        self._pending: PendingGeneration | None = None
        self._restoring = False
        self._restore_task: asyncio.Task[None] | None = None
        self.recovery_error: str | None = None
        self._controls: set[asyncio.Future[Any]] = set()

    async def _async_control[T](self, operation: Awaitable[T]) -> T:
        task = asyncio.ensure_future(operation)
        self._controls.add(task)
        try:
            return await async_join(task)
        finally:
            self._controls.discard(task)

    @property
    def recovery_status(self) -> dict[str, Any]:
        """Expose operational state without the saved caller, target or privacy identifiers."""
        return {
            "pending": self._pending is not None,
            "restoring": self._restoring,
            "error": self.recovery_error,
        }

    async def async_load_recovery(self) -> None:
        """Claim startup metadata before the entry starts accepting new requests."""
        try:
            self._pending = await self.recovery_storage.load()
        except ValueError:
            await self.recovery_storage.clear()
            self.recovery_error = "Invalid interrupted-generation metadata was discarded."

    @callback
    def async_restore(self, _hass: HomeAssistant) -> None:
        """Schedule one recovery after HA startup; never poll or retry in an idle loop."""
        if self._pending is None or self._stopping or self._running or self._restoring:
            return
        self._restoring = True
        self._restore_task = self._entry.async_create_background_task(
            self._hass, self._async_restore(), "ha_wrapped restore generation", eager_start=False
        )

    async def _async_restore(self) -> None:
        from .helpers import InvalidRequestError  # noqa: PLC0415
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        pending = self._pending
        try:
            if pending is None or self._stopping:
                return
            try:
                await self._async_restore_pending(pending)
            except (InvalidRequestError, PermissionDeniedError, ValueError):
                self.recovery_error = (
                    "The interrupted request is no longer eligible or its sources changed. "
                    "Generate again."
                )
                await self.recovery_storage.clear(pending.request_id)
                self._pending = None
        except (OSError, HomeAssistantError) as err:
            self._recovery_failed(err)
        finally:
            self._restoring = False

    async def _async_restore_pending(self, pending: PendingGeneration) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        key = RecapKey(**pending.key)
        await self._async_authorize(key, pending.actor_id)
        await self._async_check_privacy(key, pending.privacy_token)
        if pending.source_token != self._source_token():
            raise PermissionDeniedError("privacy_changed")
        previous = await self._storage.get(key)
        version = previous.version if previous else 0
        if version >= pending.version:
            await self.recovery_storage.clear(pending.request_id)
            self._pending = None
        elif version + 1 != pending.version:
            raise ValueError("Interrupted generation version no longer matches storage")
        elif not self._stopping:
            self._start(key, actor_id=pending.actor_id, recovery=pending)

    def _source_token(self) -> str:
        from homeassistant.components.recorder import get_instance  # noqa: PLC0415

        recorder = get_instance(self._hass)
        return hashlib.sha256(
            json.dumps([recorder.db_url, recorder.schema_version]).encode()
        ).hexdigest()

    async def _async_authorize(self, key: RecapKey, actor_id: str | None) -> None:
        from .helpers import InvalidRequestError, async_resolve_key  # noqa: PLC0415
        from .permissions import PermissionDeniedError, check_generate  # noqa: PLC0415

        actor = await self._hass.auth.async_get_user(actor_id) if actor_id is not None else None
        if actor_id is not None and (actor is None or not actor.is_active):
            raise PermissionDeniedError("unknown_user")
        resolved = await async_resolve_key(
            self._hass,
            key.scope,
            key.year,
            key.user_id,
            actor_id,
            month=key.month,
            start=key.start,
            end=key.end,
        )
        if resolved != key:
            raise InvalidRequestError("invalid_period")
        check_generate(actor, self.settings, key)

    def _recovery_failed(self, err: Exception) -> None:
        self.recovery_error = "Generation recovery metadata could not be saved. Try again."
        _LOGGER.warning("Generation recovery metadata unavailable (%s)", type(err).__name__)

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
        return (await self._async_privacy_tokens(key))[0]

    async def _async_privacy_tokens(self, key: RecapKey) -> tuple[str, str | None]:
        """Return the current token and, while still provable, the one 1.2.0 would have saved."""
        from .permissions import PermissionDeniedError  # noqa: PLC0415
        from .providers.access import async_source_policy  # noqa: PLC0415

        settings, base = self.settings, self.privacy_token
        own = self.privacy.source_revisions.get(key.user_id or "", 0)
        timezone = self._hass.config.time_zone
        policy = await async_source_policy(
            self._hass, key.scope, key.user_id, **settings.source_exclusions
        )
        if (
            base != self.privacy_token
            or own != self.privacy.source_revisions.get(key.user_id or "", 0)
            or timezone != self._hass.config.time_zone
        ):
            raise PermissionDeniedError("privacy_changed")
        access = [
            sorted(policy.blocked),
            sorted(policy.blocked_devices),
            sorted(policy.blocked_entries),
            sorted(policy.unreadable),
            sorted(policy.excluded_users),
            sorted(policy.eligible_users or ()),
        ]

        # Not `known_entities`: a live home adds and drops entities every few minutes, so
        # hashing that set cancelled every personal run and hid every stored personal recap.
        # Ownership, blocks and read permissions are what consent depends on.
        def token(*parts: Any) -> str:
            return hashlib.sha256(json.dumps([*parts, timezone]).encode()).hexdigest()

        current = token("ownership", base, own, sorted(policy.ownership), access)
        # Up to 1.2.0 the token listed every phone entity. It can't show a later change to
        # this user's own sources, so it stops counting after the first one.
        legacy = None if own else token(base, [sorted(policy.owners.items()), *access])
        return current, legacy

    def _check_target(self, key: RecapKey) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        if key.scope == "user" and key.user_id in self.settings.excluded_users:
            raise PermissionDeniedError("user_excluded")

    async def async_set_opt_out(self, user_id: str, opted_out: bool) -> None:
        """Revoke reads first, then serialize deletion against a job's publication."""
        if self._stopping:
            raise OSError("Wrapped is stopping; retry the privacy request after reload")
        await self._async_control(self._async_set_opt_out(user_id, opted_out))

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
                failure: Exception | None = None
                for erase in (
                    partial(self._storage.purge_user, user_id),
                    partial(self.rollup_storage.purge_user, user_id),
                    partial(self.observation_storage.purge_user, user_id),
                    partial(self.media.async_purge, user_id=user_id),
                    self.checkpoint_storage.remove,
                    self.recovery_storage.clear,
                    partial(self.notification_preferences.set, user_id, ()),
                ):
                    try:
                        await erase()
                    except Exception as err:  # noqa: BLE001 -- erase the rest, then report it
                        failure = failure or err
                self._pending = None
                if failure is not None:
                    raise OSError("Some saved data could not be erased; retry") from failure

    async def async_set_notifications(self, user_id: str, targets: tuple[str, ...]) -> None:
        """Serialize a caller's notification selection against opt-out and unload."""
        if self._stopping:
            raise OSError("Wrapped is stopping; retry after reload")
        await self._async_control(self._async_set_notifications(user_id, targets))

    async def _async_set_notifications(self, user_id: str, targets: tuple[str, ...]) -> None:
        from .notifications import owned_targets  # noqa: PLC0415
        from .permissions import PermissionDeniedError, eligible_user  # noqa: PLC0415

        async with self.publication_lock:
            user = await self._hass.auth.async_get_user(user_id)
            await self.privacy.async_load()
            if user is None or not eligible_user(user):
                raise PermissionDeniedError("unknown_user")
            if targets and (
                user_id in self.settings.excluded_users
                or not set(targets) <= owned_targets(self._hass, user_id).keys()
            ):
                raise PermissionDeniedError("user_excluded")
            await self.notification_preferences.set(user_id, targets)

    async def async_set_sources(self, user_id: str, sources: PersonalSources) -> None:
        """Persist selections before invalidating stories generated with previous consent."""
        if self._stopping:
            raise OSError("Wrapped is stopping; retry the source request after reload")
        await self._async_control(self._async_set_sources(user_id, sources))

    async def _async_set_sources(self, user_id: str, sources: PersonalSources) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        if user_id in self.settings.excluded_users:
            raise PermissionDeniedError("user_excluded")
        await self.privacy.async_load()
        revision = self.privacy.revision
        await self.privacy.async_set_sources(user_id, sources)
        job = self._running
        if self.privacy.revision != revision or (job and job.key.user_id == user_id):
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
            recap
            if recap and recap.privacy_token in await self._async_privacy_tokens(key)
            else None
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
    def async_start(self, key: RecapKey, *, actor_id: str | None = None) -> Job:
        """Start a job for `key`. Raises AlreadyRunningError if one is running."""
        if self._restoring:
            raise AlreadyRunningError
        return self._start(key, actor_id=actor_id)

    @callback
    def _start(
        self, key: RecapKey, *, actor_id: str | None, recovery: PendingGeneration | None = None
    ) -> Job:
        self._check_target(key)
        if self._running is not None or self._stopping:
            raise AlreadyRunningError
        pending = recovery or self._pending
        job = Job(key=key, actor_id=actor_id, resumed=recovery is not None)
        if pending is not None:
            job.request_id = pending.request_id
        if recovery is not None:
            job.snapshot = recovery.privacy_token
            job.source_snapshot = recovery.source_token
            job.target_version = recovery.version
        self._pending = None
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
        job.begun = True
        try:
            work_checkpoint()
            await self.privacy.async_load()
            self._check_target(job.key)
            token = await self._async_prepare(job)
            async with self.work_lock:
                await self._async_check_privacy(job.key, token)
                await self._async_authorize(job.key, job.actor_id)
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
            await async_join(self._async_finalize(job))

    async def _async_prepare(self, job: Job) -> str:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        await self._async_authorize(job.key, job.actor_id)
        token = await self._async_privacy_token(job.key)
        previous = await self._storage.get(job.key)
        version = previous.version + 1 if previous else 1
        source = self._source_token()
        if job.resumed and (job.snapshot, job.target_version, job.source_snapshot) != (
            token,
            version,
            source,
        ):
            raise PermissionDeniedError("privacy_changed")
        job.snapshot, job.target_version, job.source_snapshot = token, version, source
        async with self.publication_lock:
            await self._async_check_privacy(job.key, token)
            await self._async_authorize(job.key, job.actor_id)
            await async_join(
                self.recovery_storage.save(
                    PendingGeneration(
                        job.request_id, job.key.as_dict(), job.actor_id, token, source, version
                    )
                )
            )
            await self._async_check_privacy(job.key, token)
        self.recovery_error = None
        return token

    async def _async_publish(self, job: Job, recap: Recap, token: str) -> Recap:
        await self._async_authorize(job.key, job.actor_id)
        await self._async_check_privacy(job.key, token)
        recap = replace(recap, privacy_token=token)
        await self._storage.save(recap)
        await self._async_authorize(job.key, job.actor_id)
        await self._async_check_privacy(job.key, token)
        self.recaps[job.key] = recap
        job.state = JobState.READY
        job.progress = 1.0
        return recap

    @callback
    def _finish(self, job: Job) -> None:
        if job.finished is not None:
            return
        job.finished = dt_util.utcnow()
        if self._running is job:
            self._running = None
        self._async_notify(job)

    @callback
    def _cancelled_before_start(self, job: Job, task: asyncio.Task[None]) -> None:
        if task.cancelled() and job.finished is None:
            job.state = JobState.CANCELLED
            self._task = self._entry.async_create_background_task(
                self._hass,
                self._async_finalize(job),
                "ha_wrapped finish cancelled request",
                eager_start=False,
            )

    async def _async_finalize(self, job: Job) -> None:
        try:
            if not job.preserve_request:
                await async_join(self.recovery_storage.clear(job.request_id))
        except (OSError, HomeAssistantError) as err:
            self._recovery_failed(err)
        finally:
            self._finish(job)

    async def _async_check_privacy(self, key: RecapKey, token: str) -> None:
        from .permissions import PermissionDeniedError  # noqa: PLC0415

        if token != await self._async_privacy_token(key):
            raise PermissionDeniedError("privacy_changed")

    async def _async_build(self, job: Job) -> Recap:
        from .engine.runner import generate  # noqa: PLC0415

        version = job.target_version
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
            period=job.key.period(dt_util.get_default_time_zone()),
            **self.settings.source_exclusions,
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
        cards, narration = story.cards, None
        settings = self.settings
        if settings.ai_task_entity:
            from .narration import async_narrate  # noqa: PLC0415

            cards, narration = await async_narrate(
                self._hass,
                cards,
                scope=job.key.scope,
                entity_id=settings.ai_task_entity,
                tone=settings.ai_tone,
                include_names=settings.ai_include_names,
            )
        return Recap(
            key=job.key,
            generated=dt_util.utcnow(),
            version=version,
            cards=cards,
            skipped=story.skipped,
            capabilities=story.capabilities,
            unavailable=story.unavailable,
            narration=narration,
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
            if self._task is not None and job.begun:
                self._task.cancel()
            self._async_notify(job)
        job.preserve_request = False
        return True

    async def async_request_cancel(self, key: RecapKey, job_id: str) -> bool:
        """Acknowledge Stop only after the matching recovery record is durably cleared."""
        if self._stopping:
            return False
        return await self._async_control(self._async_request_cancel(key, job_id))

    async def _async_request_cancel(self, key: RecapKey, job_id: str) -> bool:
        job = self.jobs.get(key)
        if job is None or job.id != job_id or job.publishing:
            return False
        if self._running is job:
            if not self.async_cancel(key, job_id):
                return False
            job.stopped_by_user = True
        elif job.state is not JobState.CANCELLED or not job.cancel_requested:
            return False
        await self.recovery_storage.clear(job.request_id)
        self.recovery_error = None
        return True

    async def async_wait_stopped(self) -> None:
        """Join the job before config-entry task cancellation or recorder shutdown."""
        while controls := [task for task in self._controls if not task.done()]:
            await async_join(asyncio.gather(*controls, return_exceptions=True))
        if self._restore_task is not None:
            await async_join(asyncio.gather(self._restore_task, return_exceptions=True))
        while (task := self._task) is not None:
            await async_join(asyncio.gather(task, return_exceptions=True))
            if self._task is task:
                break

    @callback
    def async_prepare_stop(self) -> None:
        """Reject new requests while unloading and request a safe stop of current work."""
        self._stopping = True
        if (job := self._running) is not None:
            preserve = job.preserve_request or not job.cancel_requested
            self.async_cancel()
            job.preserve_request = preserve


@dataclass(slots=True)
class WrappedData:
    """Runtime data stored on the config entry."""

    entry: WrappedConfigEntry
    jobs: JobManager
    schema_version: int
    schema_supported: bool
    dialect: str | None
    bundle_url: str
    rollups: RollupCoordinator
    observations: ObservationCoordinator
    schedule: ScheduleCoordinator
    notifications: NotificationCoordinator

    @property
    def settings(self) -> Settings:
        """Return the current settings, read from the entry's options."""
        return self.jobs.settings
