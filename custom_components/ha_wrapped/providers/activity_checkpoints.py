"""Completed activity months retain bounded reductions, without names or raw contexts."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime, timedelta
import math
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.checkpoints import CheckpointSession, digest
from custom_components.ha_wrapped.engine.types import (
    MAX_OPEN_RUNS,
    EntityActivity,
    Inputs,
    Period,
    PeriodContext,
)
from custom_components.ha_wrapped.work import async_pace, async_recorder, async_worker

from .access import SourcePolicy
from .recording import RecordingWindow, intersect
from .statistics_checkpoints import months

MAX_COUNT = 2**63 - 1
MAX_LABELS = 4096
MAX_LABEL_LENGTH = 255
MAX_MEDIA_SOURCES = 128
MAX_MEDIA_LENGTH = 80
ACTION_BOUNDS = 2
NOTES = {
    "privacy": (
        "S3.privacy",
        "Changes with unresolved actors are omitted while user exclusions apply.",
    ),
    "contexts": (
        "S4.attribution",
        "More than 4096 attributed contexts within one second; excess contexts remain unknown.",
    ),
    "manual": ("S4.attribution", "Some manual actors could not be resolved."),
    "media": (
        "S3.media",
        "Source/app labels exceeded the bounded breakdown; this player is omitted.",
    ),
}
FIELDS = {
    "changes",
    "opened",
    "cleaning_starts",
    "causes",
    "hours",
    "days",
    "seconds",
    "media_sources",
    "media_incomplete",
    "cleaning_complete",
    "unlocks",
    "unlocks_complete",
    "open_runs",
}


def encode(inputs: Inputs) -> dict[str, Any]:
    """Save arithmetic only; current display names, rooms and classes are always reprobed."""
    if any((key, text) not in NOTES.values() for key, text in inputs.unavailable.items()):
        return {}
    return {
        "entities": {
            entity_id: {
                **{key: value for key, value in asdict(item).items() if key in FIELDS},
                "hours": {str(hour): count for hour, count in item.hours.items()},
                "open_runs": [list(run) for run in item.open_runs],
            }
            for entity_id, item in inputs.activity.items()
        },
        "actors": dict(inputs.user_action_counts),
        "action_days": {day: list(bounds) for day, bounds in inputs.action_days.items()},
        "notes": [
            key for key, (source, text) in NOTES.items() if inputs.unavailable.get(source) == text
        ],
    }


def restore(
    raw: Any,
    period: Period,
    policy: SourcePolicy,
    ids: list[str],
    metadata: tuple[dict[str, str], dict[str, str]],
) -> Inputs | None:
    """Validate a whole batch before applying any saved count, actor or duration."""
    if (
        not isinstance(raw, dict)
        or set(raw) != {"entities", "actors", "action_days", "notes"}
        or not isinstance(raw["entities"], dict)
        or not set(raw["entities"]).issubset(ids)
        or not isinstance(raw["actors"], dict)
        or not isinstance(raw["action_days"], dict)
        or not isinstance(raw["notes"], list)
        or any(not isinstance(note, str) or note not in NOTES for note in raw["notes"])
    ):
        return None
    names, classes = metadata
    result = Inputs()
    zone = period.zone
    first = period.start.astimezone(zone).date().isoformat()
    last = (period.end - timedelta(microseconds=1)).astimezone(zone).date().isoformat()
    duration = (period.end - period.start).total_seconds()
    for entity_id, item in raw["entities"].items():
        if (
            not policy.allows(entity_id)
            or not _entity(item, first, last, duration)
            or not _runs(item["open_runs"], period)
        ):
            return None
        result.activity[entity_id] = EntityActivity(
            entity_id,
            names.get(entity_id, str(entity_id)),
            device_class=classes.get(entity_id, ""),
            changes=item["changes"],
            opened=item["opened"],
            cleaning_starts=item["cleaning_starts"],
            causes=dict(item["causes"]),
            days=dict(item["days"]),
            seconds=dict(item["seconds"]),
            media_sources=dict(item["media_sources"]),
            media_incomplete=item["media_incomplete"],
            cleaning_complete=item["cleaning_complete"],
            unlocks=item["unlocks"],
            unlocks_complete=item["unlocks_complete"],
            open_runs=[(start, end) for start, end in item["open_runs"]],
            hours={int(hour): value for hour, value in item["hours"].items()},
        )
    total = sum(item.changes for item in result.activity.values())
    if (
        any(
            not isinstance(user, str)
            or not user
            or not policy.permits_cause(user)
            or (policy.eligible_users is not None and user not in policy.eligible_users)
            or not _count(count)
            or count > total
            for user, count in raw["actors"].items()
        )
        or sum(raw["actors"].values()) > total
    ):
        return None
    for day, bounds in raw["action_days"].items():
        if (
            policy.scope != "user"
            or not _day(day, first, last)
            or not isinstance(bounds, list)
            or len(bounds) != ACTION_BOUNDS
            or any(
                not _number(stamp, period.end.timestamp()) or stamp < period.start.timestamp()
                for stamp in bounds
            )
            or bounds[1] < bounds[0]
            or bounds[1] >= period.end.timestamp()
            or any(
                dt_util.utc_from_timestamp(stamp).astimezone(zone).date().isoformat() != day
                for stamp in bounds
            )
        ):
            return None
        result.action_days[day] = (bounds[0], bounds[1])
    result.user_action_counts = dict(raw["actors"])
    result.unavailable = dict(NOTES[note] for note in raw["notes"])
    return result


def _count(value: Any) -> bool:
    return type(value) is int and 0 <= value <= MAX_COUNT


def _number(value: Any, limit: float) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= limit + 0.000001


def _day(value: Any, first: str, last: str) -> bool:
    if not isinstance(value, str) or not first <= value <= last:
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _counts(values: Any, allowed: Callable[[Any], bool]) -> bool:
    return isinstance(values, dict) and all(
        allowed(key) and _count(value) for key, value in values.items()
    )


def _seconds(values: Any, duration: float, *, media: bool = False) -> bool:
    return (
        isinstance(values, dict)
        and len(values) <= (MAX_MEDIA_SOURCES if media else MAX_LABELS)
        and all(
            isinstance(key, str)
            and bool(key)
            and len(key) <= (MAX_MEDIA_LENGTH if media else MAX_LABEL_LENGTH)
            and (
                not media
                or (
                    key == " ".join(key.split())
                    and not any(part in key.lower() for part in ("://", "token=", "password="))
                )
            )
            and _number(value, duration)
            for key, value in values.items()
        )
        and sum(values.values()) <= duration + 0.000001
    )


def _entity(item: Any, first: str, last: str, duration: float) -> bool:
    return (
        isinstance(item, dict)
        and set(item) == FIELDS
        and all(_count(item[key]) for key in ("changes", "opened", "cleaning_starts", "unlocks"))
        and all(item[key] <= item["changes"] for key in ("opened", "cleaning_starts", "unlocks"))
        and _counts(
            item["causes"], lambda cause: cause in {"user", "device", "automation", "unknown"}
        )
        and _counts(
            item["hours"],
            lambda hour: isinstance(hour, str) and hour in {str(value) for value in range(24)},
        )
        and _counts(item["days"], lambda day: _day(day, first, last))
        and all(sum(item[key].values()) == item["changes"] for key in ("causes", "hours", "days"))
        and _seconds(item["seconds"], duration)
        and _seconds(item["media_sources"], duration, media=True)
        and type(item["media_incomplete"]) is bool
        and type(item["cleaning_complete"]) is bool
        and type(item["unlocks_complete"]) is bool
        and (not item["media_incomplete"] or not item["media_sources"])
    )


def _runs(values: Any, period: Period) -> bool:
    """At most three ordered open runs, each inside the saved period."""
    low, high = period.start.timestamp(), period.end.timestamp()
    return (
        isinstance(values, list)
        and len(values) <= MAX_OPEN_RUNS
        and all(
            isinstance(run, list)
            and len(run) == ACTION_BOUNDS
            and all(_number(stamp, high) for stamp in run)
            and low <= run[0] < run[1] <= high
            for run in values
        )
    )


def merge(target: Inputs, source: Inputs) -> None:
    """Combine disjoint batches/months and preserve the existing global media bound."""
    from custom_components.ha_wrapped.rollup_data import merge_activity  # noqa: PLC0415

    merge_activity(target, source)
    for item in target.activity.values():
        if len(item.media_sources) > MAX_MEDIA_SOURCES:
            item.media_incomplete = True
            item.media_sources.clear()
            key, text = NOTES["media"]
            target.unavailable[key] = text


async def collect(
    hass: HomeAssistant,
    ctx: PeriodContext,
    *,
    start: datetime,
    end: datetime,
    policy: SourcePolicy,
    checkpoints: CheckpointSession,
    database: object,
    runs: list[RecordingWindow] | None,
    ids: list[str],
    names: dict[str, str],
    classes: dict[str, str],
    batch_size: int,
    manual_only: bool,
    query: Callable[[PeriodContext, list[str], datetime, datetime], None],
) -> None:
    """Reuse completed entity batches per month, retaining the original daily SQL chunks."""
    complete = {month for month, _, stop in months(ctx.period) if stop <= dt_util.utcnow()}
    descriptor = await async_worker(hass, _policy_descriptor, policy)
    for month, left, right in months(Period(start, end, ctx.period.zone)):
        cacheable = checkpoints if month in complete else None
        saved = await cacheable.get("S3", month) if cacheable else {}
        period = Period(left, right, ctx.period.zone)
        for offset in range(0, len(ids), batch_size):
            batch = ids[offset : offset + batch_size]
            key = f"activity:{digest([period.as_dict(), batch, manual_only])}"
            fingerprint = await async_worker(
                hass, _fingerprint, database, descriptor, key, runs, period
            )
            item = saved.get(key)
            restored = None
            if (
                isinstance(item, dict)
                and item.get("input") == fingerprint
                and item.get("output") == await async_worker(hass, digest, item.get("data"))
            ):
                restored = await async_worker(
                    hass, restore, item.get("data"), period, policy, batch, (names, classes)
                )
            if restored is None:
                partial = PeriodContext(period, Inputs(), ctx.scope, ctx.user_id)
                cursor = left
                while cursor < right:
                    local = cursor.astimezone(period.zone)
                    midnight = (local + timedelta(days=1)).replace(
                        hour=0, minute=0, second=0, microsecond=0
                    )
                    stop = min(midnight.astimezone(cursor.tzinfo), right)
                    await async_recorder(hass, query, partial, batch, cursor, stop)
                    await async_pace()
                    cursor = stop
                restored = partial.inputs
                if cacheable:
                    snapshot = await async_worker(hass, encode, restored)
                    if (
                        await async_worker(
                            hass, restore, snapshot, period, policy, batch, (names, classes)
                        )
                        is not None
                    ):
                        saved[key] = {
                            "input": fingerprint,
                            "output": await async_worker(hass, digest, snapshot),
                            "data": snapshot,
                        }
                        await cacheable.put("S3", month, saved)
            await async_worker(hass, merge, ctx.inputs, restored)
            await asyncio.sleep(0)
    if checkpoints.failed:
        ctx.inputs.unavailable["S3.checkpoints"] = (
            "Some activity checkpoints are unavailable; remaining activity was read from recorder."
        )


def _policy_descriptor(policy: SourcePolicy) -> dict[str, Any]:
    return {
        key: sorted(value) if isinstance(value, (set, frozenset)) else value
        for key, value in asdict(policy).items()
    }


def _fingerprint(
    database: object,
    policy: object,
    key: str,
    runs: list[RecordingWindow] | None,
    period: Period,
) -> str:
    proof = (
        [
            [span.start.isoformat(), span.end.isoformat(), span.session_start.isoformat()]
            for span in intersect(runs, period.start, period.end)
        ]
        if runs is not None
        else None
    )
    return digest(["activity-v2", database, policy, key, proof])
