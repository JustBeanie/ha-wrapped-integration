"""Additional Home cards with explicitly bounded observations and source semantics."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import heapq
from typing import Any

from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    Fact,
    PeriodContext,
    Skip,
)

from .activity import _fact as activity_fact, _ranked_entities, merge_by_device
from .home import (
    ENERGY_FACTORS,
    PLACEHOLDER_YEAR,
    HomeInsight,
    _fact as statistic_fact,
    _inventory,
    _plausible,
    compare,
    prior_extremes,
)


def _partial_days(ctx: PeriodContext) -> set[str]:
    """Local dates the observed window only partly covers, such as today."""
    coverage = ctx.inputs.activity_coverage
    if coverage is None:
        return set()
    zone = ctx.period.zone
    edges: set[str] = set()
    for moment in (coverage.start, coverage.end):
        if moment is not None and (local := moment.astimezone(zone)).time() != time(0):
            edges.add(local.date().isoformat())
    return edges


def quietest_day(ctx: PeriodContext) -> list[Fact]:
    """Choose among fully observed days; absent and partial days never count as quiet."""
    days: dict[str, int] = {}
    for item in ctx.inputs.activity.values():
        for day, count in item.days.items():
            days[day] = days.get(day, 0) + count
    for day in _partial_days(ctx):
        days.pop(day, None)
    if not days:
        return []
    day = min(days, key=lambda key: (days[key], key))
    when = date.fromisoformat(day)
    return activity_fact(
        ctx,
        "quietest_day",
        days[day],
        "changes",
        f"Your quietest day: {when:%A}, {when:%B} {when.day}",
        observed_day=day,
        method="Only fully observed days with recorded eligible changes are compared.",
    )


def motion_per_area(ctx: PeriodContext) -> list[Fact]:
    """Count motion sensor rising edges in currently assigned areas, not unique visits."""
    counts: dict[str, int] = {}
    for item in ctx.inputs.activity.values():
        area = ctx.inputs.rooms.get(item.entity_id)
        if area and item.entity_id.startswith("binary_sensor.") and item.device_class == "motion":
            counts[area] = counts.get(area, 0) + item.opened
    ranking = [
        {"label": area, "value": count}
        for area, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
        if count > 0
    ][:5]
    return activity_fact(
        ctx,
        "motion_per_area",
        sum(counts.values()),
        "detections",
        "Recorded motion by area",
        ranking=ranking,
        method="Sensor activations using current area assignments; "
        "overlapping sensors may count the same movement.",
    )


def media_sources(ctx: PeriodContext) -> list[Fact]:
    """Compare app/source playing time separately for each player, without media titles."""
    rows = sorted(
        (
            (item.entity_id, item.name, seconds / 3600, name)
            for item in ctx.inputs.activity.values()
            if item.entity_id.startswith("media_player.") and not item.media_incomplete
            for name, seconds in item.media_sources.items()
            if seconds > 0
        ),
        key=lambda row: (-row[2], row[0], row[3]),
    )
    ranking = merge_by_device(ctx, rows)
    return activity_fact(
        ctx,
        "media_sources",
        ranking[0]["value"] if ranking else 0,
        "hours",
        "Your most-played recorded app or source",
        ranking=ranking[:5],
        method="App name, otherwise source, while playing; "
        "missing labels and recording gaps are omitted.",
    )


def heating_cooling_hours(ctx: PeriodContext) -> list[Fact]:
    """Add reported heating and cooling time; idle, off and unknown actions never count."""
    totals = {
        action: sum(
            item.seconds.get(action, 0.0)
            for item in ctx.inputs.activity.values()
            if item.entity_id.startswith("climate.")
        )
        / 3600
        for action in ("heating", "cooling")
    }
    return activity_fact(
        ctx,
        "heating_cooling_hours",
        sum(totals.values()),
        "hours",
        "Recorded heating and cooling hours",
        ranking=[
            {"label": action.capitalize(), "value": hours}
            for action, hours in sorted(totals.items(), key=lambda row: (-row[1], row[0]))
            if hours > 0
        ],
        heating_hours=totals["heating"],
        cooling_hours=totals["cooling"],
        method="Time thermostats reported an HVAC action of heating or cooling, summed "
        "across thermostats. Idle, off, fan-only and unknown time is excluded.",
    )


def automation_cadence(ctx: PeriodContext) -> list[Fact]:
    """Report the highest observed daily trigger count, without claiming reliability."""
    days = ctx.inputs.event_days.get("automation_triggered", {})
    # Only the top five are shown; a year of automations is tens of thousands of
    # entity-days, so keep the best tuples instead of sorting a dict per day.
    top = heapq.nsmallest(
        5,
        (
            (-count, entity_id, day)
            for entity_id, counts in days.items()
            for day, count in counts.items()
            if count > 0
        ),
    )
    ranking: list[dict[str, Any]] = [
        {
            "label": f"{ctx.name(entity_id)}: {day}",
            "subject": entity_id,
            "value": -count,
            "day": day,
        }
        for count, entity_id, day in top
    ]
    return activity_fact(
        ctx,
        "automation_cadence",
        ranking[0]["value"] if ranking else 0,
        "triggers/day",
        "Your busiest recorded automation day",
        sources=ctx.inputs.event_sources,
        ranking=ranking[:5],
        method="Observed daily triggers measure cadence, not successful completion or reliability.",
    )


MIN_ACTIVE_DAYS = 7
"""An automation must trigger on at least a week of days to be ranked as steady or noisy."""


def _automation_days(ctx: PeriodContext) -> dict[str, dict[str, int]]:
    """Automations active on a week of days; Skip says so when triggers exist but none qualify."""
    triggered = ctx.inputs.event_days.get("automation_triggered", {})
    days = {
        entity_id: active
        for entity_id, counts in triggered.items()
        if len(active := {day: count for day, count in counts.items() if count > 0})
        >= MIN_ACTIVE_DAYS
    }
    if (
        not days
        and ctx.inputs.activity_coverage is not None
        and any(count > 0 for counts in triggered.values() for count in counts.values())
    ):
        raise Skip("automation_too_few_days")
    return days


def automation_steadiest(ctx: PeriodContext) -> list[Fact]:
    """Rank automations by how many observed days they triggered on, never by success."""
    top = heapq.nsmallest(
        5,
        (
            (-len(active), -sum(active.values()), entity_id)
            for entity_id, active in _automation_days(ctx).items()
        ),
    )
    ranking: list[dict[str, Any]] = [
        {"label": ctx.name(entity_id), "subject": entity_id, "value": -days, "triggers": -total}
        for days, total, entity_id in top
    ]
    return activity_fact(
        ctx,
        "automation_steadiest",
        ranking[0]["value"] if ranking else 0,
        "days",
        "Your steadiest automation",
        sources=ctx.inputs.event_sources,
        ranking=ranking,
        method="Days with at least one recorded trigger. Triggers show an automation ran, "
        "not that it succeeded; automations active on fewer than 7 days are not ranked.",
    )


def automation_noisiest(ctx: PeriodContext) -> list[Fact]:
    """Rank automations by triggers per active day, so one busy burst cannot win."""
    top = heapq.nsmallest(
        5,
        (
            (-round(sum(active.values()) / len(active), 1), -len(active), entity_id)
            for entity_id, active in _automation_days(ctx).items()
        ),
    )
    ranking: list[dict[str, Any]] = [
        {"label": ctx.name(entity_id), "subject": entity_id, "value": -rate, "days": -days}
        for rate, days, entity_id in top
    ]
    return activity_fact(
        ctx,
        "automation_noisiest",
        ranking[0]["value"] if ranking else 0,
        "triggers/day",
        "Your chattiest automation",
        sources=ctx.inputs.event_sources,
        ranking=ranking,
        method="Mean recorded triggers per day on which the automation triggered at all; "
        "automations active on fewer than 7 days are not ranked.",
    )


def _longest_streak(days: dict[str, int]) -> tuple[int, date] | None:
    """Longest run of consecutive local dates with a trigger; ties keep the earlier start."""
    best: tuple[int, date] | None = None
    start = previous = date.min
    for day in sorted(date.fromisoformat(key) for key, count in days.items() if count > 0):
        if (day - previous).days != 1:
            start = day
        previous = day
        length = (day - start).days + 1
        if best is None or length > best[0]:
            best = (length, start)
    return best


def automation_streak(ctx: PeriodContext) -> list[Fact]:
    """Rank automations by their longest run of consecutive days with a recorded trigger."""
    streaks: list[tuple[int, date, str]] = []
    for entity_id, counts in ctx.inputs.event_days.get("automation_triggered", {}).items():
        best = _longest_streak(counts)
        if best is not None and best[0] >= MIN_ACTIVE_DAYS:
            streaks.append((*best, entity_id))
    streaks.sort(key=lambda row: (-row[0], row[1], row[2]))
    ranking: list[dict[str, Any]] = [
        {
            "label": ctx.name(entity_id),
            "subject": entity_id,
            "value": length,
            "start": start.isoformat(),
            "end": (start + timedelta(days=length - 1)).isoformat(),
        }
        for length, start, entity_id in streaks[:5]
    ]
    return activity_fact(
        ctx,
        "automation_streak",
        ranking[0]["value"] if ranking else 0,
        "days",
        "Your longest automation streak",
        sources=ctx.inputs.event_sources,
        ranking=ranking,
        method="Consecutive local days with at least one recorded trigger; a day without one "
        "ends the streak, and streaks shorter than 7 days are not ranked.",
    )


def lights_on_hours(ctx: PeriodContext) -> list[Fact]:
    """Sum recorded light on-time per current area; unassigned lights are left out."""
    hours: dict[str, float] = {}
    for item in ctx.inputs.activity.values():
        area = ctx.inputs.rooms.get(item.entity_id)
        if area and item.entity_id.startswith("light.") and item.seconds.get("on", 0) > 0:
            hours[area] = hours.get(area, 0.0) + item.seconds["on"] / 3600
    ranking: list[dict[str, Any]] = [
        {"label": area, "value": value}
        for area, value in sorted(hours.items(), key=lambda x: (-x[1], x[0]))
    ][:5]
    return activity_fact(
        ctx,
        "lights_on_hours",
        ranking[0]["value"] if ranking else 0,
        "hours",
        "Lights-on hours by room",
        ranking=ranking,
        method="Recorded on-time of each room's lights, added together, so two lamps on "
        "for an hour count two hours. Recording gaps and unassigned lights are left out.",
    )


def biggest_energy_month(ctx: PeriodContext) -> list[Fact]:
    """Compare monthly import deltas, or separate meters without household preferences."""
    stats = ctx.inputs.statistics
    ids = ctx.inputs.energy.get("import", ())
    if ids and any(sid not in stats or stats[sid].kind != "energy" for sid in ids):
        raise Skip("import_meters_missing")
    groups = (
        [("Grid import", [stats[sid] for sid in ids])]
        if ids
        else [(item.name, [item]) for item in stats.values() if item.kind == "energy"]
        if not ctx.inputs.energy
        else []
    )
    facts = []
    for name, items in groups:
        months: dict[str, float] = {}
        for item in items:
            for month, value in item.months.items():
                months[month] = months.get(month, 0) + value * ENERGY_FACTORS[item.unit]
        if not months:
            continue
        month = min(months, key=lambda key: (-months[key], key))
        if months[month] > 0:
            facts.append(
                statistic_fact(
                    ctx,
                    "biggest_energy_month",
                    months[month],
                    "kWh",
                    f"{name}: biggest observed month, {month}",
                    items,
                    sources=("S1", "S6") if ids else ("S1",),
                    month=month,
                    method="Observed monthly consumption; missing hours are not extrapolated.",
                )
            )
    return facts


def peak_power(ctx: PeriodContext) -> list[Fact]:
    """Keep each meter's largest hourly maximum, without adding nonsimultaneous peaks."""
    return [
        statistic_fact(
            ctx,
            "peak_power",
            item.maximum,
            item.unit,
            f"Biggest power spike: {item.name}",
            [item],
            hour=item.maximum_at.astimezone(ctx.period.zone).isoformat(),
            method="Maximum recorded within this hour; statistics do not retain the exact instant.",
        )
        for item in ctx.inputs.statistics.values()
        if item.kind == "power"
        and item.maximum is not None
        and item.maximum > 0
        and item.maximum_at
    ]


def utility_totals(ctx: PeriodContext) -> list[Fact]:
    """Use complete configured gas/water groups, never guess from meter names."""
    facts = []
    for group in ("gas", "water"):
        ids = ctx.inputs.energy.get(group, ())
        if not ids or any(sid not in ctx.inputs.statistics for sid in ids):
            continue
        stats = [ctx.inputs.statistics[sid] for sid in ids]
        units = {item.unit for item in stats}
        kinds = {"volume"} if group == "water" else {"energy", "volume"}
        if len(units) != 1 or any(item.kind not in kinds for item in stats):
            continue
        value = sum(item.total for item in stats)
        if value > 0:
            fact = statistic_fact(
                ctx,
                "utility_totals",
                value,
                stats[0].unit,
                f"Recorded {group} consumption",
                stats,
                sources=("S1", "S6"),
                group=group,
            )
            facts.append(
                compare(ctx, fact, stats, lambda prior: (sum(item.total for item in prior), {}))
            )
    return facts


def room_temperature_extremes(ctx: PeriodContext) -> list[Fact]:
    """Use only area-configured temperature sensors as room evidence."""
    facts = []
    for sid, area in ctx.inputs.area_temperatures.items():
        item = ctx.inputs.statistics.get(sid)
        if (
            item is None
            or item.kind != "temperature"
            or item.minimum is None
            or item.maximum is None
            or not item.minimum_at
            or not item.maximum_at
            or not _plausible(item)
        ):
            continue
        fact = statistic_fact(
            ctx,
            "room_temperature_extremes",
            item.maximum,
            item.unit,
            f"{area}: recorded temperature extremes",
            [item],
            minimum=item.minimum,
            maximum=item.maximum,
            minimum_date=item.minimum_at.astimezone(ctx.period.zone).date().isoformat(),
            maximum_date=item.maximum_at.astimezone(ctx.period.zone).date().isoformat(),
            method="Current area temperature sensor; indoor/outdoor placement is not inferred.",
        )
        facts.append(compare(ctx, fact, [item], prior_extremes))
    return facts


def areas_created(ctx: PeriodContext) -> list[Fact]:
    """Count retained area creation dates with the same placeholder checks as devices."""
    return _inventory(ctx, "areas_created", ctx.inputs.areas, "Areas created", "S5")


FIRSTS = (
    ("devices", "Devices", "first added"),
    ("integrations", "Integrations", "first added"),
    ("areas", "Areas", "first created"),
)


def home_firsts(ctx: PeriodContext) -> list[Fact]:
    """Date the first retained device, integration and area of the period, locally."""
    rows: list[dict[str, Any]] = []
    earliest: list[datetime] = []
    for kind, noun, verb in FIRSTS:
        dates: tuple[datetime, ...] = getattr(ctx.inputs, kind)
        inside = sorted(
            moment
            for moment in dates
            if moment.year > PLACEHOLDER_YEAR and ctx.period.start <= moment < ctx.period.end
        )
        if not inside:
            continue
        when = inside[0].astimezone(ctx.period.zone).date()
        earliest.append(inside[0])
        rows.append(
            {
                "label": f"{noun}: {verb} {when:%B} {when.day}",
                "value": len(inside),
                "kind": kind,
                "date": when.isoformat(),
            }
        )
    if not rows:
        return []
    return [
        Fact(
            "home_firsts",
            float(sum(row["value"] for row in rows)),
            "added",
            None,
            "Your home's firsts",
            ctx.period,
            ("S5",),
            Coverage(
                min(earliest),
                ctx.period.end,
                None,
                "Retained inventory only; deleted records and earlier activity may be missing.",
            ),
            {
                "ranking": rows,
                "method": "Earliest retained creation date of each kind in the period; "
                "placeholder 1970 dates and excluded devices, integrations and areas are "
                "ignored. Each row's number is how many of that kind were added.",
            },
        )
    ]


def updates_installed(ctx: PeriodContext) -> list[Fact]:
    """Count installs proven by a changed installed version; skipped updates never count."""
    counts = {key: value for key, value in ctx.inputs.updates_installed.items() if value > 0}
    if ctx.inputs.updates_coverage is None or not counts:
        return []
    top = heapq.nsmallest(5, ((-count, entity_id) for entity_id, count in counts.items()))
    return [
        Fact(
            "updates_installed",
            float(sum(counts.values())),
            "updates",
            None,
            "Updates installed",
            ctx.period,
            ("S9", "S3"),
            ctx.inputs.updates_coverage,
            {
                "ranking": [
                    {"label": ctx.name(entity_id), "subject": entity_id, "value": -count}
                    for count, entity_id in top
                ],
                "method": "Update entities turning off while their installed version changed. "
                "Skipped updates keep the installed version and are not counted; only history "
                "inside the recorder's purge window is read.",
            },
        )
    ]


def recording_time(ctx: PeriodContext) -> list[Fact]:
    """Expose verified recorder sessions as a conservative running-time lower bound."""
    if ctx.inputs.uptime_coverage is None or ctx.inputs.uptime_seconds <= 0:
        return []
    return [
        Fact(
            "recording_time",
            ctx.inputs.uptime_seconds / 3600,
            "hours",
            None,
            "Verified Home Assistant recording time",
            ctx.period,
            ctx.inputs.uptime_sources,
            ctx.inputs.uptime_coverage,
            {
                "method": "Recording sessions only; crashed sessions and gaps are omitted. "
                "Host uptime is not measured."
            },
        )
    ]


def vacuum_runs(ctx: PeriodContext) -> list[Fact]:
    """Count starts from idle/docked states; pause/resume is not another run."""
    return _ranked_entities(
        ctx,
        "vacuum_runs",
        "Recorded vacuum cleaning starts",
        "starts",
        predicate=lambda item: item.entity_id.startswith("vacuum.") and item.cleaning_complete,
        value=lambda item: item.cleaning_starts,
    )


def vacuum_area(ctx: PeriodContext) -> list[Fact]:
    """Use cumulative area meters proven to share a device with an eligible vacuum."""
    return [
        statistic_fact(
            ctx,
            "vacuum_area",
            item.total,
            item.unit,
            f"{item.name}: recorded cleaning area",
            [item],
            method="Cumulative cleaned-area deltas; repeated passes may cover the same floor. "
            "Last-clean area readings and hourly means are not added together.",
        )
        for item in ctx.inputs.statistics.values()
        if item.kind == "vacuum_area" and item.total > 0
    ]


def doorbell_rings(ctx: PeriodContext) -> list[Fact]:
    """Use the doorbell event device class, without treating button events as rings."""
    return _ranked_entities(
        ctx,
        "doorbell_rings",
        "Recorded doorbell events",
        "events",
        predicate=lambda item: (
            item.entity_id.startswith("event.") and item.device_class == "doorbell"
        ),
        value=lambda item: item.changes,
    )


def coffee_cycles(ctx: PeriodContext) -> list[Fact]:
    """Label coffee-named switch activations as a heuristic, never cups brewed."""
    return _ranked_entities(
        ctx,
        "coffee_cycles",
        "Coffee-labelled switch activations (estimate)",
        "switch-ons",
        predicate=lambda item: (
            item.entity_id.startswith("switch.")
            and "coffee" in f"{item.entity_id} {item.name}".lower()
        ),
        value=lambda item: item.opened,
    )


CATALOGUE_INSIGHTS = tuple(
    HomeInsight(name, category, frozenset({capability}), build)
    for name, category, capability, build in (
        ("quietest_day", "activity", Capability.ACTIVITY, quietest_day),
        ("motion_per_area", "activity", Capability.ACTIVITY, motion_per_area),
        ("media_sources", "media", Capability.ACTIVITY, media_sources),
        ("automation_cadence", "automation", Capability.ACTIVITY, automation_cadence),
        ("automation_steadiest", "automation", Capability.ACTIVITY, automation_steadiest),
        ("automation_noisiest", "automation", Capability.ACTIVITY, automation_noisiest),
        ("automation_streak", "automation", Capability.ACTIVITY, automation_streak),
        ("lights_on_hours", "activity", Capability.ACTIVITY, lights_on_hours),
        ("biggest_energy_month", "energy", Capability.STATISTICS, biggest_energy_month),
        ("peak_power", "energy", Capability.STATISTICS, peak_power),
        ("utility_totals", "energy", Capability.STATISTICS, utility_totals),
        ("room_temperature_extremes", "comfort", Capability.STATISTICS, room_temperature_extremes),
        ("heating_cooling_hours", "comfort", Capability.ACTIVITY, heating_cooling_hours),
        ("areas_created", "devices", Capability.REGISTRIES, areas_created),
        ("home_firsts", "devices", Capability.REGISTRIES, home_firsts),
        ("recording_time", "system", Capability.SYSTEM_HISTORY, recording_time),
        ("updates_installed", "system", Capability.UPDATES, updates_installed),
        ("vacuum_runs", "fun", Capability.ACTIVITY, vacuum_runs),
        ("vacuum_area", "fun", Capability.STATISTICS, vacuum_area),
        ("doorbell_rings", "fun", Capability.ACTIVITY, doorbell_rings),
        ("coffee_cycles", "fun", Capability.ACTIVITY, coffee_cycles),
    )
)
