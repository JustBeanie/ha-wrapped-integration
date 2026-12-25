"""Personal claims over pre-scoped inputs; never infer attendance or ownership."""

from __future__ import annotations

from datetime import date
from statistics import median
from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    Fact,
    PeriodContext,
    Skip,
)

from .home import HomeInsight, compare, statistics_coverage

SATURDAY = 5


def _owned(ctx: PeriodContext, coverage: Coverage | None) -> bool:
    """Whether `_fact` would show a value here, so an empty count is the real reason."""
    return ctx.scope == "user" and bool(ctx.user_id) and coverage is not None


def _fact(
    ctx: PeriodContext,
    insight_id: str,
    value: float,
    unit: str,
    label: str,
    *,
    coverage: Coverage | None = None,
    sources: tuple[str, ...] | None = None,
    subject: str | None = None,
    allow_zero: bool = False,
    **details: Any,
) -> list[Fact]:
    coverage = coverage or ctx.inputs.activity_coverage
    if (
        coverage is None
        or not _owned(ctx, coverage)
        or value < 0
        or (value == 0 and not allow_zero)
    ):
        return []
    return [
        Fact(
            insight_id,
            value,
            unit,
            subject,
            label,
            ctx.period,
            sources or ctx.inputs.activity_sources or ("S3", "S4"),
            coverage,
            details,
        )
    ]


def my_actions(ctx: PeriodContext) -> list[Fact]:
    """Count only direct or resolved script-root actions attributed to this user."""
    return _fact(
        ctx,
        "my_actions",
        sum(item.changes for item in ctx.inputs.activity.values()),
        "changes",
        "Changes attributed to you",
        hours={
            str(hour): sum(item.hours.get(hour, 0) for item in ctx.inputs.activity.values())
            for hour in range(24)
        },
        observed_days=len(ctx.inputs.action_days),
        climate_actions=sum(
            item.changes
            for item in ctx.inputs.activity.values()
            if item.entity_id.startswith("climate.")
        ),
    )


def my_favourite_entity(ctx: PeriodContext) -> list[Fact]:
    """Rank this user's known entity changes without borrowing household activity."""
    items = sorted(
        (item for item in ctx.inputs.activity.values() if item.changes),
        key=lambda item: (-item.changes, item.entity_id),
    )[:5]
    return _fact(
        ctx,
        "my_favourite_entity",
        items[0].changes if items else 0,
        "changes",
        "The entities you changed most",
        ranking=[
            {
                "label": ctx.name(item.entity_id, item.name),
                "value": item.changes,
                "subject": item.entity_id,
            }
            for item in items
        ],
    )


def my_room(ctx: PeriodContext) -> list[Fact]:
    """Map already-authorized entity actions using current area metadata."""
    counts: dict[str, int] = {}
    for entity_id, item in ctx.inputs.activity.items():
        if room := ctx.inputs.rooms.get(entity_id):
            counts[room] = counts.get(room, 0) + item.changes
    ranked = sorted(counts.items(), key=lambda row: (-row[1], row[0]))[:5]
    return _fact(
        ctx,
        "my_room",
        ranked[0][1] if ranked else 0,
        "changes",
        "Your busiest recorded rooms",
        ranking=[{"label": name, "value": value} for name, value in ranked],
        note="Only actions with current area metadata are included.",
    )


def _action_time(ctx: PeriodContext, column: int, insight_id: str, label: str) -> list[Fact]:
    values = []
    for bounds in ctx.inputs.action_days.values():
        local = dt_util.utc_from_timestamp(bounds[column]).astimezone(ctx.period.zone)
        values.append(local.hour * 60 + local.minute + local.second / 60)
    if not values:
        return []
    minutes = float(median(values))
    return _fact(
        ctx,
        insight_id,
        minutes,
        "minutes after midnight",
        label,
        allow_zero=True,
        display_value=f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}",
        recorded_days=len(values),
        timezone=ctx.period.timezone,
    )


def my_first_action(ctx: PeriodContext) -> list[Fact]:
    """Median first action per observed local day, never an average of every action."""
    return _action_time(ctx, 0, "my_first_action", "Your typical first action of the day")


def my_last_action(ctx: PeriodContext) -> list[Fact]:
    """Median latest action per observed local day, retaining the home's timezone."""
    return _action_time(ctx, 1, "my_last_action", "Your typical last action of the day")


def my_weekday(ctx: PeriodContext) -> list[Fact]:
    """Aggregate this user's changes by local weekday, with deterministic tie breaks."""
    counts = [0] * 7
    for item in ctx.inputs.activity.values():
        for day, count in item.days.items():
            counts[date.fromisoformat(day).weekday()] += count
    weekday = max(range(7), key=lambda value: (counts[value], -value))
    names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    return _fact(
        ctx,
        "my_weekday",
        counts[weekday],
        "changes",
        f"Your busiest recorded weekday: {names[weekday]}",
        weekdays=[
            {"label": name, "value": value} for name, value in zip(names, counts, strict=True)
        ],
    )


def my_weekend(ctx: PeriodContext) -> list[Fact]:
    """Weekend share of this user's actions; only local dates with actions are averaged."""
    totals = {True: 0, False: 0}
    days: dict[bool, set[str]] = {True: set(), False: set()}
    for item in ctx.inputs.activity.values():
        for day, count in item.days.items():
            weekend = date.fromisoformat(day).weekday() >= SATURDAY
            totals[weekend] += count
            if count:
                days[weekend].add(day)
    if not days[True] and not days[False]:
        return []
    if not days[True] or not days[False]:
        raise Skip("weekend_one_side_unobserved")  # A share would claim a zero.
    return _fact(
        ctx,
        "my_weekend",
        100 * totals[True] / (totals[True] + totals[False]),
        "%",
        "Your share of changes on weekends",
        weekend_changes=totals[True],
        weekday_changes=totals[False],
        weekend_days=len(days[True]),
        weekday_days=len(days[False]),
        weekend_per_day=totals[True] / len(days[True]),
        weekday_per_day=totals[False] / len(days[False]),
        note="Local dates decide weekends; averages use only days with recorded actions.",
    )


def my_door_dash(ctx: PeriodContext) -> list[Fact]:
    """Observed away->home arrivals of this user's own person; gaps never bridge a stay."""
    data = ctx.inputs.presence
    if data is None:
        return []
    if not data.arrivals_known:
        raise Skip("arrivals_not_tracked")
    if not data.arrivals and _owned(ctx, data.coverage or ctx.inputs.activity_coverage):
        raise Skip("no_arrivals")
    hours = data.arrival_hours
    extra: dict[str, Any] = {}
    if hours:
        extra["busiest_arrival_hour"] = int(min(hours, key=lambda hour: (-hours[hour], int(hour))))
    if data.fastest_turnaround is not None:
        extra["fastest_turnaround_minutes"] = data.fastest_turnaround / 60
    return _fact(
        ctx,
        "my_door_dash",
        data.arrivals,
        "arrivals",
        "Times you came home",
        coverage=data.coverage,
        sources=ctx.inputs.presence_sources or ("S3.history",),
        subject=data.entity_id if len(data.entity_ids) <= 1 else None,
        source_entities=sorted(data.entity_ids or {data.entity_id}),
        **extra,
        note="Only observed away-to-home changes count; stays under a minute are ignored.",
    )


def _longest_streak(days: set[str]) -> int:
    ordered = sorted(date.fromisoformat(day) for day in days)
    best = run = 0
    for index, day in enumerate(ordered):
        run = run + 1 if index and (day - ordered[index - 1]).days == 1 else 1
        best = max(best, run)
    return best


def my_checklist_champion(ctx: PeriodContext) -> list[Fact]:
    """Completions across the user's selected lists, counts and dates only, never titles."""
    lists = [ctx.inputs.todos[key] for key in sorted(ctx.inputs.todos)]
    if not lists:
        return []
    if not any(item.count for item in lists) and _owned(ctx, lists[0].coverage):
        raise Skip("no_tasks_completed")
    days = set().union(*(item.days for item in lists))
    return _fact(
        ctx,
        "my_checklist_champion",
        sum(item.count for item in lists),
        "tasks",
        "To-do items you completed",
        coverage=lists[0].coverage,
        sources=("S11",),
        longest_streak=_longest_streak(days),
        active_days=len(days),
        lists=len(lists),
    )


def _presence(
    ctx: PeriodContext, insight_id: str, *, home: bool = True, days: bool = False
) -> list[Fact]:
    data = ctx.inputs.presence
    if data is None:
        return []
    if days:
        value = float(len(data.home_days if home else data.away_days))
        label = "Days with recorded home presence" if home else "Days with recorded away presence"
    else:
        value = (
            data.seconds.get("home", 0)
            if home
            else sum(seconds for zone, seconds in data.seconds.items() if zone != "home")
        ) / 3600
        label = "Your recorded time at home" if home else "Your recorded time away"
    return _fact(
        ctx,
        insight_id,
        value,
        "days" if days else "hours",
        label,
        coverage=data.coverage,
        sources=ctx.inputs.presence_sources or ("S3.history",),
        subject=data.entity_id if len(data.entity_ids) <= 1 else None,
        source_entities=sorted(data.entity_ids or {data.entity_id}),
        note="A day may include both home and away presence.",
        known_hours=sum(data.seconds.values()) / 3600,
    )


def my_home_time(ctx: PeriodContext) -> list[Fact]:
    """Use one proven primary person/tracker; duplicate devices never double durations."""
    return _presence(ctx, "my_home_time")


def my_away_time(ctx: PeriodContext) -> list[Fact]:
    """Keep unknown intervals out of both home and away totals."""
    return _presence(ctx, "my_away_time", home=False)


def my_days_home(ctx: PeriodContext) -> list[Fact]:
    """Count distinct local dates containing a known home interval."""
    return _presence(ctx, "my_days_home", days=True)


def my_days_away(ctx: PeriodContext) -> list[Fact]:
    """Do not turn an unobserved day into a day away."""
    return _presence(ctx, "my_days_away", days=True, home=False)


def my_zones(ctx: PeriodContext) -> list[Fact]:
    """Zone names and time only; no latitude, longitude or tracker attributes."""
    data = ctx.inputs.presence
    if data is None:
        return []
    zones = sorted(
        (
            (zone, seconds / 3600)
            for zone, seconds in data.seconds.items()
            if zone not in {"home", "not_home"}
        ),
        key=lambda row: (-row[1], row[0]),
    )
    return _fact(
        ctx,
        "my_zones",
        sum(value for _, value in zones),
        "hours",
        "Your recorded time in named zones",
        coverage=data.coverage,
        sources=ctx.inputs.presence_sources or ("S3.history",),
        subject=data.entity_id if len(data.entity_ids) <= 1 else None,
        source_entities=sorted(data.entity_ids or {data.entity_id}),
        ranking=[{"label": name, "value": value} for name, value in zones],
    )


def my_longest_away(ctx: PeriodContext) -> list[Fact]:
    """Label the observed stretch honestly when a trip crosses a retained boundary."""
    data = ctx.inputs.presence
    return (
        []
        if data is None
        else _fact(
            ctx,
            "my_longest_away",
            data.longest_away / 3600,
            "hours",
            "Your longest recorded stretch away",
            coverage=data.coverage,
            sources=ctx.inputs.presence_sources or ("S3.history",),
            subject=data.entity_id if len(data.entity_ids) <= 1 else None,
            source_entities=sorted(data.entity_ids or {data.entity_id}),
        )
    )


def my_steps(ctx: PeriodContext) -> list[Fact]:
    """Report each owned phone/wearable separately; overlapping devices are not summed."""
    return [
        compare(ctx, fact, [item], lambda prior: (prior[0].total, {}))
        for item in ctx.inputs.statistics.values()
        if item.kind == "steps"
        for fact in _fact(
            ctx,
            "my_steps",
            item.total,
            "steps",
            f"Steps reported by {item.name}",
            coverage=statistics_coverage(ctx, [item]),
            sources=("S1", "S10"),
            subject=item.statistic_id,
            monthly=[
                {"label": month, "value": total} for month, total in sorted(item.months.items())
            ],
        )
    ]


def my_phone_activity(ctx: PeriodContext) -> list[Fact]:
    """Present reported phone labels without inferring health or exercise."""
    return [
        fact
        for entity_id, data in sorted(ctx.inputs.phone_activity.items())
        for fact in _fact(
            ctx,
            "my_phone_activity",
            sum(data.seconds.values()) / 3600,
            "hours",
            f"Phone activity reported by {ctx.inputs.source_names.get(entity_id, entity_id)}",
            coverage=data.coverage,
            sources=ctx.inputs.phone_sources or ("S10", "S3.history"),
            subject=entity_id,
            ranking=[
                {"label": name.replace("_", " ").capitalize(), "value": seconds / 3600}
                for name, seconds in sorted(data.seconds.items(), key=lambda row: (-row[1], row[0]))
            ],
        )
    ]


def my_calendar(ctx: PeriodContext) -> list[Fact]:
    """Scheduled event starts do not establish that the user attended."""
    return [
        fact
        for item in ctx.inputs.calendars.values()
        for fact in _fact(
            ctx,
            "my_calendar",
            item.count,
            "events",
            f"Scheduled events on {item.name}",
            coverage=item.coverage,
            sources=("S11",),
            subject=item.entity_id,
        )
    ]


def my_todos(ctx: PeriodContext) -> list[Fact]:
    """Count dated, currently retained completions; never substitute a due date."""
    return [
        fact
        for item in ctx.inputs.todos.values()
        for fact in _fact(
            ctx,
            "my_todos",
            item.count,
            "tasks",
            f"Dated completed tasks on {item.name}",
            coverage=item.coverage,
            sources=("S11",),
            subject=item.entity_id,
        )
    ]


def my_manual_share(ctx: PeriodContext) -> list[Fact]:
    """Publish only anonymous totals after every participating actor's consent."""
    if ctx.inputs.manual_share is None:
        return []
    own, total = ctx.inputs.manual_share
    return _fact(
        ctx,
        "my_manual_share",
        100 * own / total,
        "%",
        "Your share of recorded household manual changes",
        allow_zero=True,
        own_changes=own,
        household_changes=total,
        note="Every participating user enabled this comparison; "
        "unresolved actors suppress the comparison.",
    )


class PersonalInsight(HomeInsight):
    """Use the shared renderers with meaningful clock-time and zone presentations."""

    def render(self, fact: Fact) -> dict[str, Any]:
        """Keep the numeric fact auditable while rendering local time as HH:MM."""
        card = super().render(fact)
        if "display_value" in fact.details:
            card.update(
                display_value=fact.details["display_value"],
                display_unit="",
                subline=fact.period.timezone,
            )
        if self.id == "my_zones":
            card["visual"] = "zone_list"
        if "weekdays" in fact.details:
            card.update(visual="heat_strip", data=fact.details["weekdays"])
        return card


PERSONAL_INSIGHTS = tuple(
    PersonalInsight(name, category, frozenset({capability}), build, scope="user")
    for name, category, capability, build in (
        ("my_actions", "activity", Capability.ACTIVITY, my_actions),
        ("my_favourite_entity", "activity", Capability.ACTIVITY, my_favourite_entity),
        ("my_room", "activity", Capability.ACTIVITY, my_room),
        ("my_first_action", "activity", Capability.ACTIVITY, my_first_action),
        ("my_last_action", "activity", Capability.ACTIVITY, my_last_action),
        ("my_weekday", "activity", Capability.ACTIVITY, my_weekday),
        ("my_weekend", "activity", Capability.ACTIVITY, my_weekend),
        ("my_home_time", "presence", Capability.PRESENCE, my_home_time),
        ("my_away_time", "presence", Capability.PRESENCE, my_away_time),
        ("my_days_home", "presence", Capability.PRESENCE, my_days_home),
        ("my_days_away", "presence", Capability.PRESENCE, my_days_away),
        ("my_zones", "presence", Capability.PRESENCE, my_zones),
        ("my_longest_away", "presence", Capability.PRESENCE, my_longest_away),
        ("my_door_dash", "presence", Capability.PRESENCE, my_door_dash),
        ("my_steps", "health", Capability.STATISTICS, my_steps),
        ("my_phone_activity", "health", Capability.PHONE, my_phone_activity),
        ("my_calendar", "chores", Capability.CALENDAR, my_calendar),
        ("my_todos", "chores", Capability.TODO, my_todos),
        ("my_checklist_champion", "chores", Capability.TODO, my_checklist_champion),
        ("my_manual_share", "social", Capability.MANUAL_SHARE, my_manual_share),
    )
)
