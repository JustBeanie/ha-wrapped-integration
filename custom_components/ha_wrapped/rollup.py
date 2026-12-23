"""Nightly completed-day rollups, retained-history backfill and startup catch-up."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta, tzinfo
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import DOMAIN, ISSUE_STALE_ROLLUPS
from .engine.types import Inputs, Period, PeriodContext
from .permissions import PermissionDeniedError, eligible_user
from .providers.access import SourcePolicy, async_source_policy
from .providers.activity import ActivityProvider
from .providers.household import HouseholdPresenceProvider
from .providers.personal import PhoneActivityProvider, PresenceProvider
from .rollup_data import encode, encode_presence
from .work import async_join, async_worker

if TYPE_CHECKING:
    from .models import JobManager, WrappedConfigEntry

_LOGGER = logging.getLogger(__name__)
STALE_DAYS = 7


def day_period(day: date, zone: tzinfo) -> Period:
    """Keep midnight boundaries in the configured zone, including DST transitions."""
    return Period(
        datetime.combine(day, time.min, zone).astimezone(UTC),
        datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(UTC),
        zone,
    )


class RollupCoordinator:
    """One scheduled task; no periodic polling, and at most one day on the recorder at a time."""

    def __init__(self, hass: HomeAssistant, entry: WrappedConfigEntry, jobs: JobManager) -> None:
        """Use the job manager's storage, consent and shared recorder-work lock."""
        self.hass, self.entry, self.jobs = hass, entry, jobs
        self.storage = jobs.rollup_storage
        self._remove_timer: Callable[[], None] | None = None
        self._task: asyncio.Task[None] | None = None
        self.last_day: str | None = None
        self.error: str | None = None
        self.backfilled = 0
        self._stopped = False

    def _lag(self) -> int:
        """Allow a new installation seven completed days before reporting missing collection."""
        zone = dt_util.get_default_time_zone()
        yesterday = dt_util.utcnow().astimezone(zone).date() - timedelta(days=1)
        baseline = (
            date.fromisoformat(self.last_day)
            if self.last_day is not None
            else self.entry.created_at.astimezone(zone).date()
        )
        return max(0, (yesterday - baseline).days)

    @callback
    def _update_repair(self) -> None:
        if not self.jobs.settings.rollups_enabled:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_STALE_ROLLUPS)
        elif self._stopped:
            return
        elif self._lag() > STALE_DAYS:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                ISSUE_STALE_ROLLUPS,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_STALE_ROLLUPS,
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_STALE_ROLLUPS)

    @property
    def running(self) -> bool:
        """Report only a live task, not a stale persisted running flag."""
        return self._task is not None and not self._task.done()

    @property
    def status(self) -> dict[str, Any]:
        """Expose dates and health only, without source IDs or other users' metadata."""
        return {
            "enabled": self.jobs.settings.rollups_enabled,
            "running": self.running,
            "last_day": self.last_day,
            "days_saved_this_run": self.backfilled,
            "error": self.error,
            "days_behind": self._lag() if self.last_day is not None else None,
            "stale": self.jobs.settings.rollups_enabled and self._lag() > STALE_DAYS,
        }

    @callback
    def async_configure(self) -> None:
        """Apply the collection option immediately, keeping existing saved history."""
        if not self.jobs.settings.rollups_enabled:
            self.async_stop()
            self._update_repair()
            return
        self._stopped = False
        if self._remove_timer is None:
            self._remove_timer = async_track_time_change(
                self.hass, self._scheduled, hour=0, minute=5, second=0
            )
            if self.hass.is_running:
                self.async_request()
                return

            @callback
            def _started(_hass: HomeAssistant) -> None:
                # Backfill after HA has started, not while the recorder is busy booting (#107).
                if not self._stopped:
                    self.async_request()

            self.entry.async_on_unload(async_at_started(self.hass, _started))

    @callback
    def _scheduled(self, _now: datetime) -> None:
        self.async_request()

    @callback
    def async_request(self) -> None:
        """Coalesce overlapping startup/nightly requests instead of spawning duplicate backfills."""
        if self.running or not self.jobs.settings.rollups_enabled:
            return
        self._task = self.entry.async_create_background_task(
            self.hass, self.async_run(), "ha_wrapped daily rollups"
        )

    @callback
    def async_stop(self) -> None:
        """Remove the timer and cancel pending work on disable or unload."""
        self._stopped = True
        if self._remove_timer is not None:
            self._remove_timer()
            self._remove_timer = None
        if self._task is not None:
            self._task.cancel()

    async def async_wait_stopped(self) -> None:
        """Join the current recorder chunk before unloading its owning entry."""
        if self._task is not None:
            await async_join(asyncio.gather(self._task, return_exceptions=True))

    async def async_run(self) -> None:
        """Replace completed days idempotently; a failed day remains retryable on the next run."""
        self.error, self.backfilled = None, 0
        try:
            self.last_day = None
            timezone = self.hass.config.time_zone
            today = dt_util.utcnow().astimezone(dt_util.get_default_time_zone()).date()
            # The index alone says which days are saved; no day file is loaded to check.
            saved = await self.storage.committed(timezone)
            self.last_day = max(
                (day for day in saved if date.fromisoformat(day) < today), default=None
            )
            self._update_repair()
            await self._run(timezone, saved)
        except PermissionDeniedError:
            self.error = "Privacy settings changed; interrupted rollup work will be retried."
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - never log raw source error payloads
            self.error = "Daily rollups could not be saved. The next run will retry."
            _LOGGER.error(  # noqa: TRY400 - source exceptions can contain private payloads
                "Daily rollups failed (%s); the next startup or nightly run will retry",
                type(err).__name__,
            )
        finally:
            self._update_repair()

    async def _policy(self, user_id: str | None = None) -> SourcePolicy:
        settings = self.jobs.settings
        return await async_source_policy(
            self.hass,
            "user" if user_id else "home",
            user_id,
            **settings.source_exclusions,
        )

    async def _run(self, timezone: str, saved: set[str]) -> None:
        policy = await self._policy()
        oldest = await ActivityProvider(self.hass, policy).async_oldest()
        if oldest is None:
            return
        zone = dt_util.get_default_time_zone()
        today = dt_util.utcnow().astimezone(zone).date()
        cursor = oldest.astimezone(zone).date()
        yesterday = today - timedelta(days=1)
        if yesterday.isoformat() in saved and oldest > day_period(yesterday, zone).start:
            # The recorder already purged part of yesterday; keep the complete saved day.
            cursor = today
        while cursor < today and self.jobs.settings.rollups_enabled:
            day = cursor.isoformat()
            # Refresh yesterday for delayed recorder commits; older completed days are immutable.
            if cursor == yesterday or day not in saved:
                async with self.jobs.work_lock:
                    await self._capture(cursor, zone)
                self.backfilled += 1
            if self.last_day is None or day > self.last_day:
                self.last_day = day
            cursor += timedelta(days=1)
            await asyncio.sleep(0)

    async def _capture(self, day: date, zone: tzinfo) -> None:
        settings = self.jobs.settings
        snapshot = settings.privacy_token(0)
        policy = await self._policy()
        ctx = PeriodContext(day_period(day, zone), Inputs())
        timezone = ctx.period.timezone
        await ActivityProvider(self.hass, policy, capture=True).collect(ctx)
        await HouseholdPresenceProvider(self.hass, policy).collect(ctx)
        data = await async_worker(self.hass, encode, ctx, policy)
        for user in await self.hass.auth.async_get_users():
            if not eligible_user(user) or user.id in settings.excluded_users:
                continue
            personal_policy = await self._policy(user.id)
            personal = PeriodContext(ctx.period, Inputs(), "user", user.id)
            await PresenceProvider(self.hass, personal_policy).collect(personal)
            await PhoneActivityProvider(self.hass, personal_policy).collect(personal)
            if personal.inputs.presence is not None:
                data["presence"][user.id] = encode_presence(personal.inputs.presence)
            data["phone"][user.id] = {
                entity_id: encode_presence(value)
                for entity_id, value in personal.inputs.phone_activity.items()
            }
        # Opt-out cleanup cannot finish before this publication finishes or is rejected.
        async with self.jobs.publication_lock:
            self._check_policy(snapshot, timezone)
            await async_join(self.storage.put(day.isoformat(), data))
            self._check_policy(snapshot, timezone)

    def _check_policy(self, snapshot: str, timezone: str) -> None:
        if (
            snapshot != self.jobs.settings.privacy_token(0)
            or timezone != self.hass.config.time_zone
        ):
            raise PermissionDeniedError("privacy_changed")
