"""Home cards over retained detail, with explicit evidence rather than annual estimates."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from typing import Any

from custom_components.ha_wrapped.engine.types import (
    Capability,
    EntityActivity,
    Fact,
    PeriodContext,
)

from .home import HomeInsight


def _fact(
    ctx: PeriodContext,
    insight_id: str,
    value: float,
    unit: str,
    label: str,
    *,
    sources: tuple[str, ...] | None = None,
    **details: Any,
) -> list[Fact]:
    if value <= 0 or ctx.inputs.activity_coverage is None:
        return []
    return [
        Fact(
            insight_id,
            value,
            unit,
            None,
            label,
            ctx.period,
            sources or ctx.inputs.activity_sources,
            ctx.inputs.activity_coverage,
            details,
        )
    ]


def total_changes(ctx: PeriodContext) -> list[Fact]:
    """Count genuine transitions, including explicitly unattributed ones."""
    return _fact(
        ctx,
        "total_changes",
        sum(item.changes for item in ctx.inputs.activity.values()),
        "changes",
        "Recorded state changes",
    )


def busiest_day(ctx: PeriodContext) -> list[Fact]:
    """Pick the busiest observed day, breaking ties by its canonical date."""
    days: dict[str, int] = {}
    for item in ctx.inputs.activity.values():
        for day, count in item.days.items():
            days[day] = days.get(day, 0) + count
    if not days:
        return []
    day = min(days, key=lambda key: (-days[key], key))
    when = date.fromisoformat(day)
    return _fact(
        ctx,
        "busiest_day",
        days[day],
        "changes",
        f"Your busiest day: {when:%A}, {when:%B} {when.day}",
        date=day,
    )


def busiest_hour(ctx: PeriodContext) -> list[Fact]:
    """Use local clock hours, combining repeated hours when daylight saving ends."""
    hours = {
        hour: sum(item.hours.get(hour, 0) for item in ctx.inputs.activity.values())
        for hour in range(24)
    }
    hour = min(hours, key=lambda key: (-hours[key], key))
    return _fact(
        ctx,
        "busiest_hour",
        hours[hour],
        "changes",
        f"Your busiest recorded hour: {hour:02d}:00",
        hour=hour,
    )


def _ranked_entities(
    ctx: PeriodContext,
    insight_id: str,
    label: str,
    unit: str,
    *,
    predicate: Callable[[EntityActivity], bool],
    value: Callable[[EntityActivity], float],
    by_device: bool = False,
) -> list[Fact]:
    ranked = sorted(
        (item for item in ctx.inputs.activity.values() if predicate(item) and value(item) > 0),
        key=lambda item: (-value(item), item.entity_id),
    )
    rows: list[dict[str, Any]] = (
        merge_by_device(ctx, [(item.entity_id, item.name, value(item), None) for item in ranked])
        if by_device
        else [
            {
                "label": ctx.name(item.entity_id, item.name),
                "value": value(item),
                "subject": item.entity_id,
            }
            for item in ranked
        ]
    )[:5]
    if not rows:
        return []
    return _fact(ctx, insight_id, float(rows[0]["value"]), unit, label, ranking=rows)


def merge_by_device(
    ctx: PeriodContext, rows: Sequence[tuple[str, str, float, str | None]]
) -> list[dict[str, Any]]:
    """One row per physical device (and source): (entity_id, name, value, source) in.

    Several entities of one device overlap (a TV via Cast, ADB and its own integration), so
    a device keeps its largest value, never a sum, and rows carry the device's name.
    Rows must arrive sorted by value, largest first.
    """
    merged: dict[tuple[str, str | None], dict[str, Any]] = {}
    for entity_id, name, value, source in rows:
        key, device = ctx.group(entity_id)
        if (key, source) in merged:
            continue
        base = device or ctx.name(entity_id, name)
        merged[key, source] = {
            "label": f"{base}: {source}" if source else base,
            "value": value,
            "subject": entity_id,
        }
    return sorted(merged.values(), key=lambda row: (-row["value"], row["label"]))


def most_toggled(ctx: PeriodContext) -> list[Fact]:
    """Rank lights and switches by observed transitions, not service calls."""
    return _ranked_entities(
        ctx,
        "most_toggled",
        "Your most-changed lights and switches",
        "changes",
        predicate=lambda item: item.entity_id.partition(".")[0] in {"light", "switch"},
        value=lambda item: item.changes,
    )


def doors_opened(ctx: PeriodContext) -> list[Fact]:
    """Only opening-class binary sensors qualify; motion and occupancy do not."""
    return _ranked_entities(
        ctx,
        "doors_opened",
        "Your most-opened doors and windows",
        "openings",
        predicate=lambda item: (
            item.entity_id.startswith("binary_sensor.")
            and item.device_class in {"door", "window", "opening", "garage_door"}
        ),
        value=lambda item: item.opened,
    )


def media_played(ctx: PeriodContext) -> list[Fact]:
    """Integrate actual playing intervals; paused and unknown time never count."""
    return _ranked_entities(
        ctx,
        "media_played",
        # The leader, not a sum: one TV is often several media_player entities.
        "Your most-played media player",
        "hours",
        predicate=lambda item: item.entity_id.startswith("media_player."),
        value=lambda item: item.seconds.get("playing", 0) / 3600,
        by_device=True,
    )


def attribution_share(ctx: PeriodContext) -> list[Fact]:
    """Keep unknown ancestry in the denominator and display it alongside known causes."""
    causes = {
        cause: sum(item.causes.get(cause, 0) for item in ctx.inputs.activity.values())
        for cause in ("automation", "user", "device", "unknown")
    }
    total = sum(causes.values())
    if not total or causes["unknown"] == total:
        return []
    return _fact(
        ctx,
        "attribution_share",
        100 * causes["automation"] / total,
        "%",
        "The share of recorded changes made by automations",
        sources=tuple(sorted(set(ctx.inputs.activity_sources) | {"S4"}))
        if "S3" in ctx.inputs.activity_sources
        else ctx.inputs.activity_sources or ("S3", "S4"),
        ranking=[
            {"label": label, "value": 100 * causes[cause] / total}
            for cause, label in (
                ("automation", "Automations"),
                ("user", "People"),
                ("device", "Devices"),
                ("unknown", "Unknown ancestry"),
            )
        ],
        observed_changes=total,
        observed_counts=causes,
    )


def _runs(ctx: PeriodContext, event_type: str, insight_id: str, label: str) -> list[Fact]:
    """Count retained trigger/start events; a trigger is not evidence of successful completion."""
    counts = ctx.inputs.events.get(event_type, {})
    ranking = [
        {"label": ctx.name(entity_id), "value": count, "subject": entity_id}
        for entity_id, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:5]
    ]
    return _fact(
        ctx,
        insight_id,
        sum(counts.values()),
        "triggers" if event_type == "automation_triggered" else "starts",
        label,
        sources=ctx.inputs.event_sources,
        ranking=ranking,
    )


def automation_runs(ctx: PeriodContext) -> list[Fact]:
    """Count triggers without claiming that the automation completed successfully."""
    return _runs(ctx, "automation_triggered", "automation_runs", "Recorded automation triggers")


def script_runs(ctx: PeriodContext) -> list[Fact]:
    """Count starts without depending on call_service being recorded."""
    return _runs(ctx, "script_started", "script_runs", "Recorded script starts")


def core_starts(ctx: PeriodContext) -> list[Fact]:
    """Label cold starts and restarts together without inventing uptime."""
    return _runs(ctx, "homeassistant_start", "core_starts", "Recorded Home Assistant starts")


DETAIL_INSIGHTS = (
    HomeInsight("total_changes", "activity", frozenset({Capability.ACTIVITY}), total_changes),
    HomeInsight("busiest_day", "activity", frozenset({Capability.ACTIVITY}), busiest_day),
    HomeInsight("busiest_hour", "activity", frozenset({Capability.ACTIVITY}), busiest_hour),
    HomeInsight("most_toggled", "activity", frozenset({Capability.ACTIVITY}), most_toggled),
    HomeInsight("doors_opened", "activity", frozenset({Capability.ACTIVITY}), doors_opened),
    HomeInsight("media_played", "media", frozenset({Capability.ACTIVITY}), media_played),
    HomeInsight(
        "attribution_share", "automation", frozenset({Capability.ACTIVITY}), attribution_share
    ),
    HomeInsight("automation_runs", "automation", frozenset({Capability.ACTIVITY}), automation_runs),
    HomeInsight("script_runs", "automation", frozenset({Capability.ACTIVITY}), script_runs),
    HomeInsight("core_starts", "system", frozenset({Capability.ACTIVITY}), core_starts),
)
