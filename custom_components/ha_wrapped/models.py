"""Runtime models for HA Wrapped: settings, recap keys, jobs and recaps."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
import logging
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ADMINS_VIEW_USERS,
    CONF_EXCLUDED_USERS,
    CONF_HOME_VISIBILITY,
    DEFAULT_OPTIONS,
    VISIBILITY_EVERYONE,
)
from .engine.types import Period

MONTHS_IN_YEAR = 12

_LOGGER = logging.getLogger(__name__)

type WrappedConfigEntry = ConfigEntry[WrappedData]


@dataclass(frozen=True, slots=True)
class Settings:
    """Options that decide who may see and generate what."""

    home_visible_to_everyone: bool
    admins_can_view_user_wrapped: bool
    excluded_users: frozenset[str]

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> Settings:
        """Build settings from config entry options, filling defaults."""
        merged = {**DEFAULT_OPTIONS, **options}
        return cls(
            home_visible_to_everyone=merged[CONF_HOME_VISIBILITY] == VISIBILITY_EVERYONE,
            admins_can_view_user_wrapped=bool(merged[CONF_ADMINS_VIEW_USERS]),
            excluded_users=frozenset(merged[CONF_EXCLUDED_USERS]),
        )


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

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dict."""
        return {
            **self.key.as_dict(),
            "state": self.state.value,
            "progress": self.progress,
            "started": self.started.isoformat(),
            "finished": self.finished.isoformat() if self.finished else None,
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
    before subscribers see readiness. Personal insights arrive in M4.
    """

    def __init__(self, hass: HomeAssistant, entry: WrappedConfigEntry) -> None:
        """Initialise the manager."""
        from .storage import RecapStorage  # noqa: PLC0415

        self._hass = hass
        self._entry = entry
        self._listeners: list[JobListener] = []
        self.jobs: dict[RecapKey, Job] = {}
        self.recaps: dict[RecapKey, Recap] = {}
        self._running: Job | None = None
        self._storage = RecapStorage(hass, entry.entry_id)

    async def async_get_recap(self, key: RecapKey) -> Recap | None:
        """Load only the requested year, preserving scope and owner separation."""
        if key not in self.recaps and (recap := await self._storage.get(key)) is not None:
            self.recaps[key] = recap
        return self.recaps.get(key)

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
            listener(job)

    @callback
    def async_start(self, key: RecapKey) -> Job:
        """Start a job for `key`. Raises AlreadyRunningError if one is running."""
        if self._running is not None:
            raise AlreadyRunningError
        job = Job(key=key)
        self._running = job
        self.jobs[key] = job
        self._async_notify(job)
        self._entry.async_create_background_task(
            self._hass, self._async_run(job), f"ha_wrapped generate {key.scope} {key.year}"
        )
        return job

    async def _async_run(self, job: Job) -> None:
        try:
            recap = await self._async_build(job)
            await self._storage.save(recap)
        except Exception:
            _LOGGER.exception("Generating the %s recap for %s failed", job.key.scope, job.key.year)
            job.state = JobState.ERROR
        else:
            self.recaps[job.key] = recap
            job.state = JobState.READY
            job.progress = 1.0
        finally:
            job.finished = dt_util.utcnow()
            self._running = None
            self._async_notify(job)

    async def _async_build(self, job: Job) -> Recap:
        from .engine.runner import generate  # noqa: PLC0415

        previous = await self.async_get_recap(job.key)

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
            excluded_users=Settings.from_options(self._entry.options).excluded_users,
        )
        return Recap(
            key=job.key,
            generated=dt_util.utcnow(),
            version=previous.version + 1 if previous else 1,
            cards=story.cards,
            skipped=story.skipped,
            capabilities=story.capabilities,
            unavailable=story.unavailable,
        )

    @callback
    def async_cancel(self) -> None:
        """Mark the running job cancelled. Its task is cancelled by the entry on unload."""
        if (job := self._running) is not None:
            job.state = JobState.CANCELLED
            job.finished = dt_util.utcnow()
            self._running = None
            self._async_notify(job)


@dataclass(slots=True)
class WrappedData:
    """Runtime data stored on the config entry."""

    entry: WrappedConfigEntry
    jobs: JobManager
    schema_version: int
    schema_supported: bool
    dialect: str | None
    bundle_url: str

    @property
    def settings(self) -> Settings:
        """Return the current settings, read from the entry's options."""
        return Settings.from_options(self.entry.options)
