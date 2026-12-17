"""S3/S4: bounded recorder aggregates, with conservative history-helper fallback."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta, tzinfo
from functools import partial

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.checkpoints import CheckpointSession
from custom_components.ha_wrapped.const import SUPPORTED_SCHEMA_VERSIONS
from custom_components.ha_wrapped.engine.types import (
    ActorActivity,
    Capability,
    Coverage,
    EntityActivity,
    PeriodContext,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.work import async_pace, async_recorder, work_checkpoint

from . import recorder_helpers as history
from .access import SourcePolicy
from .activity_checkpoints import collect as collect_activity
from .attribution import UNKNOWN, Attribution, ContextResolver
from .event_checkpoints import collect as collect_events
from .gates import OPENING_CLASSES, is_unlock
from .query_budget import read_session
from .recorder_helpers import logbook_events
from .recording import RecordingWindow, has_boundary, intersect, recording_windows

ENTITY_BATCH = 128
HELPER_BATCH = 32
HELPER_WINDOW = timedelta(minutes=30)
DURATION_DOMAINS = frozenset(
    {"light", "switch", "binary_sensor", "media_player", "person", "climate"}
)
# Climate durations come from the `hvac_action` attribute, reduced to these seconds keys.
ATTRIBUTE_DURATIONS = frozenset({"climate"})
INVALID = frozenset({"unknown", "unavailable", ""})
MAX_CONTEXTS = 4096
MAX_MEDIA_SOURCES = 128


def day_end(start: datetime, zone: tzinfo) -> datetime:
    """Next local midnight, including 23- and 25-hour days."""
    local = start.astimezone(zone)
    return (
        (local + timedelta(days=1))
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .astimezone(UTC)
    )


class ActivityProvider:
    """Reduce each day on the recorder executor, yielding between every query chunk."""

    id = "S3/S4"

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy | None = None,
        *,
        prefer_sql: bool = True,
        manual_only: bool = False,
        capture: bool = False,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Bind the generation policy; schema gating is checked again at collection."""
        self.hass = hass
        self.policy = policy or SourcePolicy()
        self.prefer_sql = prefer_sql
        self.manual_only = manual_only
        self.capture = capture
        self.checkpoints = checkpoints
        self.names: dict[str, str] = {}
        self.classes: dict[str, str] = {}
        self._runs: list[RecordingWindow] | None = None

    async def async_oldest(self) -> datetime | None:
        """Find the retained start through the same schema gate as collection."""
        recorder = get_instance(self.hass)
        if self.prefer_sql and recorder.schema_version in SUPPORTED_SCHEMA_VERSIONS:
            oldest, _newest, _ids = await async_recorder(self.hass, self._sql_metadata)
        else:
            oldest = recorder.states_manager.oldest_ts
        return dt_util.utc_from_timestamp(oldest) if oldest is not None else None

    async def collect(self, ctx: PeriodContext) -> None:
        """Never issue our SQL against an untested recorder schema."""
        if (ctx.scope, ctx.user_id) != (self.policy.scope, self.policy.user_id):
            raise PermissionDeniedError("other_user")
        recorder = get_instance(self.hass)
        registry = er.async_get(self.hass)
        self._prepare_names()
        self._prepare_rooms(ctx)
        use_sql = self.prefer_sql and recorder.schema_version in SUPPORTED_SCHEMA_VERSIONS
        if use_sql:
            oldest, newest, ids = await async_recorder(self.hass, self._sql_metadata)
        else:
            oldest, newest = recorder.states_manager.oldest_ts, dt_util.utcnow().timestamp()
            ids = sorted(set(registry.entities) | set(self.hass.states.async_entity_ids()))
            ctx.inputs.unavailable["S4.attribution"] = (
                "History helpers do not expose recorder context ancestry; personal action "
                "attribution is unavailable on the fallback path."
            )
            ctx.inputs.unavailable["S3.media"] = (
                "Attribute-free history fallback cannot reconstruct media source/app durations."
            )
            ctx.inputs.unavailable["S3.climate"] = (
                "Attribute-free history fallback cannot reconstruct heating or cooling time."
            )
        ids = sorted(entity_id for entity_id in ids if self.policy.allows(entity_id))
        if oldest is None or newest is None:
            ctx.inputs.unavailable[self.id] = "No retained recorder history."
            return
        start = max(ctx.period.start, dt_util.utc_from_timestamp(oldest))
        end = min(
            ctx.period.end,
            dt_util.utcnow(),
            dt_util.utc_from_timestamp(newest) + timedelta(microseconds=1),
        )
        if end <= start:
            ctx.inputs.unavailable[self.id] = "The requested period is outside retained history."
            return
        self._runs = await async_recorder(self.hass, recording_windows, self.hass, start, end)
        if self._runs is None:
            ctx.inputs.unavailable["S3.sessions"] = (
                "Recording-session bounds are unavailable for this schema; held-state "
                "durations may include downtime."
            )
        elif ctx.scope == "home" and not self.manual_only:
            ctx.inputs.uptime_seconds = sum(
                (span.end - span.start).total_seconds() for span in self._runs
            )
            ctx.inputs.uptime_coverage = Coverage(
                start,
                end,
                None,
                "Verified recording sessions only; crashed sessions and gaps are omitted. "
                "This is a lower bound on HA running time, not host uptime.",
            )
            ctx.inputs.uptime_sources = ("S3.sessions",)
            ctx.inputs.capabilities.add(Capability.SYSTEM_HISTORY)
        ctx.inputs.activity_coverage = Coverage(
            start,
            end,
            None,
            "Observed recorder bounds; gaps and downtime are not verified. Counts are not "
            "extrapolated to a full year."
            + (
                " Fallback covers current entity IDs; removed entities and context attribution "
                "may be unavailable."
                if not use_sql
                else ""
            ),
        )
        ctx.inputs.activity_sources = ("S3",) if use_sql else ("S3.history",)
        ctx.inputs.event_sources = ("S4",) if use_sql else ("S4.logbook",)
        event_cache = (
            self.checkpoints
            if use_sql and not self.capture and not self.manual_only and ctx.scope == "home"
            else None
        )
        if use_sql and not self.capture and self.checkpoints:
            await collect_activity(
                self.hass,
                ctx,
                start=start,
                end=end,
                policy=self.policy,
                checkpoints=self.checkpoints,
                database=[recorder.db_url, recorder.schema_version, str(recorder.dialect_name)],
                runs=self._runs,
                ids=ids,
                names=self.names,
                classes=self.classes,
                batch_size=ENTITY_BATCH,
                manual_only=self.manual_only,
                query=self._sql_changes,
            )
        else:
            await self._collect_range(ctx, ids, start, end, use_sql=use_sql)
        if event_cache:
            await collect_events(
                self.hass,
                ctx,
                start=start,
                end=end,
                policy=self.policy,
                checkpoints=event_cache,
                database=[recorder.db_url, recorder.schema_version, str(recorder.dialect_name)],
                query=self._sql_events,
            )
        if ctx.inputs.activity or ctx.inputs.events:
            ctx.inputs.capabilities.add(Capability.ACTIVITY)
        else:
            ctx.inputs.unavailable[self.id] = (
                "No eligible changes, durations or events in this period."
            )

    async def _collect_range(
        self,
        ctx: PeriodContext,
        ids: list[str],
        start: datetime,
        end: datetime,
        *,
        use_sql: bool,
    ) -> None:
        cursor = start
        while cursor < end:
            stop = min(day_end(cursor, ctx.period.zone), end)
            await self._collect_day(ctx, ids, cursor, stop, use_sql=use_sql)
            await asyncio.sleep(0)
            cursor = stop

    async def _collect_day(
        self,
        ctx: PeriodContext,
        ids: list[str],
        start: datetime,
        end: datetime,
        *,
        use_sql: bool,
        events: bool = True,
    ) -> None:
        if not use_sql:
            await self._collect_helpers(ctx, ids, start, end)
            return
        for offset in range(0, len(ids), ENTITY_BATCH):
            await async_recorder(
                self.hass, self._sql_changes, ctx, ids[offset : offset + ENTITY_BATCH], start, end
            )
            await async_pace()
        if events and self.policy.scope == "home" and not self.manual_only:
            await async_recorder(self.hass, self._sql_events, ctx, start, end)

    def _entity(self, ctx: PeriodContext, entity_id: str) -> EntityActivity:
        return ctx.inputs.activity.setdefault(
            entity_id,
            EntityActivity(
                entity_id,
                self.names.get(entity_id, entity_id),
                device_class=self.classes.get(entity_id, ""),
            ),
        )

    def _prepare_rooms(self, ctx: PeriodContext) -> None:
        devices, areas = dr.async_get(self.hass), ar.async_get(self.hass)
        for entity in er.async_get(self.hass).entities.values():
            device = devices.async_get(entity.device_id) if entity.device_id else None
            area_id = entity.area_id or (device.area_id if device else None)
            area = areas.async_get_area(area_id) if area_id else None
            if area and self.policy.allows(entity.entity_id):
                ctx.inputs.rooms[entity.entity_id] = area.name

    def _prepare_names(self) -> None:
        if self.manual_only:
            return
        registry = er.async_get(self.hass)
        self.names = {
            entity.entity_id: entity.name or entity.original_name or entity.entity_id
            for entity in registry.entities.values()
        }
        self.classes = {
            entity.entity_id: str(entity.device_class or entity.original_device_class or "")
            for entity in registry.entities.values()
        }
        for state in self.hass.states.async_all():
            self.classes.setdefault(state.entity_id, str(state.attributes.get("device_class", "")))

    def _sql_metadata(self) -> tuple[float | None, float | None, list[str]]:
        from homeassistant.components.recorder.db_schema import Events, States, StatesMeta  # noqa: PLC0415
        from sqlalchemy import select  # noqa: PLC0415

        with read_session(self.hass) as session:
            oldest, newest = session.execute(
                select(
                    select(States.last_updated_ts)
                    .where(States.last_updated_ts.is_not(None))
                    .order_by(States.last_updated_ts)
                    .limit(1)
                    .scalar_subquery(),
                    select(States.last_updated_ts)
                    .where(States.last_updated_ts.is_not(None))
                    .order_by(States.last_updated_ts.desc())
                    .limit(1)
                    .scalar_subquery(),
                )
            ).one()
            work_checkpoint()
            event_first, event_last = session.execute(
                select(
                    select(Events.time_fired_ts)
                    .where(Events.time_fired_ts.is_not(None))
                    .order_by(Events.time_fired_ts)
                    .limit(1)
                    .scalar_subquery(),
                    select(Events.time_fired_ts)
                    .where(Events.time_fired_ts.is_not(None))
                    .order_by(Events.time_fired_ts.desc())
                    .limit(1)
                    .scalar_subquery(),
                )
            ).one()
            earliest = [value for value in (oldest, event_first) if value is not None]
            latest = [value for value in (newest, event_last) if value is not None]
            oldest, newest = min(earliest, default=None), max(latest, default=None)
            work_checkpoint()
            ids = [
                entity_id
                for entity_id in session.scalars(select(StatesMeta.entity_id))
                if entity_id
            ]
        return oldest, newest, ids

    def _sql_changes(
        self, ctx: PeriodContext, ids: list[str], start: datetime, end: datetime
    ) -> None:
        from homeassistant.components.recorder.db_schema import States, StatesMeta  # noqa: PLC0415
        from sqlalchemy import or_, select  # noqa: PLC0415

        from .recorder_queries import (  # noqa: PLC0415
            aggregate_rows,
            attribution_condition,
            changes_statement,
            context_nodes,
        )

        with read_session(self.hass) as session:
            contexts = list(
                session.scalars(
                    select(States.context_id_bin)
                    .join(StatesMeta)
                    .where(
                        StatesMeta.entity_id.in_(ids),
                        States.last_updated_ts >= start.timestamp(),
                        States.last_updated_ts < end.timestamp(),
                        States.context_id_bin.is_not(None),
                        attribution_condition(),
                    )
                    .distinct()
                    .limit(MAX_CONTEXTS + 1)
                )
            )
        if len(contexts) > MAX_CONTEXTS and end - start > timedelta(seconds=1):
            middle = start + (end - start) / 2
            self._sql_changes(ctx, ids, start, middle)
            self._sql_changes(ctx, ids, middle, end)
            return
        resolver = ContextResolver(partial(context_nodes, self.hass))
        resolver.prime(context.hex() for context in contexts[:MAX_CONTEXTS] if context)
        if len(contexts) > MAX_CONTEXTS:
            ctx.inputs.unavailable["S4.attribution"] = (
                "More than 4096 attributed contexts within one second; "
                "excess contexts remain unknown."
            )
        offset = start.astimezone(ctx.period.zone).utcoffset()
        statement = changes_statement(
            start, end, offset.total_seconds() % 3600 if offset else 0
        ).where(StatesMeta.entity_id.in_(ids))
        if self.policy.scope == "user":
            statement = statement.where(
                or_(
                    States.context_user_id_bin == bytes.fromhex(self.policy.user_id or ""),
                    States.context_parent_id_bin.is_not(None),
                )
            )
        elif self.manual_only:
            statement = statement.where(
                or_(
                    States.context_user_id_bin.is_not(None),
                    States.context_parent_id_bin.is_not(None),
                )
            )
        for rows in aggregate_rows(self.hass, statement):
            for row in rows:
                work_checkpoint()
                attribution = (
                    UNKNOWN
                    if row.context and row.context.hex() not in resolver.nodes
                    else resolver.resolve(
                        row.context.hex() if row.context else None,
                        row.context_user_id_bin.hex() if row.context_user_id_bin else None,
                        row.context_parent_id_bin.hex() if row.context_parent_id_bin else None,
                    )
                )
                self._check_manual_actor(ctx, attribution)
                if not self.policy.permits_cause(attribution.user_id):
                    continue
                if self.manual_only and attribution.cause != "user":
                    continue
                if attribution == UNKNOWN and self.policy.has_user_exclusions:
                    ctx.inputs.unavailable["S3.privacy"] = (
                        "Changes with unresolved actors are omitted while user exclusions apply."
                    )
                    continue
                # MariaDB returns SUM(integer CASE) as Decimal; keep all facts/storage JSON-safe.
                changes, opened = int(row.changes), int(row.opened)
                cleaning, unlocks = int(row.cleaning_starts), int(row.unlocks)
                first, last = float(row.first), float(row.last)
                local = dt_util.utc_from_timestamp(float(row.hour) * 3600).astimezone(
                    ctx.period.zone
                )
                self._entity(ctx, row.entity_id).add(
                    attribution.cause, changes, local.hour, local.date().isoformat(), opened
                )
                self._entity(ctx, row.entity_id).cleaning_starts += cleaning
                self._entity(ctx, row.entity_id).unlocks += unlocks
                self._record_actor(
                    ctx,
                    attribution.user_id,
                    changes,
                    day=local.date().isoformat(),
                    first_at=first,
                    last_at=last,
                )
                self._capture_change(
                    ctx,
                    row.entity_id,
                    attribution,
                    hour=local.hour,
                    count=changes,
                    opened=opened,
                    first=first,
                    last=last,
                    cleaning_starts=cleaning,
                    unlocks=unlocks,
                )
        self._sql_durations(ctx, ids, start, end)

    def _sql_durations(
        self, ctx: PeriodContext, ids: list[str], start: datetime, end: datetime
    ) -> None:
        from .recorder_queries import aggregate_rows, duration_statement  # noqa: PLC0415

        # Personal duration sources require proven ownership. Ordinary entities supply actions only.
        duration_ids = [
            entity_id
            for entity_id in ids
            if not self.manual_only
            and entity_id.partition(".")[0] in DURATION_DOMAINS
            and (
                self.policy.scope == "home"
                or self.policy.owners.get(entity_id) == self.policy.user_id
            )
        ]
        media_ids = [
            entity_id for entity_id in duration_ids if entity_id.startswith("media_player.")
        ]
        climate_ids = [entity_id for entity_id in duration_ids if entity_id.startswith("climate.")]
        state_ids = [
            entity_id
            for entity_id in duration_ids
            if entity_id.partition(".")[0] not in ATTRIBUTE_DURATIONS
        ]
        open_ids = [entity_id for entity_id in duration_ids if self._opening(entity_id)]
        for span in intersect(self._runs, start, end):
            if open_ids and self._runs is not None and self.policy.scope == "home":
                self._sql_open(ctx, open_ids, span)
            if state_ids:
                for rows in aggregate_rows(
                    self.hass,
                    duration_statement(
                        span.start, span.end, state_ids, baseline_start=span.session_start
                    ),
                ):
                    for entity_id, state, seconds in rows:
                        item = self._entity(ctx, entity_id)
                        item.seconds[state] = item.seconds.get(state, 0.0) + float(seconds)
            if media_ids:
                self._sql_media(ctx, media_ids, span)
            if climate_ids:
                self._sql_climate(ctx, climate_ids, span)

    def _sql_climate(self, ctx: PeriodContext, ids: list[str], span: RecordingWindow) -> None:
        """Reduce `hvac_action` to heating and cooling seconds; other actions never count."""
        from .recorder_queries import aggregate_rows, duration_statement  # noqa: PLC0415

        for rows in aggregate_rows(
            self.hass,
            duration_statement(
                span.start,
                span.end,
                ids,
                hvac=True,
                dialect=str(get_instance(self.hass).dialect_name),
                baseline_start=span.session_start,
            ),
        ):
            for entity_id, action, seconds in rows:
                item = self._entity(ctx, entity_id)
                item.seconds[action] = item.seconds.get(action, 0.0) + float(seconds)

    def _opening(self, entity_id: str) -> bool:
        return (
            entity_id.startswith("binary_sensor.")
            and self.classes.get(entity_id, "") in OPENING_CLASSES
        )

    def _sql_open(self, ctx: PeriodContext, ids: list[str], span: RecordingWindow) -> None:
        from .recorder_queries import aggregate_rows, open_statement  # noqa: PLC0415

        runs: dict[str, list[tuple[float, float]]] = {}
        for rows in aggregate_rows(
            self.hass, open_statement(span.start, span.end, ids, span.session_start)
        ):
            for entity_id, start, end in rows:
                runs.setdefault(entity_id, []).append((float(start), float(end)))
        for entity_id, pieces in runs.items():
            self._entity(ctx, entity_id).add_open_runs(pieces)

    def _sql_media(self, ctx: PeriodContext, ids: list[str], span: RecordingWindow) -> None:
        from .recorder_queries import aggregate_rows, duration_statement  # noqa: PLC0415

        dialect = str(get_instance(self.hass).dialect_name)
        for rows in aggregate_rows(
            self.hass,
            duration_statement(
                span.start,
                span.end,
                ids,
                media=True,
                dialect=dialect,
                baseline_start=span.session_start,
            ),
        ):
            for entity_id, label, seconds in rows:
                item = self._entity(ctx, entity_id)
                if not isinstance(label, str) or item.media_incomplete:
                    continue
                name = " ".join(label.split())[:80]
                if not name or any(part in name.lower() for part in ("://", "token=", "password=")):
                    continue
                if name not in item.media_sources and len(item.media_sources) >= MAX_MEDIA_SOURCES:
                    item.media_incomplete = True
                    item.media_sources.clear()
                    ctx.inputs.unavailable["S3.media"] = (
                        "Source/app labels exceeded the bounded breakdown; this player is omitted."
                    )
                    continue
                item.media_sources[name] = item.media_sources.get(name, 0.0) + float(seconds)

    def _check_manual_actor(self, ctx: PeriodContext, attribution: Attribution) -> None:
        if (self.manual_only or self.capture) and attribution == UNKNOWN:
            ctx.inputs.unavailable["S4.attribution"] = "Some manual actors could not be resolved."

    def _capture_change(
        self,
        ctx: PeriodContext,
        entity_id: str,
        attribution: Attribution,
        *,
        hour: int,
        count: int,
        opened: int,
        first: float,
        last: float,
        cleaning_starts: int = 0,
        unlocks: int = 0,
    ) -> None:
        if self.capture:
            bucket = ctx.inputs.rollup_changes.setdefault(
                (entity_id, attribution.cause, attribution.user_id), ActorActivity()
            )
            bucket.add(
                hour,
                count,
                opened,
                first,
                last,
                cleaning_starts=cleaning_starts,
                unlocks=unlocks,
            )

    def _capture_event(
        self,
        ctx: PeriodContext,
        event_type: str,
        entity_id: str,
        *,
        direct_user: str | None,
        attribution: Attribution,
        count: int,
        day: str,
    ) -> None:
        days = ctx.inputs.event_days.setdefault(event_type, {}).setdefault(entity_id, {})
        days[day] = days.get(day, 0) + count
        if self.capture:
            key = (event_type, entity_id, direct_user, attribution.user_id, attribution.cause)
            ctx.inputs.rollup_events[key] = ctx.inputs.rollup_events.get(key, 0) + count

    def _record_actor(
        self,
        ctx: PeriodContext,
        user_id: str | None,
        count: int,
        *,
        day: str,
        first_at: float,
        last_at: float,
    ) -> None:
        if user_id:
            ctx.inputs.user_action_counts[user_id] = (
                ctx.inputs.user_action_counts.get(user_id, 0) + count
            )
        if ctx.scope == "user":
            first, last = ctx.inputs.action_days.get(day, (first_at, last_at))
            ctx.inputs.action_days[day] = (min(first, first_at), max(last, last_at))

    def _sql_events(self, ctx: PeriodContext, start: datetime, end: datetime) -> None:
        from homeassistant.components.recorder.db_schema import Events, EventTypes  # noqa: PLC0415
        from sqlalchemy import select  # noqa: PLC0415

        from .recorder_queries import EVENT_TYPES, aggregate_rows, context_nodes, event_statement  # noqa: PLC0415

        with read_session(self.hass) as session:
            contexts = list(
                session.scalars(
                    select(Events.context_id_bin)
                    .join(EventTypes)
                    .where(
                        Events.time_fired_ts >= start.timestamp(),
                        Events.time_fired_ts < end.timestamp(),
                        EventTypes.event_type.in_(EVENT_TYPES),
                        Events.context_id_bin.is_not(None),
                    )
                    .distinct()
                    .limit(MAX_CONTEXTS + 1)
                )
            )
        if len(contexts) > MAX_CONTEXTS and end - start > timedelta(seconds=1):
            middle = start + (end - start) / 2
            self._sql_events(ctx, start, middle)
            self._sql_events(ctx, middle, end)
            return
        resolver = ContextResolver(partial(context_nodes, self.hass))
        resolver.prime(context.hex() for context in contexts[:MAX_CONTEXTS] if context)

        dialect = get_instance(self.hass).dialect_name
        for rows in aggregate_rows(self.hass, event_statement(start, end, str(dialect))):
            for event_type, event_entity_id, user, context, parent, count in rows:
                if not self.policy.permits_cause(user.hex() if user else None):
                    continue
                attribution = (
                    UNKNOWN
                    if context and context.hex() not in resolver.nodes
                    else resolver.resolve(
                        context.hex() if context else None,
                        user.hex() if user else None,
                        parent.hex() if parent else None,
                    )
                )
                if not self.policy.permits_cause(attribution.user_id):
                    continue
                if attribution == UNKNOWN and self.policy.has_user_exclusions:
                    ctx.inputs.unavailable["S4.privacy"] = (
                        "Events with unresolved actors are omitted while user exclusions apply."
                    )
                    continue
                entity_id = (
                    "homeassistant" if event_type == "homeassistant_start" else event_entity_id
                )
                if not isinstance(entity_id, str) or (
                    entity_id != "homeassistant" and not self.policy.allows(entity_id)
                ):
                    continue
                counts = ctx.inputs.events.setdefault(event_type, {})
                counts[entity_id] = counts.get(entity_id, 0) + int(count)
                self._capture_event(
                    ctx,
                    event_type,
                    entity_id,
                    direct_user=user.hex() if user else None,
                    attribution=attribution,
                    count=int(count),
                    day=start.astimezone(ctx.period.zone).date().isoformat(),
                )

    async def _collect_helpers(
        self, ctx: PeriodContext, ids: list[str], start: datetime, end: datetime
    ) -> None:
        cursor = start
        while cursor < end:
            stop = min(cursor + HELPER_WINDOW, end)
            for span in intersect(self._runs, cursor, stop):
                for offset in range(0, len(ids), HELPER_BATCH):
                    await async_recorder(
                        self.hass,
                        self._history,
                        ctx,
                        ids[offset : offset + HELPER_BATCH],
                        span.start,
                        span.end,
                        span.session_start,
                    )
                    await async_pace()
            if self.policy.scope == "home":
                await async_recorder(self.hass, self._logbook, ctx, cursor, stop)
            await async_pace()
            cursor = stop

    def _history(
        self,
        ctx: PeriodContext,
        ids: list[str],
        start: datetime,
        end: datetime,
        session_start: datetime | None = None,
    ) -> None:
        values = history.get_significant_states(
            self.hass,
            start - timedelta(microseconds=1),
            end,
            ids,
            include_start_time_state=True,
            significant_changes_only=False,
            minimal_response=False,
            no_attributes=True,
        )
        for entity_id, states in values.items():
            boundary = session_start is None or has_boundary(
                self.hass, entity_id, start, session_start
            )
            previous: State | None = None
            for value in states:
                work_checkpoint()
                if not isinstance(value, State):
                    continue
                if not boundary and value.last_updated < start:
                    continue
                if (
                    previous is not None
                    and value.state != previous.state
                    and value.state not in INVALID
                    and previous.state not in INVALID
                    and start <= value.last_updated < end
                    and self.policy.scope == "home"
                    and not self.policy.has_user_exclusions
                ):
                    local = value.last_updated.astimezone(ctx.period.zone)
                    self._entity(ctx, entity_id).add(
                        "unknown", 1, local.hour, local.date().isoformat(), int(value.state == "on")
                    )
                    cleaning = int(
                        value.state == "cleaning"
                        and previous.state in {"docked", "idle", "off", "standby"}
                    )
                    self._entity(ctx, entity_id).cleaning_starts += cleaning
                    unlocks = int(is_unlock(entity_id, previous.state, value.state))
                    self._entity(ctx, entity_id).unlocks += unlocks
                    self._capture_change(
                        ctx,
                        entity_id,
                        UNKNOWN,
                        hour=local.hour,
                        count=1,
                        opened=int(value.state == "on"),
                        first=value.last_updated.timestamp(),
                        last=value.last_updated.timestamp(),
                        cleaning_starts=cleaning,
                        unlocks=unlocks,
                    )
                if self.policy.has_user_exclusions:
                    ctx.inputs.unavailable["S3.privacy"] = (
                        "Fallback state counts cannot enforce user attribution exclusions "
                        "and are omitted."
                    )
                if previous is not None:
                    self._duration(
                        ctx,
                        previous,
                        max(start, previous.last_updated),
                        min(value.last_updated, end),
                    )
                previous = value
            if previous is not None:
                self._duration(ctx, previous, max(start, previous.last_updated), end)

    def _duration(self, ctx: PeriodContext, state: State, start: datetime, end: datetime) -> None:
        if (
            end <= start
            or state.state in INVALID
            or state.entity_id.partition(".")[0] not in DURATION_DOMAINS
            # The fallback reads no attributes, and a climate state is its mode, not its action.
            or state.entity_id.partition(".")[0] in ATTRIBUTE_DURATIONS
            or (
                self.policy.scope == "user"
                and self.policy.owners.get(state.entity_id) != self.policy.user_id
            )
        ):
            return
        item = self._entity(ctx, state.entity_id)
        item.seconds[state.state] = (
            item.seconds.get(state.state, 0.0) + (end - start).total_seconds()
        )
        # Only verified sessions bound an open run; without them a gap could look like "open".
        if (
            state.state == "on"
            and self._runs is not None
            and self.policy.scope == "home"
            and self._opening(state.entity_id)
        ):
            item.add_open_runs([(start.timestamp(), end.timestamp())])

    def _logbook(self, ctx: PeriodContext, start: datetime, end: datetime) -> None:
        if "logbook" not in self.hass.config.components:
            ctx.inputs.unavailable["S4.logbook"] = (
                "Logbook is not loaded; fallback event counts are unavailable."
            )
            return
        records = logbook_events(self.hass, start - timedelta(microseconds=1), end)
        for record in records:
            entity_id = record.get("entity_id")
            domain = record.get("domain")
            when = record.get("when")
            if (
                domain == "script"
                and self.policy.has_user_exclusions
                and not record.get("context_user_id")
            ):
                ctx.inputs.unavailable["S4.privacy"] = (
                    "Script events without a proven user are omitted while user exclusions apply."
                )
                continue
            if (
                domain not in {"automation", "script"}
                or "state" in record
                or not isinstance(when, (int, float))
                or not start.timestamp() <= when < end.timestamp()
                or not isinstance(entity_id, str)
                or not self.policy.allows(entity_id)
                or not self.policy.permits_cause(record.get("context_user_id"))
            ):
                continue
            event_type = "automation_triggered" if domain == "automation" else "script_started"
            counts = ctx.inputs.events.setdefault(event_type, {})
            counts[entity_id] = counts.get(entity_id, 0) + 1
            user = record.get("context_user_id")
            self._capture_event(
                ctx,
                event_type,
                entity_id,
                direct_user=user,
                attribution=Attribution("automation")
                if domain == "automation"
                else Attribution("user", user)
                if user
                else UNKNOWN,
                count=1,
                day=dt_util.utc_from_timestamp(when).astimezone(ctx.period.zone).date().isoformat(),
            )
