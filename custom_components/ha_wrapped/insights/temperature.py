"""Indoor/outdoor extrema require explicitly selected sensors, never guessed locations."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any, cast

from custom_components.ha_wrapped.engine.types import Capability, Fact, PeriodContext, Statistic

from .home import HomeInsight, _celsius, _fact, _plausible, compare, prior_extremes


def temperature_extremes(ctx: PeriodContext, place: str) -> list[Fact]:
    """Compare selected sensors with valid extrema and local dates in a common unit."""
    stats = [
        item
        for sid, item in ctx.inputs.statistics.items()
        if ctx.inputs.temperature_places.get(sid) == place
        and item.kind == "temperature"
        and _plausible(item)
        and item.minimum_at is not None
        and item.maximum_at is not None
    ]
    if not stats:
        return []
    high = min(
        stats, key=lambda item: (-_celsius(cast(float, item.maximum), item.unit), item.statistic_id)
    )
    low = min(
        stats, key=lambda item: (_celsius(cast(float, item.minimum), item.unit), item.statistic_id)
    )
    high_room, low_room = (
        ctx.inputs.rooms.get(high.statistic_id, "Area unassigned"),
        ctx.inputs.rooms.get(low.statistic_id, "Area unassigned"),
    )
    zone = ctx.period.zone
    fact = _fact(
        ctx,
        f"{place}_temperature_extremes",
        _celsius(cast(float, high.maximum), high.unit),
        "°C",
        f"{place.capitalize()} temperature extremes",
        stats,
        sources=("S1", "S5"),
        minimum=round(_celsius(cast(float, low.minimum), low.unit), 6),
        minimum_subject=low.name,
        maximum_subject=high.name,
        minimum_room=low_room,
        maximum_room=high_room,
        minimum_date=cast(datetime, low.minimum_at).astimezone(zone).date().isoformat(),
        maximum_date=cast(datetime, high.maximum_at).astimezone(zone).date().isoformat(),
        method=f"Low: {low_room} ({low.name}). High: {high_room} ({high.name}). "
        "Uses your selected placement and current area assignments; "
        "historical sensor moves are unverified.",
    )
    return [compare(ctx, fact, stats, prior_extremes)]


def indoor_extremes(ctx: PeriodContext) -> list[Fact]:
    """Compute indoor readings only from the user's selected indoor sensors."""
    return temperature_extremes(ctx, "indoor")


def outdoor_extremes(ctx: PeriodContext) -> list[Fact]:
    """Compute outdoor readings only from the user's selected outdoor sensors."""
    return temperature_extremes(ctx, "outdoor")


MIN_DAY_HOURS = 18
"""A sensor's day counts only with this many hourly means, so partial days never win."""


def _fully_recorded(ctx: PeriodContext, day: date) -> bool:
    """Whether retained activity history spans the whole local day."""
    coverage = ctx.inputs.activity_coverage
    if coverage is None or coverage.start is None or coverage.end is None:
        return False
    zone = ctx.period.zone
    return coverage.start <= datetime.combine(day, time.min, zone) and (
        coverage.end >= datetime.combine(day + timedelta(days=1), time.min, zone)
    )


def _daily_means(stats: list[Statistic]) -> dict[str, float]:
    """Average the sensors' daily means in °C, using only days with enough hours."""
    means: dict[str, list[float]] = {}
    for item in stats:
        for day, (total, hours) in item.days.items():
            if hours >= MIN_DAY_HOURS:
                means.setdefault(day, []).append(_celsius(total / hours, item.unit))
    return {day: sum(values) / len(values) for day, values in means.items()}


def _prior_hottest(prior: list[Statistic]) -> tuple[float, dict[str, Any]] | None:
    """Find the hottest daily mean a year earlier, on the same terms as this year's."""
    if not all(_plausible(item) for item in prior) or not (means := _daily_means(prior)):
        return None
    day = min(means, key=lambda key: (-means[key], key))
    return means[day], {"comparison_date": day}


def hottest_day(ctx: PeriodContext) -> list[Fact]:
    """Find the local date with the highest daily mean across selected outdoor sensors."""
    stats = [
        item
        for sid, item in ctx.inputs.statistics.items()
        if ctx.inputs.temperature_places.get(sid) == "outdoor"
        and item.kind == "temperature"
        and _plausible(item)
        and item.days
    ]
    means = _daily_means(stats)
    if not means:
        return []
    day = min(means, key=lambda key: (-means[key], key))
    when = date.fromisoformat(day)
    details: dict[str, Any] = {
        "date": day,
        "sensors": sum(item.days.get(day, (0.0, 0))[1] >= MIN_DAY_HOURS for item in stats),
        "method": "Mean of hourly outdoor statistics for each local day, averaged across "
        f"your selected outdoor sensors. Days with fewer than {MIN_DAY_HOURS} recorded "
        "hours are skipped.",
    }
    sources: tuple[str, ...] = ("S1", "S5")
    changes = sum(item.days.get(day, 0) for item in ctx.inputs.activity.values())
    # A day with no history, or only part of one, says nothing about how busy home was.
    if (
        Capability.ACTIVITY in ctx.inputs.capabilities
        and changes > 0
        and _fully_recorded(ctx, when)
    ):
        details["changes"] = changes
        sources = (*sources, *ctx.inputs.activity_sources)
    fact = _fact(
        ctx,
        "hottest_day",
        round(means[day], 6),
        "°C",
        f"Your hottest day: {when:%A}, {when:%B} {when.day}",
        stats,
        sources=sources,
        **details,
    )
    return [compare(ctx, fact, stats, _prior_hottest)]


TEMPERATURE_INSIGHTS = (
    HomeInsight(
        "indoor_temperature_extremes",
        "comfort",
        frozenset({Capability.STATISTICS}),
        indoor_extremes,
    ),
    HomeInsight(
        "outdoor_temperature_extremes",
        "comfort",
        frozenset({Capability.STATISTICS}),
        outdoor_extremes,
    ),
    HomeInsight("hottest_day", "comfort", frozenset({Capability.STATISTICS}), hottest_day),
)
