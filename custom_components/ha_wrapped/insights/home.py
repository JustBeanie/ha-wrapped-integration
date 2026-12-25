"""The first ten Home insights, computed only from declared inputs."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import datetime
import math
from typing import Any, cast

from custom_components.ha_wrapped.engine.archetypes import MIN_COMPARISON_COVERAGE
from custom_components.ha_wrapped.engine.fun import quip
from custom_components.ha_wrapped.engine.redact import share
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    Fact,
    Period,
    PeriodContext,
    Statistic,
)

PLACEHOLDER_YEAR = 1970

# Sources that can't count missing hours are trusted between these two weights, by how much
# of the period they span: a few retained weeks rank below statistics for the whole year.
UNKNOWN_CONFIDENCE = (0.25, 0.5)
COMPARISON_WEIGHT = 1.25

ENERGY_FACTORS = {"Wh": 0.001, "kWh": 1.0, "MWh": 1000.0}
# Physical limits for indoor/outdoor sensors. A reading outside them is a glitch (a CO2
# sensor once reported 21,293 ppm on a real install) and must never become a record.
CO2_MAX_PPM = 10_000
TEMPERATURE_RANGE_C = (-60.0, 70.0)


def display(value: float, unit: str) -> str:
    """Whole numbers stay whole; otherwise keep only the precision the size warrants."""
    if value == int(value) or abs(value) >= 100:  # noqa: PLR2004
        text = f"{value:,.0f}"
    elif abs(value) >= 10:  # noqa: PLR2004
        text = f"{value:,.1f}".removesuffix(".0")
    else:
        text = f"{value:,.2f}".rstrip("0").rstrip(".")
    return text if unit in {"", "count"} else f"{text} {unit}"


def _plausible(item: Statistic) -> bool:
    """Drop a whole sensor whose recorded extremes are physically implausible."""
    low, high = item.minimum, item.maximum
    if low is None or high is None:
        return False
    if item.kind == "co2":
        return 0 <= high <= CO2_MAX_PPM
    if item.kind == "humidity":
        return low >= 0 and high <= 100  # noqa: PLR2004 -- percent
    if item.kind == "temperature":
        minimum, maximum = TEMPERATURE_RANGE_C
        return minimum <= _celsius(low, item.unit) and _celsius(high, item.unit) <= maximum
    return True


def statistics_coverage(ctx: PeriodContext, stats: Iterable[Statistic]) -> Coverage:
    """Use the weakest input's observed hours, including gaps and late installation."""
    items = list(stats)
    hours = (ctx.period.end - ctx.period.start).total_seconds() / 3600
    starts = [item.first for item in items if item.first is not None]
    ends = [item.last for item in items if item.last is not None]
    fraction = min((min(1.0, item.samples / hours) for item in items), default=0.0)
    return Coverage(
        min(starts) if starts else None,
        max(ends) if ends else None,
        fraction,
        "Observed hourly statistics; missing hours are not extrapolated.",
    )


def _fact(  # noqa: PLR0917 -- the common Fact constructor contract
    ctx: PeriodContext,
    insight: str,
    value: float,
    unit: str,
    label: str,
    stats: list[Statistic],
    *,
    sources: tuple[str, ...] = ("S1",),
    **details: Any,
) -> Fact:
    details["statistic_ids"] = sorted({item.statistic_id for item in stats})
    return Fact(
        insight,
        value,
        unit,
        stats[0].statistic_id if len(stats) == 1 else None,
        label,
        ctx.period,
        sources,
        statistics_coverage(ctx, stats),
        details,
    )


def _energy_group(ctx: PeriodContext, group: str) -> list[Statistic]:
    ids = ctx.inputs.energy.get(group, ())
    # Missing configured meters must not silently turn a household total into a partial sum.
    if not ids or any(
        sid not in ctx.inputs.statistics or ctx.inputs.statistics[sid].kind != "energy"
        for sid in ids
    ):
        return []
    return [ctx.inputs.statistics[sid] for sid in ids]


def _kwh(stats: Iterable[Statistic]) -> float:
    return sum(item.total * ENERGY_FACTORS[item.unit] for item in stats)


def _monthly(stats: list[Statistic]) -> list[dict[str, Any]]:
    months = sorted({month for item in stats for month in item.months})
    return [
        {
            "label": month,
            "value": round(
                sum(item.months.get(month, 0) * ENERGY_FACTORS[item.unit] for item in stats), 6
            ),
        }
        for month in months
    ]


def _hours(period: Period) -> float:
    return round((period.end - period.start).total_seconds() / 3600, 6)


def compare(
    ctx: PeriodContext,
    fact: Fact,
    stats: list[Statistic],
    measure: Callable[[list[Statistic]], tuple[float, dict[str, Any]] | None],
) -> Fact:
    """Set a fact against the same window one year earlier, or say why it can't be.

    Every statistic behind the fact needs prior-year data, and both windows must reach the
    comparison coverage. `measure` reduces the prior statistics as the fact did its own.
    """
    prior_period = ctx.inputs.prior_period
    prior = [
        ctx.inputs.prior_statistics[item.statistic_id]
        for item in stats
        if item.statistic_id in ctx.inputs.prior_statistics
    ]
    details = {**fact.details, "comparison_valid": False}
    if prior_period is None or not stats or len(prior) != len(stats):
        details["comparison_reason"] = (
            "No statistics for every source in the same window a year earlier."
        )
        return replace(fact, details=details)
    compared = ctx.inputs.compared_period or ctx.period
    prior_coverage = (
        statistics_coverage(PeriodContext(prior_period, ctx.inputs), prior).fraction or 0.0
    )
    current_coverage = (
        statistics_coverage(PeriodContext(compared, ctx.inputs), stats).fraction or 0.0
    )
    details["comparison_period"] = prior_period.as_dict()
    details["comparison_coverage"] = round(prior_coverage, 6)
    if min(current_coverage, prior_coverage) < MIN_COMPARISON_COVERAGE:
        details["comparison_reason"] = (
            "This period or the same one a year earlier has less than "
            f"{MIN_COMPARISON_COVERAGE:.0%} statistics coverage."
        )
        return replace(fact, details=details)
    if (measured := measure(prior)) is None:
        details["comparison_reason"] = "The readings a year earlier can't be used."
        return replace(fact, details=details)
    value, extra = measured
    details.update(
        extra,
        comparison_valid=True,
        compared_hours=_hours(compared),
        comparison_hours=_hours(prior_period),
    )
    return replace(fact, details=details, comparison=round(value, 6))


def prior_extremes(prior: list[Statistic]) -> tuple[float, dict[str, Any]] | None:
    """Highest and lowest prior-year readings in °C; one implausible sensor voids both."""
    if not all(_plausible(item) for item in prior):
        return None
    high = max(_celsius(cast(float, item.maximum), item.unit) for item in prior)
    low = min(_celsius(cast(float, item.minimum), item.unit) for item in prior)
    return high, {"comparison_minimum": round(low, 6)}


def energy_totals(ctx: PeriodContext) -> list[Fact]:
    """Compute grid/solar totals, or label individual meters without preferences."""
    facts = []
    for group, label in (
        ("import", "Grid electricity imported"),
        ("export", "Electricity exported"),
        ("solar", "Solar electricity produced"),
    ):
        if stats := _energy_group(ctx, group):
            fact = _fact(
                ctx,
                "energy_totals",
                _kwh(stats),
                "kWh",
                label,
                stats,
                sources=("S1", "S6"),
                group=group,
                monthly=_monthly(stats),
            )
            facts.append(compare(ctx, fact, stats, lambda prior: (_kwh(prior), {})))
    if not ctx.inputs.energy:
        facts.extend(
            _fact(
                ctx,
                "energy_totals",
                _kwh([item]),
                "kWh",
                item.name,
                [item],
                group="meter",
                monthly=_monthly([item]),
            )
            for item in ctx.inputs.statistics.values()
            if item.kind == "energy"
        )
    return facts


def self_sufficiency(ctx: PeriodContext) -> list[Fact]:
    """Compute consumption covered without grid import, including net battery storage."""
    if ctx.inputs.incomplete_energy - {"device", "gas", "water"}:
        return []
    grid, solar = _energy_group(ctx, "import"), _energy_group(ctx, "solar")
    exported = _energy_group(ctx, "export")
    # Export and battery storage must be known: do not assume missing flows are zero.
    if not grid or not solar or not exported:
        return []
    charged = _energy_group(ctx, "battery_charge")
    discharged = _energy_group(ctx, "battery_discharge")
    if ctx.inputs.energy.get("battery") and (not charged or not discharged):
        return []
    local = _kwh(solar) + _kwh(discharged) - _kwh(exported) - _kwh(charged)
    consumed = _kwh(grid) + local
    stats = grid + solar + exported + charged + discharged
    coverage = statistics_coverage(ctx, stats)
    windows = {(item.first, item.last, item.samples) for item in stats}
    if consumed <= 0 or local < 0 or len(windows) != 1 or not coverage.fraction:
        return []
    fact = _fact(
        ctx,
        "self_sufficiency",
        min(100.0, 100 * local / consumed),
        "%",
        "Electricity supplied without grid import",
        stats,
    )
    return [
        Fact(
            fact.insight_id,
            fact.value,
            fact.unit,
            None,
            fact.label,
            fact.period,
            ("S1", "S6"),
            fact.coverage,
            fact.details,
        )
    ]


def _own_kwh(ctx: PeriodContext, stats: list[Statistic]) -> dict[str, float]:
    """Each device meter's own use: a parent (a UPS, a power strip) minus meters inside it."""
    own = {item.statistic_id: _kwh([item]) for item in stats}
    for child, parent in ctx.inputs.energy_parents.items():
        if child in own and parent in own:
            own[parent] -= _kwh([ctx.inputs.statistics[child]])
    return own


def top_consumer(ctx: PeriodContext) -> list[Fact]:
    """Compare only configured individual devices in a common energy unit."""
    stats = _energy_group(ctx, "device")
    if not stats:
        return []
    own = _own_kwh(ctx, stats)
    ranked = sorted(
        (item for item in stats if own[item.statistic_id] > 0),
        key=lambda item: (-own[item.statistic_id], item.statistic_id),
    )
    if not ranked:
        return []
    top = ranked[0]
    nested = any(
        child in own and parent in own for child, parent in ctx.inputs.energy_parents.items()
    )
    details: dict[str, Any] = {}
    if nested:
        details["method"] = (
            "Meters measured inside another meter are subtracted from it, as the Energy "
            "dashboard does, so nothing is counted twice."
        )
    return [
        _fact(
            ctx,
            "top_consumer",
            own[top.statistic_id],
            "kWh",
            top.name,
            [top],
            sources=("S1", "S6"),
            ranking=[
                {"label": item.name, "value": round(own[item.statistic_id], 6)}
                for item in ranked[:5]
            ],
            **details,
        )
    ]


def _celsius(value: float, unit: str) -> float:
    if unit == "°F":
        return (value - 32) * 5 / 9
    if unit == "K":
        return value - 273.15
    return value


def temperature_extremes(ctx: PeriodContext) -> list[Fact]:
    """Keep both measured extrema and their local dates without mixing temperature units."""
    if ctx.inputs.temperature_places:
        return []
    stats = [
        item
        for item in ctx.inputs.statistics.values()
        if item.kind == "temperature" and _plausible(item)
    ]
    if not stats:
        return []
    high = max(stats, key=lambda item: _celsius(cast(float, item.maximum), item.unit))
    low = min(stats, key=lambda item: _celsius(cast(float, item.minimum), item.unit))
    tz = ctx.period.zone
    return [
        _fact(
            ctx,
            "temperature_extremes",
            _celsius(cast(float, high.maximum), high.unit),
            "°C",
            "Hottest and coldest recorded days",
            [high, low],
            maximum_subject=high.name,
            minimum_subject=low.name,
            minimum=round(_celsius(cast(float, low.minimum), low.unit), 6),
            maximum_date=high.maximum_at.astimezone(tz).date().isoformat()
            if high.maximum_at
            else None,
            minimum_date=low.minimum_at.astimezone(tz).date().isoformat()
            if low.minimum_at
            else None,
        )
    ]


def humidity_range(ctx: PeriodContext) -> list[Fact]:
    """Measured humidity range across supported humidity sensors."""
    stats = [
        item
        for item in ctx.inputs.statistics.values()
        if item.kind == "humidity" and _plausible(item)
    ]
    if not stats:
        return []
    return [
        _fact(
            ctx,
            "humidity_range",
            max(cast(float, item.maximum) for item in stats),
            "%",
            "Recorded humidity range",
            stats,
            minimum=min(cast(float, item.minimum) for item in stats),
        )
    ]


def co2_peak(ctx: PeriodContext) -> list[Fact]:
    """Highest measured CO₂ concentration; no health inference is made."""
    stats = [
        item for item in ctx.inputs.statistics.values() if item.kind == "co2" and _plausible(item)
    ]
    if not stats:
        return []
    top = max(stats, key=lambda item: cast(float, item.maximum))
    return [
        _fact(
            ctx,
            "co2_peak",
            cast(float, top.maximum),
            "ppm",
            "Your highest CO₂ level",
            [top],
            date=top.maximum_at.isoformat() if top.maximum_at else None,
        )
    ]


def _inventory(
    ctx: PeriodContext, insight: str, dates: tuple[datetime, ...], label: str, source: str
) -> list[Fact]:
    dates = tuple(date for date in dates if date.year > PLACEHOLDER_YEAR and date < ctx.period.end)
    if not dates:
        return []
    count = sum(ctx.period.start <= date < ctx.period.end for date in dates)
    return [
        Fact(
            insight,
            float(count),
            "count",
            None,
            label,
            ctx.period,
            (source,),
            Coverage(
                max(min(dates), ctx.period.start),
                ctx.period.end,
                None,
                "Retained inventory only; deleted records and earlier activity may be missing.",
            ),
        )
    ]


def devices_added(ctx: PeriodContext) -> list[Fact]:
    """Device creation timestamps, never entity recreation counts."""
    return _inventory(ctx, "devices_added", ctx.inputs.devices, "Devices added", "S5")


def integrations_added(ctx: PeriodContext) -> list[Fact]:
    """Retained config entries created in the period."""
    return _inventory(
        ctx, "integrations_added", ctx.inputs.integrations, "Integrations added", "S5"
    )


def batteries_replaced(ctx: PeriodContext) -> list[Fact]:
    """Count consecutive hourly battery mean rises of at least 40 points as a heuristic."""
    stats = [item for item in ctx.inputs.statistics.values() if item.kind == "battery"]
    if not stats:
        return []
    return [
        _fact(
            ctx,
            "batteries_replaced",
            float(sum(item.battery_rises for item in stats)),
            "count",
            "Possible battery replacements",
            stats,
            method=(
                "Hourly mean increased by at least 40 percentage points; charging can also qualify."
            ),
        )
    ]


def backups_taken(ctx: PeriodContext) -> list[Fact]:
    """Only backups still retained by the backup integration can be counted."""
    return _inventory(ctx, "backups_taken", ctx.inputs.backups, "Retained backups taken", "S8")


def _confidence(fact: Fact) -> float:
    """Use measured coverage, or a lower weight by observed span when hours aren't counted."""
    coverage = fact.coverage
    if coverage.fraction is not None:
        return coverage.fraction
    low, high = UNKNOWN_CONFIDENCE
    if coverage.start is None or coverage.end is None:
        return low
    period = fact.period
    observed = min(coverage.end, period.end) - max(coverage.start, period.start)
    share = observed / (period.end - period.start)
    return low + (high - low) * min(1.0, max(0.0, share))


@dataclass(frozen=True, slots=True)
class HomeInsight:
    """An insight plugin with pure computation and deterministic template rendering."""

    id: str
    category: str
    requires: frozenset[Capability]
    build: Callable[[PeriodContext], list[Fact]]
    pinned: bool = False
    scope: str = "home"

    async def compute(self, ctx: PeriodContext) -> list[Fact]:
        """Compute independently from the shared, already scoped input snapshot."""
        return self.build(ctx)

    def score(self, fact: Fact, ctx: PeriodContext) -> float:
        """Combine magnitude with confidence, and favor a valid year-over-year comparison."""
        weight = COMPARISON_WEIGHT if fact.details.get("comparison_valid") is True else 1.0
        return min(1.0, math.log1p(abs(fact.value)) / 10) * _confidence(fact) * weight

    def render(self, fact: Fact) -> dict[str, Any]:
        """Render a fact into copy plus a visual that the story player can consume."""
        visual = "comparison" if "minimum" in fact.details else "big_number"
        if "ranking" in fact.details:
            visual = "ranked_list"
        if fact.details.get("monthly"):
            visual = "monthly_bars"
        card = {
            "insight_id": self.id,
            "category": self.category,
            "visual": visual,
            "headline": fact.label,
            "subline": display(fact.value, fact.unit),
            "fact": fact.as_dict(),
            # Copy for share images while names are hidden (SPEC §8.3).
            "share": share(fact, self.category),
        }
        if line := quip(fact):
            card["fun"] = line  # Name-free by construction, so share images may use it.
        return card


INSIGHTS = (
    HomeInsight("energy_totals", "energy", frozenset({Capability.STATISTICS}), energy_totals, True),
    HomeInsight(
        "self_sufficiency",
        "energy",
        frozenset({Capability.STATISTICS, Capability.ENERGY}),
        self_sufficiency,
    ),
    HomeInsight(
        "top_consumer",
        "energy",
        frozenset({Capability.STATISTICS, Capability.ENERGY}),
        top_consumer,
    ),
    HomeInsight(
        "temperature_extremes", "comfort", frozenset({Capability.STATISTICS}), temperature_extremes
    ),
    HomeInsight("humidity_range", "comfort", frozenset({Capability.STATISTICS}), humidity_range),
    HomeInsight("co2_peak", "comfort", frozenset({Capability.STATISTICS}), co2_peak),
    HomeInsight("devices_added", "devices", frozenset({Capability.REGISTRIES}), devices_added),
    HomeInsight(
        "integrations_added", "devices", frozenset({Capability.REGISTRIES}), integrations_added
    ),
    HomeInsight(
        "batteries_replaced", "devices", frozenset({Capability.STATISTICS}), batteries_replaced
    ),
    HomeInsight("backups_taken", "system", frozenset({Capability.BACKUPS}), backups_taken),
)
