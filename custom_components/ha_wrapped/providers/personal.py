"""Owned presence and explicitly selected inventories, reduced without private payloads."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from homeassistant.components import calendar, todo
from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.checkpoints import digest
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    Inputs,
    InventoryCount,
    Period,
    PeriodContext,
    Presence,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.work import async_recorder, async_worker, work_checkpoint

from . import recorder_helpers as history
from .access import SourcePolicy, async_source_policy
from .activity import HELPER_WINDOW, INVALID, ActivityProvider, day_end
from .presence_checkpoints import encode, restore
from .recording import has_boundary, intersect, recording_windows
from .statistics_checkpoints import months

if TYPE_CHECKING:
    from custom_components.ha_wrapped.checkpoints import CheckpointSession
    from custom_components.ha_wrapped.rollup_storage import RollupStorage


def require_owner(ctx: PeriodContext, policy: SourcePolicy) -> None:
    """Reject household contexts and mismatched users before reading sources."""
    if (
        ctx.scope != "user"
        or not ctx.user_id
        or (ctx.scope, ctx.user_id) != (policy.scope, policy.user_id)
    ):
        raise PermissionDeniedError("other_user")


class PresenceProvider:
    """S3/S10: one user's primary person, or a proven owned mobile tracker."""

    id = "S3.presence"
    checkpoint_labels: frozenset[str] | None = None

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Bind the same ownership and exclusions used for attributed actions."""
        self.hass, self.policy = hass, policy
        self.checkpoints = checkpoints

    async def collect(self, ctx: PeriodContext) -> None:
        """Read short helper windows with attributes disabled, preferring person entities."""
        require_owner(ctx, self.policy)
        candidates = sorted(
            entity_id
            for entity_id, owner in self.policy.owners.items()
            if owner == ctx.user_id
            and self.policy.allows(entity_id)
            and entity_id.partition(".")[0] in {"person", "device_tracker"}
        )
        candidates.sort(key=lambda entity_id: (not entity_id.startswith("person."), entity_id))
        recorder = get_instance(self.hass)
        oldest = recorder.states_manager.oldest_ts
        if not candidates or oldest is None:
            ctx.inputs.unavailable[self.id] = (
                "No retained person or mobile tracker history with proven ownership."
            )
            return
        start = max(ctx.period.start, dt_util.utc_from_timestamp(oldest))
        end = min(ctx.period.end, dt_util.utcnow())
        for entity_id in candidates:
            presence = await self._collect_entity(ctx, entity_id, start, end)
            if presence.seconds:
                presence.coverage = Coverage(
                    start,
                    end,
                    None,
                    "Retained presence states integrated between observations; missing changes or "
                    "downtime may affect durations. Boundary stretches can be partial. "
                    "Zone names only.",
                )
                ctx.inputs.presence = presence
                ctx.inputs.capabilities.add(Capability.PRESENCE)
                return
        ctx.inputs.unavailable[self.id] = (
            "No known presence states in the retained part of this period."
        )

    async def _collect_entity(
        self, ctx: PeriodContext, entity_id: str, start: datetime, end: datetime
    ) -> Presence:
        runs = await async_recorder(self.hass, recording_windows, self.hass, start, end)
        presence = Presence(entity_id, recording_verified=runs is not None)
        if runs is None:
            ctx.inputs.unavailable["S3.sessions"] = (
                "Recording-session bounds are unavailable for this schema; "
                "held states may include downtime."
            )
        recorder = get_instance(self.hass)
        database = digest([recorder.db_url, recorder.schema_version])
        source = self.id.partition(".")[0]
        # Daily raw gaps must coexist with other days for this entity in the same month.
        key = f"{self.id}:{entity_id}:{digest(ctx.period.as_dict())}"
        now = dt_util.utcnow()
        complete = {month for month, _start, stop in months(ctx.period) if stop <= now}
        for month, left, right in months(Period(start, end, ctx.period.timezone)):
            spans = intersect(runs, left, right)
            cacheable = self.checkpoints if month in complete else None
            saved = await cacheable.get(source, month) if cacheable else {}
            fingerprint = (
                await async_worker(
                    self.hass,
                    digest,
                    [
                        "presence-v1",
                        database,
                        ctx.period.as_dict(),
                        key,
                        left.isoformat(),
                        right.isoformat(),
                        [
                            [
                                span.start.isoformat(),
                                span.end.isoformat(),
                                span.session_start.isoformat(),
                            ]
                            for span in spans
                        ],
                        await async_worker(self.hass, encode, presence, self.checkpoint_labels),
                    ],
                )
                if cacheable
                else ""
            )
            item = saved.get(key)
            if (
                isinstance(item, dict)
                and item.get("input") == fingerprint
                and item.get("output") == await async_worker(self.hass, digest, item.get("data"))
                and (
                    restored := await async_worker(
                        self.hass,
                        restore,
                        presence,
                        item.get("data"),
                        Period(start, right, ctx.period.timezone),
                        self.checkpoint_labels,
                    )
                )
                is not None
            ):
                presence = restored
                await asyncio.sleep(0)
                continue
            for span in spans:
                cursor = span.start
                while cursor < span.end:
                    stop = min(cursor + HELPER_WINDOW, span.end)
                    boundary = await async_recorder(
                        self.hass, has_boundary, self.hass, entity_id, cursor, span.session_start
                    )
                    await async_recorder(
                        self.hass, self._reduce, ctx, presence, cursor, stop, boundary
                    )
                    cursor = stop
                    await asyncio.sleep(0)
            if cacheable:
                data = await async_worker(self.hass, encode, presence, self.checkpoint_labels)
                saved[key] = {
                    "input": fingerprint,
                    "output": await async_worker(self.hass, digest, data),
                    "data": data,
                }
                await cacheable.put(source, month, saved)
        if self.checkpoints and self.checkpoints.failed:
            ctx.inputs.unavailable[f"{self.id}.checkpoints"] = (
                "Some computation checkpoints are unavailable; "
                "remaining history was read from recorder."
            )
        return presence

    def _reduce(
        self,
        ctx: PeriodContext,
        presence: Presence,
        start: datetime,
        end: datetime,
        include_initial: bool = True,
    ) -> None:
        records = history.get_significant_states(
            self.hass,
            start - timedelta(microseconds=1),
            end,
            [presence.entity_id],
            include_start_time_state=include_initial,
            significant_changes_only=False,
            minimal_response=False,
            no_attributes=True,
        ).get(presence.entity_id, [])
        states = [state for state in records if isinstance(state, State)]
        if not states:
            presence.away_stretch = 0
            presence.prefix_open = False
            presence.observed_until = end
        for index, state in enumerate(states):
            work_checkpoint()
            left = max(start, state.last_updated)
            right = min(states[index + 1].last_updated if index + 1 < len(states) else end, end)
            if right <= left:
                continue
            if left > (presence.observed_until or ctx.period.start):
                presence.away_stretch = 0
                presence.prefix_open = False
            presence.observed_until = right
            if state.state in INVALID:
                presence.away_stretch = 0
                presence.prefix_open = False
                continue
            seconds = (right - left).total_seconds()
            presence.seconds[state.state] = presence.seconds.get(state.state, 0) + seconds
            if state.state == "home":
                presence.away_stretch = 0
                presence.prefix_open = False
            else:
                presence.away_stretch += seconds
                presence.longest_away = max(presence.longest_away, presence.away_stretch)
                if presence.prefix_open:
                    presence.away_prefix += seconds
            cursor = left
            while cursor < right:
                local_date = cursor.astimezone(ZoneInfo(ctx.period.timezone)).date().isoformat()
                (presence.home_days if state.state == "home" else presence.away_days).add(
                    local_date
                )
                cursor = min(day_end(cursor, ctx.period.timezone), right)


ACTIVITIES = frozenset(
    {
        "still",
        "walking",
        "running",
        "on_bicycle",
        "on_foot",
        "in_vehicle",
        "stationary",
        "automotive",
        "cycling",
    }
)


class PhoneActivityProvider(PresenceProvider):
    """S10: allowlisted activity labels from proven owned mobile-app sensors."""

    id = "S10.activity"
    checkpoint_labels = ACTIVITIES

    async def collect(self, ctx: PeriodContext) -> None:
        """Do not turn phone location, network names or arbitrary sensor text into facts."""
        require_owner(ctx, self.policy)
        ids = sorted(
            entity.entity_id
            for entity in er.async_get(self.hass).entities.values()
            if entity.platform == "mobile_app"
            and entity.domain == "sensor"
            and entity.unique_id.lower().endswith(("_activity", "_detected_activity"))
            and self.policy.owners.get(entity.entity_id) == ctx.user_id
            and self.policy.allows(entity.entity_id)
        )
        recorder = get_instance(self.hass)
        oldest = recorder.states_manager.oldest_ts
        if oldest is None or not ids:
            ctx.inputs.unavailable[self.id] = (
                "No retained activity sensor with proven mobile-app ownership."
            )
            return
        for entity_id in ids:
            start = max(ctx.period.start, dt_util.utc_from_timestamp(oldest))
            end = min(ctx.period.end, dt_util.utcnow())
            data = await self._collect_entity(ctx, entity_id, start, end)
            allowed: dict[str, float] = {}
            for raw, seconds in data.seconds.items():
                label = raw.casefold().replace(" ", "_")
                if label in ACTIVITIES:
                    allowed[label] = allowed.get(label, 0) + seconds
            data.seconds = allowed
            data.coverage = Coverage(
                start,
                end,
                None,
                "Retained phone activity labels integrated between observations. Sensor reporting "
                "and missing changes affect coverage; "
                "only recognized activity labels are included.",
            )
            if allowed:
                ctx.inputs.phone_activity[entity_id] = data
                ctx.inputs.capabilities.add(Capability.PHONE)
                state = self.hass.states.get(entity_id)
                ctx.inputs.source_names[entity_id] = state.name if state else entity_id
        if not ctx.inputs.phone_activity:
            ctx.inputs.unavailable[self.id] = (
                "No recognized activity labels in the retained window."
            )


def event_start(value: date | datetime, timezone: str) -> datetime | None:
    """All-day events use local midnight; ambiguous naive datetimes are not guessed."""
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo is not None else None
    return datetime.combine(value, time.min, ZoneInfo(timezone)).astimezone(UTC)


class PersonalInventoryProvider:
    """S11: only selected, readable calendars/lists; count dates, never titles or attendance."""

    id = "S11"

    def __init__(self, hass: HomeAssistant, policy: SourcePolicy, sources: PersonalSources) -> None:
        """Keep source selection distinct from inferred phone/person ownership."""
        self.hass, self.policy, self.sources = hass, policy, sources

    async def collect(self, ctx: PeriodContext) -> None:
        """Read only explicit selections and preserve independent source failures."""
        require_owner(ctx, self.policy)
        if not self.sources.calendars and not self.sources.todos:
            ctx.inputs.unavailable[self.id] = (
                "Select your own calendar or to-do lists to include them."
            )
        for entity_id in self.sources.calendars:
            if not self.policy.allows(entity_id):
                continue
            try:
                await self._calendar(ctx, entity_id)
            except (HomeAssistantError, TimeoutError, NotImplementedError):
                ctx.inputs.unavailable[f"S11.{entity_id}"] = "Selected calendar could not be read."
            await asyncio.sleep(0)
        for entity_id in self.sources.todos:
            if self.policy.allows(entity_id):
                self._todo(ctx, entity_id)

    async def _calendar(self, ctx: PeriodContext, entity_id: str) -> None:
        component = self.hass.data.get(calendar.DATA_COMPONENT)
        entity = component.get_entity(entity_id) if component else None
        if not isinstance(entity, calendar.CalendarEntity):
            ctx.inputs.unavailable[f"S11.{entity_id}"] = "Selected calendar is unavailable."
            return
        cursor, count, ambiguous = ctx.period.start, 0, 0
        while cursor < ctx.period.end:
            stop = min(cursor + timedelta(days=7), ctx.period.end)
            async with asyncio.timeout(20):
                events = await entity.async_get_events(self.hass, cursor, stop)
            for event in events:
                start = event_start(event.start, ctx.period.timezone)
                if start is None:
                    ambiguous += 1
                elif cursor <= start < stop:
                    # Partition by starts, counting overlapping events only once.
                    count += 1
            cursor = stop
            await asyncio.sleep(0)
        if ambiguous:
            ctx.inputs.unavailable[f"S11.{entity_id}.dates"] = (
                "Events with naive start datetimes were omitted."
            )
        ctx.inputs.calendars[entity_id] = InventoryCount(
            entity_id,
            entity.name if isinstance(entity.name, str) and entity.name else entity_id,
            count,
            Coverage(
                ctx.period.start,
                ctx.period.end,
                None,
                "Events starting in the period returned by the selected calendar. Scheduled events "
                "do not prove attendance; deleted events "
                "or provider retention limits may be missing.",
            ),
        )
        ctx.inputs.capabilities.add(Capability.CALENDAR)

    def _todo(self, ctx: PeriodContext, entity_id: str) -> None:
        component = self.hass.data.get(todo.DATA_COMPONENT)
        entity = component.get_entity(entity_id) if component else None
        if not isinstance(entity, todo.TodoListEntity) or entity.todo_items is None:
            ctx.inputs.unavailable[f"S11.{entity_id}"] = "Selected to-do list is unavailable."
            return
        count, undated = 0, 0
        for item in entity.todo_items:
            if item.status != todo.TodoItemStatus.COMPLETED:
                continue
            if item.completed is None or item.completed.tzinfo is None:
                undated += 1
            elif ctx.period.start <= item.completed < ctx.period.end:
                count += 1
        if undated:
            ctx.inputs.unavailable[f"S11.{entity_id}.dates"] = (
                "Completed items without dated completion were omitted; "
                "due dates are never completion dates."
            )
        ctx.inputs.todos[entity_id] = InventoryCount(
            entity_id,
            entity.name if isinstance(entity.name, str) and entity.name else entity_id,
            count,
            Coverage(
                ctx.period.start,
                ctx.period.end,
                None,
                "Currently retained completed items with completion timestamps in the period. "
                "Deleted and undated completed items are not counted.",
            ),
        )
        ctx.inputs.capabilities.add(Capability.TODO)


class ManualShareProvider:
    """Only consenting participants' aggregate manual totals can enter a personal fact."""

    id = "S4.comparison"

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy,
        consent: frozenset[str],
        storage: RollupStorage | None = None,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Keep other users' identities out of the final input snapshot."""
        self.hass, self.policy, self.consent = hass, policy, consent
        self.storage = storage
        self.checkpoints = checkpoints

    async def collect(self, ctx: PeriodContext) -> None:
        """Probe actual participants, requiring every one to consent before publishing totals."""
        require_owner(ctx, self.policy)
        if ctx.user_id not in self.consent:
            ctx.inputs.unavailable[self.id] = "Manual-action comparison is off for your account."
            return
        policy = await async_source_policy(
            self.hass,
            "home",
            None,
            excluded_users=self.policy.excluded_users,
            excluded_entities=self.policy.patterns,
        )
        # Carry resolved area/entity exclusions from the requesting generation.
        from dataclasses import replace  # noqa: PLC0415

        policy = replace(policy, blocked=policy.blocked | self.policy.blocked)
        aggregate = PeriodContext(ctx.period, Inputs())
        if self.storage is not None:
            from .rollups import SavedActivityProvider  # noqa: PLC0415

            await SavedActivityProvider(
                self.hass, policy, self.storage, manual_only=True, checkpoints=self.checkpoints
            ).collect(aggregate)
        else:
            await ActivityProvider(
                self.hass, policy, manual_only=True, checkpoints=self.checkpoints
            ).collect(aggregate)
        counts = aggregate.inputs.user_action_counts
        if (
            not counts
            or not set(counts).issubset(self.consent)
            or "S4.attribution" in aggregate.inputs.unavailable
        ):
            ctx.inputs.unavailable[self.id] = (
                "Comparison needs attributable actions and consent from every participating user."
            )
            return
        ctx.inputs.manual_share = (counts.get(ctx.user_id or "", 0), sum(counts.values()))
        ctx.inputs.activity_coverage = (
            ctx.inputs.activity_coverage or aggregate.inputs.activity_coverage
        )
        ctx.inputs.capabilities.add(Capability.MANUAL_SHARE)
