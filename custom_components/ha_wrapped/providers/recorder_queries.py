"""Schema-53 SELECT-only aggregates; called exclusively on the recorder executor."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import datetime
from typing import Any

from homeassistant.components.recorder.db_schema import (
    EventData,
    Events,
    EventTypes,
    StateAttributes,
    States,
    StatesMeta,
)
from homeassistant.core import HomeAssistant
from sqlalchemy import JSON, Integer, Select, case, cast, func, or_, select, type_coerce, union_all
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Subquery

from custom_components.ha_wrapped.work import work_checkpoint

from .attribution import ContextNode, merge_node
from .gates import COVER_SECURED, LOCK_OPEN, LOCK_SECURED
from .query_budget import read_session

CONTEXT_BATCH = 400
ROW_BATCH = 512
INVALID = ("unknown", "unavailable", "")
EVENT_TYPES = ("automation_triggered", "script_started", "homeassistant_start")
# Only active equipment counts: idle, off, fan, drying and unknown actions are never selected.
HVAC_ACTIONS = ("heating", "cooling")


def attribution_condition() -> ColumnElement[bool]:
    """Keep parentless automation contexts distinct from physical device changes."""
    automation = (
        select(Events.event_id)
        .join(EventTypes, Events.event_type_id == EventTypes.event_type_id)
        .where(
            Events.context_id_bin == States.context_id_bin,
            EventTypes.event_type == "automation_triggered",
        )
        .correlate(States)
        .exists()
    )
    return or_(
        States.context_user_id_bin.is_not(None),
        States.context_parent_id_bin.is_not(None),
        automation,
    )


def event_statement(start: datetime, end: datetime, dialect: str) -> Select[Any]:
    """Count allowlisted event types without selecting JSON payloads or call_service."""
    data = (
        cast(EventData.shared_data, JSON)
        if dialect == "postgresql"
        else type_coerce(EventData.shared_data, JSON)
    )
    entity_id = data["entity_id"].as_string()
    return (
        select(
            EventTypes.event_type,
            entity_id.label("entity_id"),
            Events.context_user_id_bin,
            Events.context_id_bin,
            Events.context_parent_id_bin,
            func.count().label("runs"),
        )
        .join(EventTypes, Events.event_type_id == EventTypes.event_type_id)
        .outerjoin(EventData, Events.data_id == EventData.data_id)
        .where(
            Events.time_fired_ts >= start.timestamp(),
            Events.time_fired_ts < end.timestamp(),
            EventTypes.event_type.in_(EVENT_TYPES),
        )
        .group_by(
            EventTypes.event_type,
            entity_id,
            Events.context_user_id_bin,
            Events.context_id_bin,
            Events.context_parent_id_bin,
        )
    )


def changes_statement(start: datetime, end: datetime, offset_seconds: float = 0) -> Select[Any]:
    """Count real transitions, not attribute updates, restarts or initial readings."""
    old = aliased(States)
    # Device-originated rows share a null grouping key instead of one group per context.
    context = case(
        (
            attribution_condition(),
            States.context_id_bin,
        ),
        else_=None,
    )
    # Align buckets to local hours, including zones with half/quarter-hour offsets.
    hour = (
        cast(func.floor((States.last_updated_ts + offset_seconds) / 3600), Integer)
        - offset_seconds / 3600
    )
    opened = case((States.state == "on", 1), else_=0)
    cleaning = case(
        ((States.state == "cleaning") & old.state.in_(("docked", "idle", "off", "standby")), 1),
        else_=0,
    )
    unlocks = case(
        (
            StatesMeta.entity_id.like("lock.%")
            & States.state.in_(LOCK_OPEN)
            & old.state.in_(LOCK_SECURED),
            1,
        ),
        (
            StatesMeta.entity_id.like("cover.%")
            & (States.state == "open")
            & old.state.in_(COVER_SECURED),
            1,
        ),
        else_=0,
    )
    return (
        select(
            StatesMeta.entity_id,
            hour.label("hour"),
            context.label("context"),
            States.context_user_id_bin,
            States.context_parent_id_bin,
            func.count().label("changes"),
            func.sum(opened).label("opened"),
            func.sum(cleaning).label("cleaning_starts"),
            func.sum(unlocks).label("unlocks"),
            func.min(States.last_updated_ts).label("first"),
            func.max(States.last_updated_ts).label("last"),
        )
        .join(StatesMeta, States.metadata_id == StatesMeta.metadata_id)
        .join(old, States.old_state_id == old.state_id)
        .where(
            States.last_updated_ts >= start.timestamp(),
            States.last_updated_ts < end.timestamp(),
            States.state != old.state,
            States.state.not_in(INVALID),
            old.state.not_in(INVALID),
        )
        .group_by(
            StatesMeta.entity_id,
            hour,
            context,
            States.context_user_id_bin,
            States.context_parent_id_bin,
        )
    )


def state_intervals(
    start: datetime,
    end: datetime,
    entity_ids: list[str],
    *,
    media: bool = False,
    hvac: bool = False,
    dialect: str = "",
    baseline_start: datetime | None = None,
) -> Subquery:
    """Build bounded intervals; attribute modes select one allowlisted scalar, never titles.

    Media mode selects the source/app name; HVAC mode selects a climate entity's
    `hvac_action`, so a thermostat's mode (its state) never counts as running time.
    """
    attrs = (
        cast(StateAttributes.shared_attrs, JSON)
        if dialect == "postgresql"
        else type_coerce(StateAttributes.shared_attrs, JSON)
    )
    detail = (
        func.coalesce(attrs["app_name"].as_string(), attrs["source"].as_string())
        if media
        else attrs["hvac_action"].as_string()
        if hvac
        else States.state
    )
    previous_id = (
        select(States.state_id)
        .where(
            States.metadata_id == StatesMeta.metadata_id, States.last_updated_ts < start.timestamp()
        )
        .order_by(States.last_updated_ts.desc(), States.state_id.desc())
        .limit(1)
        .correlate(StatesMeta)
        .scalar_subquery()
    )
    prior = (
        select(
            StatesMeta.entity_id,
            States.state_id,
            States.state,
            States.last_updated_ts,
            detail.label("detail"),
        )
        .join(States, States.state_id == previous_id)
        .where(StatesMeta.entity_id.in_(entity_ids))
    )
    current = (
        select(
            StatesMeta.entity_id,
            States.state_id,
            States.state,
            States.last_updated_ts,
            detail.label("detail"),
        )
        .join(States, States.metadata_id == StatesMeta.metadata_id)
        .where(
            StatesMeta.entity_id.in_(entity_ids),
            States.last_updated_ts >= start.timestamp(),
            States.last_updated_ts < end.timestamp(),
        )
    )
    if media or hvac:
        prior = prior.outerjoin(
            StateAttributes, States.attributes_id == StateAttributes.attributes_id
        )
        current = current.outerjoin(
            StateAttributes, States.attributes_id == StateAttributes.attributes_id
        )
    if baseline_start is not None:
        prior = prior.where(States.last_updated_ts >= baseline_start.timestamp())
    points = union_all(prior, current).subquery()
    return select(
        points.c.entity_id,
        points.c.state,
        points.c.detail,
        case(
            (points.c.last_updated_ts < start.timestamp(), start.timestamp()),
            else_=points.c.last_updated_ts,
        ).label("start"),
        func.coalesce(
            func.lead(points.c.last_updated_ts).over(
                partition_by=points.c.entity_id,
                order_by=(points.c.last_updated_ts, points.c.state_id),
            ),
            end.timestamp(),
        ).label("end"),
    ).subquery()


def duration_statement(
    start: datetime,
    end: datetime,
    entity_ids: list[str],
    *,
    media: bool = False,
    hvac: bool = False,
    dialect: str = "",
    baseline_start: datetime | None = None,
) -> Select[Any]:
    """Integrate recorded state, playing-source or HVAC-action intervals with one boundary."""
    intervals = state_intervals(
        start,
        end,
        entity_ids,
        media=media,
        hvac=hvac,
        dialect=dialect,
        baseline_start=baseline_start,
    )
    statement = (
        select(
            intervals.c.entity_id,
            intervals.c.detail.label("state"),
            func.sum(intervals.c.end - intervals.c.start).label("seconds"),
        )
        .where(intervals.c.state.not_in(INVALID), intervals.c.end > intervals.c.start)
        .group_by(intervals.c.entity_id, intervals.c.detail)
    )
    if media:
        statement = statement.where(
            intervals.c.state == "playing",
            intervals.c.detail.is_not(None),
            intervals.c.detail != "",
        )
    if hvac:
        # A thermostat switched off can keep a stale action attribute; it is not running.
        statement = statement.where(
            intervals.c.state != "off", intervals.c.detail.in_(HVAC_ACTIONS)
        )
    return statement


def open_statement(
    start: datetime, end: datetime, entity_ids: list[str], baseline_start: datetime
) -> Select[Any]:
    """Select recorded "on" pieces inside one session span; the caller joins touching pieces."""
    intervals = state_intervals(start, end, entity_ids, baseline_start=baseline_start)
    return (
        select(intervals.c.entity_id, intervals.c.start, intervals.c.end)
        .where(intervals.c.state == "on", intervals.c.end > intervals.c.start)
        .order_by(intervals.c.entity_id, intervals.c.start)
    )


def context_nodes(hass: HomeAssistant, ids: set[str]) -> dict[str, ContextNode]:
    """Use indexed context lookups; never load event payloads or state attributes."""
    found: dict[str, ContextNode] = {}
    ordered = sorted(ids)
    with read_session(hass) as session:
        for offset in range(0, len(ordered), CONTEXT_BATCH):
            work_checkpoint()
            keys = [bytes.fromhex(key) for key in ordered[offset : offset + CONTEXT_BATCH]]
            states = (
                select(
                    States.context_id_bin, States.context_user_id_bin, States.context_parent_id_bin
                )
                .where(States.context_id_bin.in_(keys))
                .distinct()
            )
            for context, user, parent in session.execute(states):
                work_checkpoint()
                key = context.hex()
                found[key] = merge_node(
                    found.get(key),
                    ContextNode(
                        user.hex() if user else None,
                        parent.hex() if parent else None,
                    ),
                )
            events = (
                select(
                    Events.context_id_bin,
                    Events.context_user_id_bin,
                    Events.context_parent_id_bin,
                    EventTypes.event_type,
                )
                .join(EventTypes, Events.event_type_id == EventTypes.event_type_id)
                .where(Events.context_id_bin.in_(keys))
                .distinct()
            )
            work_checkpoint()
            for context, user, parent, event_type in session.execute(events):
                work_checkpoint()
                key = context.hex()
                found[key] = merge_node(
                    found.get(key),
                    ContextNode(
                        user.hex() if user else None,
                        parent.hex() if parent else None,
                        event_type == "automation_triggered",
                    ),
                )
    return found


def aggregate_rows(hass: HomeAssistant, statement: Select[Any]) -> Iterator[Sequence[Any]]:
    """Stream small aggregate partitions; callers reduce each before fetching more."""
    with read_session(hass) as session:
        work_checkpoint()
        for rows in session.execute(statement.execution_options(yield_per=ROW_BATCH)).partitions():
            work_checkpoint()
            yield rows
