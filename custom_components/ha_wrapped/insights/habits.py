"""Home habits: who keeps the doors, what the house draws idle, and how weekends differ."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from custom_components.ha_wrapped.engine.types import (
    Capability,
    EntityActivity,
    Fact,
    PeriodContext,
    Skip,
)
from custom_components.ha_wrapped.providers.gates import OPENING_CLASSES

from .activity import _fact as activity_fact, _ranked_entities
from .catalogue import _partial_days
from .home import ENERGY_FACTORS, HomeInsight, _fact as statistic_fact

MIN_GROUP_DAYS = 4
"""Each of weekend and weekday days needs this many observed days before comparing them."""
SATURDAY = 5


def _is_lock(item: EntityActivity) -> bool:
    return item.entity_id.startswith("lock.")


def _is_garage(item: EntityActivity) -> bool:
    return item.entity_id.startswith("cover.") and item.device_class == "garage"


def gatekeeper(ctx: PeriodContext) -> list[Fact]:
    """Rank locks and garage doors separately; the two counts are never added together."""
    facts = []
    uncounted = False
    for kind, label, unit, predicate in (
        ("lock", "Your most-unlocked lock", "unlocks", _is_lock),
        ("garage", "Your most-opened garage door", "openings", _is_garage),
    ):
        candidates = [item for item in ctx.inputs.activity.values() if predicate(item)]
        # A day saved before unlocks were counted cannot prove which lock led.
        if any(not item.unlocks_complete for item in candidates):
            uncounted = True
            continue
        for fact in _ranked_entities(
            ctx,
            "gatekeeper",
            label,
            unit,
            predicate=predicate,
            value=lambda item: item.unlocks,
        ):
            fact.details["kind"] = kind
            fact.details["method"] = (
                "Arrivals at unlocked or open from a locked or closed state; latch steps and "
                "repeated reports are not counted again."
            )
            facts.append(fact)
    if uncounted and not facts:
        raise Skip("unlocks_not_counted")
    return facts


def phantom_load(ctx: PeriodContext) -> list[Fact]:
    """Find the smallest adjacent-hour grid import of one configured meter, in average watts."""
    ids = ctx.inputs.energy.get("import", ())
    # Separate meters' quietest hours differ, so their floors cannot be added together.
    if not ids:
        raise Skip("grid_meter_not_configured")
    if len(ids) > 1:
        raise Skip("grid_meters_multiple")
    if (item := ctx.inputs.statistics.get(ids[0])) is None or item.kind != "energy":
        raise Skip("import_meters_missing")
    if item.floor is None or item.floor_at is None:
        raise Skip("grid_floor_hours_missing")
    if not item.floor:
        raise Skip("grid_floor_zero")
    return [
        statistic_fact(
            ctx,
            "phantom_load",
            item.floor * ENERGY_FACTORS[item.unit] * 1000,
            "W",
            "Your home's standby power floor",
            [item],
            sources=("S1", "S6"),
            hour=item.floor_at.astimezone(ctx.period.zone).isoformat(),
            method="Smallest grid import between two adjacent recorded hours, as average "
            "watts. Hours next to a gap are skipped; solar or battery supply can hide some of "
            "the floor.",
        )
    ]


def _longest(item: EntityActivity) -> tuple[float, float]:
    return max(item.open_runs, key=lambda run: (run[1] - run[0], -run[0]))


def door_left_open(ctx: PeriodContext) -> list[Fact]:
    """Find the longest single recorded open interval; recording gaps end an interval."""
    rows: list[dict[str, Any]] = []
    sensors = [
        item
        for item in ctx.inputs.activity.values()
        if item.entity_id.startswith("binary_sensor.") and item.device_class in OPENING_CLASSES
    ]
    for item in sensors:
        if item.open_runs:
            start, end = _longest(item)
            local = datetime.fromtimestamp(start, ctx.period.zone).date()
            rows.append(
                {
                    "label": ctx.name(item.entity_id, item.name),
                    "value": round((end - start) / 3600, 6),
                    "subject": item.entity_id,
                    "date": local.isoformat(),
                }
            )
    rows.sort(key=lambda row: (-row["value"], row["subject"]))
    if not rows:
        if sensors and ctx.inputs.activity_coverage is not None:
            if "S12.open_runs" in ctx.inputs.unavailable:
                raise Skip("open_runs_not_recorded")
            raise Skip("no_open_intervals")
        return []
    return activity_fact(
        ctx,
        "door_left_open",
        rows[0]["value"],
        "hours",
        "The longest a door or window stayed open",
        date=rows[0]["date"],
        ranking=rows[:5],
        method="One continuous recorded open interval. It ends at a recording gap or an "
        "unavailable state and is never extended past them.",
    )


def weekend_house(ctx: PeriodContext) -> list[Fact]:
    """Average changes per observed weekend day against weekdays; absent days are not zero."""
    days: dict[str, int] = {}
    for item in ctx.inputs.activity.values():
        for day, count in item.days.items():
            days[day] = days.get(day, 0) + count
    for day in _partial_days(ctx):
        days.pop(day, None)
    weekend = [
        count for day, count in days.items() if date.fromisoformat(day).weekday() >= SATURDAY
    ]
    weekday = [count for day, count in days.items() if date.fromisoformat(day).weekday() < SATURDAY]
    if len(weekend) < MIN_GROUP_DAYS or len(weekday) < MIN_GROUP_DAYS:
        if days and ctx.inputs.activity_coverage is not None:
            raise Skip("weekend_too_few_days")
        return []
    if not sum(weekday):
        return []
    weekend_average = sum(weekend) / len(weekend)
    weekday_average = sum(weekday) / len(weekday)
    return activity_fact(
        ctx,
        "weekend_house",
        weekend_average / weekday_average,
        "x",
        "Weekends against weekdays",
        weekend_average=round(weekend_average, 2),
        weekday_average=round(weekday_average, 2),
        weekend_days=len(weekend),
        weekday_days=len(weekday),
        method="Average recorded changes per fully observed local Saturday or Sunday, divided "
        "by the weekday average. Days without recorded changes are not counted as zero; each "
        f"group needs at least {MIN_GROUP_DAYS} observed days.",
    )


HABIT_INSIGHTS = (
    HomeInsight("gatekeeper", "activity", frozenset({Capability.ACTIVITY}), gatekeeper),
    HomeInsight(
        "phantom_load",
        "energy",
        frozenset({Capability.STATISTICS, Capability.ENERGY}),
        phantom_load,
    ),
    HomeInsight("door_left_open", "fun", frozenset({Capability.ACTIVITY}), door_left_open),
    HomeInsight("weekend_house", "activity", frozenset({Capability.ACTIVITY}), weekend_house),
)
