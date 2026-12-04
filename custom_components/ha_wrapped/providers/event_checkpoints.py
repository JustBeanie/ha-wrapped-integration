"""Monthly event reductions contain counts and local dates, without event payloads."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.checkpoints import CheckpointSession, digest
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext
from custom_components.ha_wrapped.work import async_pace, async_recorder, async_worker

from .access import SourcePolicy
from .recorder_queries import EVENT_TYPES
from .statistics_checkpoints import months

PRIVACY_NOTE = "Events with unresolved actors are omitted while user exclusions apply."
MAX_COUNT = 2**63 - 1


def encode(inputs: Inputs) -> dict[str, Any]:
    """Exclude raw contexts, users, payloads, names and arbitrary error text."""
    return {
        "days": inputs.event_days,
        "privacy": "S4.privacy" in inputs.unavailable,
    }


def restore(raw: Any, period: Period, policy: SourcePolicy) -> Inputs | None:
    """Validate every entity and count before returning an independent reduction."""
    if (
        not isinstance(raw, dict)
        or set(raw) != {"days", "privacy"}
        or type(raw["privacy"]) is not bool
        or not isinstance(raw["days"], dict)
    ):
        return None
    result = Inputs()
    zone = ZoneInfo(period.timezone)
    first = period.start.astimezone(zone).date().isoformat()
    last = (period.end - timedelta(microseconds=1)).astimezone(zone).date().isoformat()
    for event_type, entities in raw["days"].items():
        if event_type not in EVENT_TYPES or not isinstance(entities, dict) or not entities:
            return None
        for entity_id, days in entities.items():
            if (
                not isinstance(entity_id, str)
                or not entity_id
                or (event_type == "homeassistant_start" and entity_id != "homeassistant")
                or (entity_id != "homeassistant" and not policy.allows(entity_id))
                or not isinstance(days, dict)
                or not days
            ):
                return None
            total = _total(days, first, last)
            if total is None:
                return None
            result.events.setdefault(event_type, {})[entity_id] = total
            result.event_days.setdefault(event_type, {})[entity_id] = dict(days)
    if raw["privacy"]:
        result.unavailable["S4.privacy"] = PRIVACY_NOTE
    return result


def _total(days: dict[Any, Any], first: str, last: str) -> int | None:
    total = 0
    for day, count in days.items():
        if (
            not isinstance(day, str)
            or not first <= day <= last
            or type(count) is not int
            or not 0 < count <= MAX_COUNT
        ):
            return None
        try:
            parsed = date.fromisoformat(day)
        except ValueError:
            return None
        if parsed.isoformat() != day:
            return None
        total += count
    return total if total <= MAX_COUNT else None


def merge(target: Inputs, source: Inputs) -> None:
    """Combine disjoint event intervals without replacing activity provenance."""
    for event_type, entities in source.events.items():
        for entity_id, count in entities.items():
            counts = target.events.setdefault(event_type, {})
            counts[entity_id] = counts.get(entity_id, 0) + count
            days = target.event_days.setdefault(event_type, {}).setdefault(entity_id, {})
            for day, value in source.event_days[event_type][entity_id].items():
                days[day] = days.get(day, 0) + value
    target.unavailable.update(source.unavailable)


async def collect(
    hass: HomeAssistant,
    ctx: PeriodContext,
    *,
    start: datetime,
    end: datetime,
    policy: SourcePolicy,
    checkpoints: CheckpointSession,
    database: object,
    query: Callable[[PeriodContext, datetime, datetime], None],
) -> None:
    """Save completed SQL months, retaining daily attribution and bounded reads."""
    complete = {month for month, _, stop in months(ctx.period) if stop <= dt_util.utcnow()}
    # Include all current policy fields even when a caller accidentally reuses an attempt key.
    descriptor = await async_worker(hass, _policy_descriptor, policy)
    for month, left, right in months(Period(start, end, ctx.period.timezone)):
        cacheable = checkpoints if month in complete else None
        saved = await cacheable.get("S4", month) if cacheable else {}
        period = Period(left, right, ctx.period.timezone)
        key = f"events:{digest(period.as_dict())}"
        fingerprint = await async_worker(hass, digest, ["events-v1", database, descriptor, key])
        item = saved.get(key)
        restored = None
        if (
            isinstance(item, dict)
            and item.get("input") == fingerprint
            and item.get("output") == await async_worker(hass, digest, item.get("data"))
        ):
            restored = await async_worker(hass, restore, item.get("data"), period, policy)
        if restored is None:
            partial = PeriodContext(period, Inputs(), ctx.scope, ctx.user_id)
            cursor = left
            while cursor < right:
                local = cursor.astimezone(ZoneInfo(period.timezone))
                midnight = (local + timedelta(days=1)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
                stop = min(midnight.astimezone(cursor.tzinfo), right)
                await async_recorder(hass, query, partial, cursor, stop)
                await async_pace()
                cursor = stop
            restored = partial.inputs
            if cacheable:
                snapshot = await async_worker(hass, encode, restored)
                saved[key] = {
                    "input": fingerprint,
                    "output": await async_worker(hass, digest, snapshot),
                    "data": snapshot,
                }
                await cacheable.put("S4", month, saved)
        await async_worker(hass, merge, ctx.inputs, restored)
        await asyncio.sleep(0)
    if checkpoints.failed:
        ctx.inputs.unavailable["S4.checkpoints"] = (
            "Some event checkpoints are unavailable; remaining events were read from recorder."
        )


def _policy_descriptor(policy: SourcePolicy) -> dict[str, Any]:
    """Normalize potentially large inventories away from the event loop."""
    return {
        key: sorted(value) if isinstance(value, (set, frozenset)) else value
        for key, value in asdict(policy).items()
    }
