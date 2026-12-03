"""Household presence facts retain the limits of tracked, known person observations."""

from __future__ import annotations

from custom_components.ha_wrapped.engine.types import Capability, Fact, PeriodContext

from .home import HomeInsight


def days_someone_home(ctx: PeriodContext) -> list[Fact]:
    """Count the union of local dates with at least one eligible recorded home interval."""
    data = ctx.inputs.household
    if data is None or data.coverage is None:
        return []
    days: set[str] = set().union(*data.home_days.values())
    if not days:
        return []
    return [
        Fact(
            "days_someone_home",
            len(days),
            "days",
            None,
            "Days a tracked person was recorded home",
            ctx.period,
            data.sources,
            data.coverage,
            {
                "method": "A local date counts once when any eligible person "
                "has a known home interval. "
                "Partial days can qualify; absent observations do not prove absence."
            },
        )
    ]


def all_tracked_away(ctx: PeriodContext) -> list[Fact]:
    """Require simultaneous known-away states for every member of the current roster."""
    data = ctx.inputs.household
    if data is None or data.coverage is None or not data.away_eligible or data.away_seconds <= 0:
        return []
    return [
        Fact(
            "all_tracked_away",
            data.away_seconds / 3600,
            "hours",
            None,
            "Hours all tracked people were recorded away",
            ctx.period,
            data.sources,
            data.coverage,
            {
                "known_hours": data.known_seconds / 3600,
                "method": "Only simultaneous known-away intervals for every current "
                "tracked person count. Unknown states, missing sources, recording gaps "
                "and excluded people cannot prove all-away. This is a presence-based "
                "empty-house estimate; guests and untracked people are not measured.",
            },
        )
    ]


HOUSEHOLD_INSIGHTS = (
    HomeInsight(
        "days_someone_home",
        "presence",
        frozenset({Capability.HOUSEHOLD_PRESENCE}),
        days_someone_home,
    ),
    HomeInsight(
        "all_tracked_away", "presence", frozenset({Capability.HOUSEHOLD_PRESENCE}), all_tracked_away
    ),
)
