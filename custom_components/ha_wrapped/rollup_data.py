"""Daily aggregate encoding and policy-filtered reduction, without raw history payloads."""

from __future__ import annotations

from datetime import datetime, tzinfo
from typing import Any

from homeassistant.util import dt as dt_util

from .engine.types import Capability, Coverage, EntityActivity, Inputs, PeriodContext, Presence
from .household_data import encode_household, purge_household
from .providers.access import SourcePolicy
from .providers.gates import OPENING_CLASSES
from .providers.presence_checkpoints import MIN_TURNAROUND, encode_door

LEGACY_CHANGE_FIELDS = 6
CLEANING_FIELD = 6
UNLOCK_FIELD = 7


def encode(ctx: PeriodContext, policy: SourcePolicy) -> dict[str, Any]:
    """Keep actor buckets separable so later exclusions do not destroy unrelated counts."""
    entities: dict[str, dict[str, Any]] = {
        entity_id: {
            "owner": policy.owners.get(entity_id),
            "private": entity_id in policy.owners,
            "class": item.device_class,
            "seconds": dict(item.seconds),
            "changes": [],
            "media_sources": dict(item.media_sources),
            "media_incomplete": item.media_incomplete,
            "open_runs": [list(run) for run in item.open_runs],
        }
        for entity_id, item in ctx.inputs.activity.items()
    }
    for (entity_id, cause, user_id), bucket in ctx.inputs.rollup_changes.items():
        entities[entity_id]["changes"].append(
            [
                cause,
                user_id,
                {str(hour): count for hour, count in bucket.hours.items()},
                bucket.opened,
                bucket.first,
                bucket.last,
                bucket.cleaning_starts,
                bucket.unlocks,
            ]
        )
    return {
        "timezone": ctx.period.timezone,
        "period": ctx.period.as_dict(),
        "coverage": ctx.inputs.activity_coverage.as_dict()
        if ctx.inputs.activity_coverage
        else None,
        "sources": list(ctx.inputs.activity_sources),
        "event_sources": list(ctx.inputs.event_sources),
        "session_bounds": True,
        "household": encode_household(ctx.inputs.household),
        "uptime_seconds": ctx.inputs.uptime_seconds,
        "uptime_coverage": ctx.inputs.uptime_coverage.as_dict()
        if ctx.inputs.uptime_coverage
        else None,
        "entities": entities,
        "events": [[*key, count] for key, count in ctx.inputs.rollup_events.items()],
        "unavailable": dict(ctx.inputs.unavailable),
        "presence": {},
        "phone": {},
    }


def encode_presence(data: Presence) -> dict[str, Any]:
    """Store known intervals' reductions, including enough boundary data to join trips."""
    return {
        "entity_id": data.entity_id,
        "entity_ids": sorted(data.entity_ids or {data.entity_id}),
        "recording_verified": data.recording_verified,
        "seconds": dict(data.seconds),
        "home_days": sorted(data.home_days),
        "away_days": sorted(data.away_days),
        "longest_away": data.longest_away,
        "away_stretch": data.away_stretch,
        "away_prefix": data.away_prefix,
        "prefix_open": data.prefix_open,
        "observed_until": data.observed_until.isoformat() if data.observed_until else None,
        "coverage": data.coverage.as_dict() if data.coverage else None,
        "door": encode_door(data),
    }


def coverage(value: dict[str, Any] | None) -> Coverage | None:
    """Restore truthful source bounds; a daily file does not imply complete recording."""
    if value is None:
        return None
    return Coverage(
        dt_util.parse_datetime(value["start"]) if value["start"] else None,
        dt_util.parse_datetime(value["end"]) if value["end"] else None,
        None,
        value["note"],
    )


def combine_coverage(left: Coverage | None, right: Coverage | None) -> Coverage | None:
    """Combine observed bounds without filling holes or declaring percentage completeness."""
    if left is None:
        return right
    if right is None:
        return left
    starts = [value for value in (left.start, right.start) if value is not None]
    ends = [value for value in (left.end, right.end) if value is not None]
    return Coverage(
        min(starts, default=None),
        max(ends, default=None),
        None,
        "Saved daily reductions and retained observations; gaps, downtime and partial "
        "retention are not verified. Counts and held-state durations are not extrapolated.",
    )


def allows_entity(entity_id: str, item: dict[str, Any], policy: SourcePolicy) -> bool:
    """Check current access and captured private ownership, even after an entity is removed."""
    owner = item.get("owner")
    return policy.allows(entity_id) and (
        not item.get("private")
        or (
            bool(owner)
            and owner not in policy.excluded_users
            and (policy.scope == "home" or owner == policy.user_id)
        )
    )


def _merge_counts(target: dict[Any, Any], source: dict[Any, Any]) -> None:
    for key, value in source.items():
        target[key] = target.get(key, 0) + value


def _privacy_omission(inputs: Inputs) -> None:
    inputs.unavailable["S12.privacy"] = (
        "Some saved source or actor aggregates were omitted by the current privacy policy."
    )


def merge_activity(target: Inputs, source: Inputs) -> None:
    """Add disjoint days or raw gaps; callers decide which source owns every interval."""
    for entity_id, item in source.activity.items():
        aggregate = target.activity.setdefault(entity_id, EntityActivity(entity_id, item.name))
        aggregate.device_class = item.device_class or aggregate.device_class
        aggregate.changes += item.changes
        aggregate.opened += item.opened
        aggregate.cleaning_starts += item.cleaning_starts
        aggregate.cleaning_complete &= item.cleaning_complete
        aggregate.unlocks += item.unlocks
        aggregate.unlocks_complete &= item.unlocks_complete
        aggregate.add_open_runs(item.open_runs)
        aggregate.media_incomplete |= item.media_incomplete
        for key in ("causes", "hours", "days", "seconds"):
            _merge_counts(getattr(aggregate, key), getattr(item, key))
        if not aggregate.media_incomplete:
            _merge_counts(aggregate.media_sources, item.media_sources)
        else:
            aggregate.media_sources.clear()
    for event_type, counts in source.events.items():
        _merge_counts(target.events.setdefault(event_type, {}), counts)
    for event_type, entities in source.event_days.items():
        for entity_id, days in entities.items():
            _merge_counts(
                target.event_days.setdefault(event_type, {}).setdefault(entity_id, {}), days
            )
    for day, (first, last) in source.action_days.items():
        old_first, old_last = target.action_days.get(day, (first, last))
        target.action_days[day] = (min(first, old_first), max(last, old_last))
    _merge_counts(target.user_action_counts, source.user_action_counts)
    target.rooms.update(source.rooms)
    target.unavailable.update(source.unavailable)
    target.capabilities.update(source.capabilities)
    target.activity_coverage = combine_coverage(target.activity_coverage, source.activity_coverage)
    target.activity_sources = tuple(
        sorted(set(target.activity_sources) | set(source.activity_sources))
    )
    target.event_sources = tuple(sorted(set(target.event_sources) | set(source.event_sources)))
    target.uptime_seconds += source.uptime_seconds
    target.uptime_coverage = combine_coverage(target.uptime_coverage, source.uptime_coverage)
    target.uptime_sources = tuple(sorted(set(target.uptime_sources) | set(source.uptime_sources)))


def reduce_activity(
    ctx: PeriodContext,
    data: dict[str, Any],
    policy: SourcePolicy,
    names: dict[str, str],
    *,
    manual_only: bool = False,
) -> None:
    """Filter stored actors and source ownership before any aggregate reaches insight inputs."""
    inputs = Inputs()
    day = (
        datetime.fromisoformat(data["period"]["start"])
        .astimezone(ctx.period.zone)
        .date()
        .isoformat()
    )
    for entity_id, record in data["entities"].items():
        if not allows_entity(entity_id, record, policy):
            _privacy_omission(inputs)
            continue
        item = EntityActivity(
            entity_id, names.get(entity_id, entity_id), device_class=record["class"]
        )
        for row in record["changes"]:
            cause, user_id, hours, opened, first, last = row[:LEGACY_CHANGE_FIELDS]
            if manual_only and cause == "unknown":
                inputs.unavailable["S4.attribution"] = (
                    "Some saved manual actors could not be resolved."
                )
            if not policy.permits_cause(user_id) or (
                cause == "unknown" and policy.has_user_exclusions
            ):
                _privacy_omission(inputs)
                continue
            if manual_only and cause != "user":
                continue
            item.changes += sum(hours.values())
            item.opened += opened
            item.cleaning_starts += row[CLEANING_FIELD] if len(row) > CLEANING_FIELD else 0
            item.cleaning_complete &= len(row) > CLEANING_FIELD
            # Days saved before the unlock counter cannot prove that nothing was unlocked.
            item.unlocks += row[UNLOCK_FIELD] if len(row) > UNLOCK_FIELD else 0
            item.unlocks_complete &= len(row) > UNLOCK_FIELD
            item.causes[cause] = item.causes.get(cause, 0) + sum(hours.values())
            _merge_counts(item.hours, {int(hour): count for hour, count in hours.items()})
            item.days[day] = item.days.get(day, 0) + sum(hours.values())
            if user_id:
                inputs.user_action_counts[user_id] = inputs.user_action_counts.get(
                    user_id, 0
                ) + sum(hours.values())
            if ctx.scope == "user":
                old_first, old_last = inputs.action_days.get(day, (first, last))
                inputs.action_days[day] = (min(old_first, first), max(old_last, last))
        if (
            data.get("session_bounds")
            and not manual_only
            and (ctx.scope == "home" or record.get("owner") == ctx.user_id)
        ):
            item.seconds = dict(record["seconds"])
            item.media_sources = dict(record.get("media_sources", {}))
            item.media_incomplete = record.get(
                "media_incomplete",
                entity_id.startswith("media_player.") and "media_sources" not in record,
            )
            _reduce_open_runs(ctx, inputs, item, record)
        if item.changes or item.seconds:
            inputs.activity[entity_id] = item
    if ctx.scope == "home" and not manual_only:
        _reduce_events(inputs, data, policy, ctx.period.zone)
        _reduce_uptime(inputs, data)
    inputs.activity_coverage = coverage(data["coverage"])
    inputs.activity_sources = ("S12",)
    inputs.event_sources = ("S12",) if ctx.scope == "home" else ()
    inputs.unavailable.update(data["unavailable"])
    _check_saved_sessions(inputs, data)
    if inputs.activity or inputs.events:
        inputs.capabilities.add(Capability.ACTIVITY)
    merge_activity(ctx.inputs, inputs)


def _reduce_open_runs(
    ctx: PeriodContext, inputs: Inputs, item: EntityActivity, record: dict[str, Any]
) -> None:
    if ctx.scope != "home":
        return
    if "open_runs" in record:
        item.add_open_runs((float(start), float(end)) for start, end in record["open_runs"])
    elif (
        item.entity_id.startswith("binary_sensor.")
        and item.device_class in OPENING_CLASSES
        and item.seconds.get("on")
    ):
        inputs.unavailable["S12.open_runs"] = (
            "Days saved before open intervals were kept cannot show how long a door stayed open."
        )


def _reduce_uptime(inputs: Inputs, data: dict[str, Any]) -> None:
    inputs.uptime_seconds = data.get("uptime_seconds", 0)
    inputs.uptime_coverage = coverage(data.get("uptime_coverage"))
    if inputs.uptime_coverage is not None:
        inputs.uptime_sources = ("S12",)
        inputs.capabilities.add(Capability.SYSTEM_HISTORY)


def _check_saved_sessions(inputs: Inputs, data: dict[str, Any]) -> None:
    if not data.get("session_bounds"):
        inputs.unavailable["S12.sessions"] = (
            "Older saved activity lacks recording-session bounds; only its change counts are used."
        )


def _reduce_events(
    inputs: Inputs, data: dict[str, Any], policy: SourcePolicy, zone: tzinfo
) -> None:
    for event_type, entity_id, direct_user, root_user, cause, count in data["events"]:
        if (
            (entity_id != "homeassistant" and not policy.allows(entity_id))
            or not policy.permits_cause(direct_user)
            or not policy.permits_cause(root_user)
            or (cause == "unknown" and policy.has_user_exclusions)
        ):
            _privacy_omission(inputs)
            continue
        counts = inputs.events.setdefault(event_type, {})
        counts[entity_id] = counts.get(entity_id, 0) + count
        day = datetime.fromisoformat(data["period"]["start"]).astimezone(zone).date().isoformat()
        days = inputs.event_days.setdefault(event_type, {}).setdefault(entity_id, {})
        days[day] = days.get(day, 0) + count


def decode_presence(value: dict[str, Any]) -> Presence:
    """Restore only the compact known-presence reduction."""
    presence = Presence(
        entity_id=value["entity_id"],
        seconds=dict(value["seconds"]),
        home_days=set(value["home_days"]),
        away_days=set(value["away_days"]),
        longest_away=value["longest_away"],
        away_stretch=value["away_stretch"],
        coverage=coverage(value["coverage"]),
        away_prefix=value["away_prefix"],
        prefix_open=value["prefix_open"],
        observed_until=dt_util.parse_datetime(value["observed_until"])
        if value["observed_until"]
        else None,
        entity_ids=set(value["entity_ids"]),
        recording_verified=value.get("recording_verified"),
    )
    decode_door(presence, value.get("door"))
    return presence


def _instant(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def decode_door(presence: Presence, door: dict[str, Any] | None) -> None:
    """Older saved days lack arrival tracking, so Door Dash cannot use them."""
    if door is None:
        presence.arrivals_known = False
        presence.home_open = False
        return
    presence.arrivals = door["arrivals"]
    presence.arrival_hours = dict(door["arrival_hours"])
    presence.fastest_turnaround = door["fastest_turnaround"]
    presence.last_known = door["last_known"]
    presence.arrived_at = _instant(door["arrived_at"])
    presence.first_departure = _instant(door["first_departure"])
    presence.home_open = door["home_open"]


def merge_door(left: Presence, right: Presence, contiguous: bool) -> None:
    """Join a home stay across a day boundary; gaps never become a turnaround."""
    candidates = [value for value in (left.fastest_turnaround, right.fastest_turnaround) if value]
    if contiguous and left.arrived_at and right.first_departure:
        stay = (right.first_departure - left.arrived_at).total_seconds()
        if stay >= MIN_TURNAROUND:
            candidates.append(stay)
    left.fastest_turnaround = min(candidates) if candidates else None
    left.arrivals += right.arrivals
    _merge_counts(left.arrival_hours, right.arrival_hours)
    carried = contiguous and right.home_open and right.last_known == "home"
    left.arrived_at = right.arrived_at or (left.arrived_at if carried else None)
    if left.first_departure is None and left.home_open and contiguous:
        left.first_departure = right.first_departure
    left.home_open = left.home_open and contiguous and right.home_open
    left.last_known = right.last_known
    left.arrivals_known = left.arrivals_known and right.arrivals_known


def merge_presence(left: Presence | None, right: Presence, start: datetime) -> Presence:
    """Join adjacent observed away boundaries; unknown intervals never bridge a trip."""
    if left is None:
        return right
    contiguous = left.observed_until == start and left.entity_id == right.entity_id
    merge_door(left, right, contiguous)
    left.entity_ids |= (right.entity_ids or {right.entity_id}) | {left.entity_id}
    joined = left.away_stretch + right.away_prefix if contiguous else 0
    left.longest_away = max(left.longest_away, right.longest_away, joined)
    left.away_stretch = (
        left.away_stretch + right.away_stretch
        if contiguous and right.prefix_open
        else right.away_stretch
    )
    if left.prefix_open and contiguous:
        left.away_prefix += right.away_prefix
    left.prefix_open = left.prefix_open and contiguous and right.prefix_open
    left.observed_until = right.observed_until
    left.recording_verified = (
        left.recording_verified and right.recording_verified
        if left.recording_verified is not None and right.recording_verified is not None
        else None
    )
    left.entity_id = right.entity_id
    _merge_counts(left.seconds, right.seconds)
    left.home_days |= right.home_days
    left.away_days |= right.away_days
    left.coverage = combine_coverage(left.coverage, right.coverage)
    return left


def purge_user(data: dict[str, Any], user_id: str) -> bool:
    """Erase owned private reductions and separable actors, including unknown ancestry."""
    before = repr(data)
    data["presence"].pop(user_id, None)
    data["phone"].pop(user_id, None)
    purge_household(data.get("household"), user_id)
    for entity_id, record in list(data["entities"].items()):
        if record.get("private") and record.get("owner") == user_id:
            del data["entities"][entity_id]
        else:
            record["changes"] = [
                row for row in record["changes"] if row[1] != user_id and row[0] != "unknown"
            ]
    data["events"] = [
        row for row in data["events"] if user_id not in (row[2], row[3]) and row[4] != "unknown"
    ]
    return repr(data) != before
