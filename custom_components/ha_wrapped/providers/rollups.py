"""Disjoint saved-day and retained-history sources, filtered before producing inputs."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant

from custom_components.ha_wrapped.engine.types import (
    Capability,
    HouseholdPresence,
    Inputs,
    Period,
    PeriodContext,
)
from custom_components.ha_wrapped.household_data import decode_household, merge_household
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.rollup_data import (
    decode_presence,
    merge_activity,
    merge_presence,
    reduce_activity,
)
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from custom_components.ha_wrapped.work import async_worker

from .access import SourcePolicy
from .activity import ActivityProvider, day_end
from .household import HouseholdPresenceProvider
from .personal import PhoneActivityProvider, PresenceProvider, require_owner

if TYPE_CHECKING:
    from custom_components.ha_wrapped.checkpoints import CheckpointSession

TIMEZONE_NOTE = (
    "Saved local-hour buckets use a different home timezone and cannot be reinterpreted."
)


def day_windows(period: Period) -> Iterator[tuple[str, Period, bool]]:
    """Partition at local midnight; a DST day may contain 23, 24 or 25 hours."""
    zone = ZoneInfo(period.timezone)
    cursor = period.start
    while cursor < period.end:
        local_start = cursor.astimezone(zone).replace(hour=0, minute=0, second=0, microsecond=0)
        boundary = day_end(cursor, period.timezone)
        end = min(boundary, period.end)
        yield (
            local_start.date().isoformat(),
            Period(cursor, end, period.timezone),
            cursor == local_start.astimezone(UTC) and end == boundary,
        )
        cursor = end


class SavedActivityProvider(ActivityProvider):
    """Use a committed rollup for a whole local day, otherwise query a contiguous raw gap."""

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy,
        storage: RollupStorage,
        *,
        manual_only: bool = False,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Share the existing metadata preparation and source ownership policy."""
        super().__init__(hass, policy, manual_only=manual_only, checkpoints=checkpoints)
        self.storage = storage

    async def collect(self, ctx: PeriodContext) -> None:
        """Never mix two sources for the same date, including a partially retained saved day."""
        if (ctx.scope, ctx.user_id) != (self.policy.scope, self.policy.user_id):
            raise PermissionDeniedError("other_user")
        dates = await self.storage.dates()
        self._prepare_names()
        self._prepare_rooms(ctx)
        gap: datetime | None = None
        for day, window, complete in day_windows(ctx.period):
            if complete and day in dates and dates[day] != ctx.period.timezone:
                ctx.inputs.unavailable["S12.timezone"] = TIMEZONE_NOTE
            saved = (
                await self.storage.get(day, ctx.period.timezone)
                if complete and dates.get(day) == ctx.period.timezone
                else None
            )
            if saved is None:
                gap = gap or window.start
                continue
            if gap is not None:
                await self._raw(ctx, gap, window.start)
                gap = None
            await async_worker(self.hass, self._reduce_saved, ctx, saved)
        if gap is not None:
            await self._raw(ctx, gap, ctx.period.end)

    def _reduce_saved(self, ctx: PeriodContext, saved: dict[str, Any]) -> None:
        reduce_activity(ctx, saved, self.policy, self.names, manual_only=self.manual_only)

    async def _raw(self, ctx: PeriodContext, start: datetime, end: datetime) -> None:
        partial = PeriodContext(
            Period(start, end, ctx.period.timezone), Inputs(), ctx.scope, ctx.user_id
        )
        await ActivityProvider(
            self.hass, self.policy, manual_only=self.manual_only, checkpoints=self.checkpoints
        ).collect(partial)
        await async_worker(self.hass, merge_activity, ctx.inputs, partial.inputs)


class SavedHouseholdProvider(HouseholdPresenceProvider):
    """Use one whole saved day or its retained raw gap, never both."""

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy,
        storage: RollupStorage,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Use the same roster and session rules as nightly collection."""
        super().__init__(hass, policy, checkpoints)
        self.storage = storage

    async def collect(self, ctx: PeriodContext) -> None:
        """Stream daily evidence, falling back for legacy days without household reductions."""
        if ctx.scope != "home" or self.policy.scope != "home":
            raise PermissionDeniedError("other_user")
        dates = await self.storage.dates()
        gap: datetime | None = None
        for day, window, complete in day_windows(ctx.period):
            if complete and day in dates and dates[day] != ctx.period.timezone:
                ctx.inputs.unavailable["S12.timezone"] = TIMEZONE_NOTE
            saved = (
                await self.storage.get(day, ctx.period.timezone)
                if complete and dates.get(day) == ctx.period.timezone
                else None
            )
            if saved is None or saved.get("household") is None:
                gap = gap or window.start
                continue
            if gap is not None:
                await self._raw_household(ctx, Period(gap, window.start, ctx.period.timezone))
                gap = None
            self._merge_household(ctx, decode_household(saved["household"], self.policy))
        if gap is not None:
            await self._raw_household(ctx, Period(gap, ctx.period.end, ctx.period.timezone))

    async def _raw_household(self, ctx: PeriodContext, period: Period) -> None:
        partial = PeriodContext(period, Inputs())
        await HouseholdPresenceProvider(self.hass, self.policy, self.checkpoints).collect(partial)
        ctx.inputs.unavailable.update(partial.inputs.unavailable)
        if partial.inputs.household is not None:
            self._merge_household(ctx, partial.inputs.household)

    def _merge_household(self, ctx: PeriodContext, data: HouseholdPresence) -> None:
        ctx.inputs.household = merge_household(ctx.inputs.household, data)
        if not ctx.inputs.household.away_eligible:
            ctx.inputs.unavailable["S12.household.away"] = (
                "All-away is omitted because the tracked roster, "
                "ownership or privacy policy changed."
            )
        if data.home_days or data.known_seconds:
            ctx.inputs.capabilities.add(Capability.HOUSEHOLD_PRESENCE)


class SavedPersonalProvider:
    """Join owned presence/phone daily reductions and raw gaps, without loading other users."""

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy,
        storage: RollupStorage,
        kind: Literal["presence", "phone"],
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Retain the same public history helpers for any uncached period."""
        self.hass, self.policy, self.storage, self.kind = hass, policy, storage, kind
        self.checkpoints = checkpoints
        self.id = "S3.presence" if kind == "presence" else "S10.activity"
        self._names: dict[str, str] = {}

    async def collect(self, ctx: PeriodContext) -> None:
        """Only this target user's owned reductions enter the temporary personal input."""
        require_owner(ctx, self.policy)
        self._names = {
            entity_id: state.name
            for entity_id, owner in self.policy.owners.items()
            if owner == ctx.user_id
            and self.policy.allows(entity_id)
            and (state := self.hass.states.get(entity_id)) is not None
        }
        dates = await self.storage.dates()
        if not any(timezone == ctx.period.timezone for timezone in dates.values()):
            if dates:
                ctx.inputs.unavailable["S12.timezone"] = TIMEZONE_NOTE
            await self._raw(ctx)
            return
        for day, window, complete in day_windows(ctx.period):
            saved = (
                await self.storage.get(day, ctx.period.timezone)
                if complete and dates.get(day) == ctx.period.timezone
                else None
            )
            partial = PeriodContext(window, Inputs(), ctx.scope, ctx.user_id)
            values = saved.get(self.kind, {}).get(ctx.user_id) if saved else None
            if values and (
                (self.kind == "presence" and "recording_verified" not in values)
                or (
                    self.kind == "phone"
                    and any("recording_verified" not in item for item in values.values())
                )
            ):
                values = None
                partial.inputs.unavailable["S12.sessions"] = (
                    "Older saved presence lacks recording-session bounds; "
                    "retained history is used when available."
                )
            if values and self.kind == "presence" and not self._allowed(values["entity_id"]):
                values = None
            if values is None:
                await self._raw(partial)
                sources = ("S3.history",) if self.kind == "presence" else ("S3.history", "S10")
            else:
                await async_worker(self.hass, self._decode, partial, values)
                sources = ("S12",)
            await async_worker(self.hass, self._merge, ctx, partial, sources)

    async def _raw(self, ctx: PeriodContext) -> None:
        provider = PresenceProvider if self.kind == "presence" else PhoneActivityProvider
        await provider(self.hass, self.policy, self.checkpoints).collect(ctx)

    def _decode(self, ctx: PeriodContext, values: dict[str, Any]) -> None:
        if self.kind == "presence":
            if self._allowed(values["entity_id"]):
                ctx.inputs.presence = decode_presence(values)
        else:
            ctx.inputs.phone_activity = {
                entity_id: decode_presence(data)
                for entity_id, data in values.items()
                if self._allowed(entity_id)
            }
            ctx.inputs.source_names = {
                entity_id: self._names.get(entity_id, entity_id)
                for entity_id in ctx.inputs.phone_activity
            }
            if len(ctx.inputs.phone_activity) != len(values):
                ctx.inputs.unavailable["S12.privacy"] = (
                    "Some saved phone activity was omitted by the current privacy policy."
                )

    def _allowed(self, entity_id: str) -> bool:
        return (
            self.policy.allows(entity_id)
            and self.policy.owners.get(entity_id) == self.policy.user_id
        )

    def _merge(self, ctx: PeriodContext, partial: PeriodContext, sources: tuple[str, ...]) -> None:
        ctx.inputs.unavailable.update(partial.inputs.unavailable)
        ctx.inputs.source_names.update(partial.inputs.source_names)
        if self.kind == "presence" and partial.inputs.presence is not None:
            ctx.inputs.presence = merge_presence(
                ctx.inputs.presence, partial.inputs.presence, partial.period.start
            )
            ctx.inputs.presence_sources = tuple(
                sorted(set(ctx.inputs.presence_sources) | set(sources))
            )
            ctx.inputs.capabilities.add(Capability.PRESENCE)
        elif self.kind == "phone":
            for entity_id, data in partial.inputs.phone_activity.items():
                ctx.inputs.phone_activity[entity_id] = merge_presence(
                    ctx.inputs.phone_activity.get(entity_id), data, partial.period.start
                )
            if partial.inputs.phone_activity:
                ctx.inputs.phone_sources = tuple(
                    sorted(set(ctx.inputs.phone_sources) | set(sources))
                )
                ctx.inputs.capabilities.add(Capability.PHONE)
