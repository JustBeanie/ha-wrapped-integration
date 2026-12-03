"""Indoor/outdoor extrema require explicitly selected sensors, never guessed locations."""

from __future__ import annotations

from datetime import datetime
from typing import cast
from zoneinfo import ZoneInfo

from custom_components.ha_wrapped.engine.types import Capability, Fact, PeriodContext

from .home import HomeInsight, _celsius, _fact


def temperature_extremes(ctx: PeriodContext, place: str) -> list[Fact]:
    """Compare selected sensors with valid extrema and local dates in a common unit."""
    stats = [
        item
        for sid, item in ctx.inputs.statistics.items()
        if ctx.inputs.temperature_places.get(sid) == place
        and item.kind == "temperature"
        and item.minimum is not None
        and item.maximum is not None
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
    zone = ZoneInfo(ctx.period.timezone)
    return [
        _fact(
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
    ]


def indoor_extremes(ctx: PeriodContext) -> list[Fact]:
    """Compute indoor readings only from the user's selected indoor sensors."""
    return temperature_extremes(ctx, "indoor")


def outdoor_extremes(ctx: PeriodContext) -> list[Fact]:
    """Compute outdoor readings only from the user's selected outdoor sensors."""
    return temperature_extremes(ctx, "outdoor")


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
)
