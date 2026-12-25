"""Year-over-year utilities, temperatures and steps, and ranking by observed span."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Statistics, StatisticsMeta
from homeassistant.core import HomeAssistant
import pytest

from custom_components.ha_wrapped.engine.story import Candidate, assemble
from custom_components.ha_wrapped.engine.types import (
    Coverage,
    Fact,
    Inputs,
    Period,
    PeriodContext,
    Statistic,
)
from custom_components.ha_wrapped.insights.catalogue import (
    room_temperature_extremes,
    utility_totals,
)
from custom_components.ha_wrapped.insights.home import HomeInsight
from custom_components.ha_wrapped.insights.personal import my_steps
from custom_components.ha_wrapped.insights.temperature import hottest_day, indoor_extremes
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider

START = datetime(2025, 1, 1, tzinfo=UTC)
END = datetime(2026, 1, 1, tzinfo=UTC)
PERIOD = Period(START, END)
PRIOR = Period(datetime(2024, 1, 1, tzinfo=UTC), START)


def _stat(sid: str, kind: str, unit: str, period: Period, **values: object) -> Statistic:
    samples = int((period.end - period.start).total_seconds() / 3600)
    return Statistic(
        sid,
        sid,
        unit,
        kind,
        period.start,
        period.end,
        samples,
        minimum_at=period.start,
        maximum_at=period.start,
        **values,
    )


def _pair(sid: str, kind: str, unit: str, now: dict, before: dict | None) -> Inputs:
    inputs = Inputs(prior_period=PRIOR)
    inputs.statistics[sid] = _stat(sid, kind, unit, PERIOD, **now)
    if before is not None:
        inputs.prior_statistics[sid] = _stat(sid, kind, unit, PRIOR, **before)
    return inputs


@pytest.mark.parametrize("group", ["gas", "water"])
def test_utilities_compare_with_the_year_before(group: str) -> None:
    inputs = _pair("meter", "volume", "m³", {"total": 80.0}, {"total": 100.0})
    inputs.energy = {group: ("meter",)}
    [fact] = utility_totals(PeriodContext(PERIOD, inputs))
    assert (fact.value, fact.comparison) == (80, 100)
    assert fact.details["comparison_valid"] is True
    assert "comparison_reason" not in fact.details


def test_utilities_explain_low_coverage_and_a_missing_meter() -> None:
    inputs = _pair("meter", "volume", "m³", {"total": 80.0}, {"total": 100.0})
    inputs.energy = {"gas": ("meter",)}
    inputs.prior_statistics["meter"].samples = 4000
    [fact] = utility_totals(PeriodContext(PERIOD, inputs))
    assert fact.comparison is None
    assert "90%" in fact.details["comparison_reason"]

    # A second meter that is new this year must not make last year look small.
    inputs.prior_statistics["meter"].samples = 8784
    inputs.statistics["new"] = _stat("new", "volume", "m³", PERIOD, total=5.0)
    inputs.energy = {"gas": ("meter", "new")}
    [fact] = utility_totals(PeriodContext(PERIOD, inputs))
    assert fact.comparison is None
    assert fact.details["comparison_reason"].startswith("No statistics")


def test_temperature_cards_compare_both_extremes() -> None:
    inputs = _pair(
        "sensor.den",
        "temperature",
        "°C",
        {"minimum": 16.0, "maximum": 30.0},
        {"minimum": 14.0, "maximum": 33.0},
    )
    inputs.area_temperatures = {"sensor.den": "Den"}
    inputs.temperature_places = {"sensor.den": "indoor"}
    ctx = PeriodContext(PERIOD, inputs)
    for [fact] in (room_temperature_extremes(ctx), indoor_extremes(ctx)):
        assert (fact.comparison, fact.details["comparison_minimum"]) == (33, 14)

    inputs.prior_statistics["sensor.den"].minimum = -127.0  # A sensor error, not a record.
    [fact] = room_temperature_extremes(ctx)
    assert fact.comparison is None
    assert fact.details["comparison_valid"] is False
    assert "can't be used" in fact.details["comparison_reason"]


@pytest.mark.parametrize("hours", [24, 5])
def test_hottest_day_uses_only_well_recorded_prior_days(hours: int) -> None:
    now = {"minimum": 0.0, "maximum": 40.0, "days": {"2025-07-01": (24 * 30.0, 24)}}
    before = {**now, "days": {"2024-07-04": (hours * 28.0, hours)}}
    inputs = _pair("sensor.patio", "temperature", "°C", now, before)
    inputs.temperature_places = {"sensor.patio": "outdoor"}
    [fact] = hottest_day(PeriodContext(PERIOD, inputs))
    if hours == 24:
        assert fact.comparison == 28
        assert fact.details["comparison_date"] == "2024-07-04"
    else:
        assert fact.comparison is None


def test_steps_compare_each_counter_with_itself() -> None:
    inputs = _pair("sensor.steps", "steps", "steps", {"total": 9e5}, {"total": 1e6})
    [fact] = my_steps(PeriodContext(PERIOD, inputs, "user", "owner"))
    assert fact.comparison == 1_000_000
    assert fact.details["comparison_valid"] is True


@pytest.mark.parametrize("scope", ["home", "user"])
async def test_provider_reads_only_compared_sources_a_year_earlier(
    hass: HomeAssistant, recorder_mock: Recorder, scope: str
) -> None:
    """Real recorder rows: placed sensors, utilities and owned steps, nothing else."""
    await hass.config.async_set_time_zone("UTC")
    engine = recorder_mock.engine
    assert engine is not None
    sources = (
        ("sensor.gas", "m³", True),
        ("sensor.patio", "°C", False),
        ("sensor.den", "°C", False),
        ("sensor.freezer", "°C", False),
        ("sensor.steps", "steps", True),
    )
    days = (datetime(2024, 6, 1, tzinfo=UTC), datetime(2025, 6, 1, tzinfo=UTC))

    def seed() -> None:
        with engine.begin() as conn:
            for index, (sid, unit, summed) in enumerate(sources, start=1):
                conn.execute(
                    StatisticsMeta.__table__.insert(),
                    {
                        "id": index,
                        "statistic_id": sid,
                        "source": "recorder",
                        "unit_of_measurement": unit,
                        "has_mean": not summed,
                        "mean_type": 0 if summed else 1,
                        "has_sum": summed,
                    },
                )
                rows = []
                for year, day in enumerate(days):
                    for hour in range(-1, 24):
                        stamp = (day + timedelta(hours=hour)).timestamp()
                        value = 20.0 + year
                        rows.append(
                            {
                                "metadata_id": index,
                                "start_ts": stamp,
                                "created_ts": stamp + 3600,
                                **(
                                    {"sum": 1000.0 * year + hour * (year + 1)}
                                    if summed
                                    else {"mean": value, "min": value - 1, "max": value + 1}
                                ),
                            }
                        )
                conn.execute(Statistics.__table__.insert(), rows)

    await recorder_mock.async_add_executor_job(seed)
    user = "owner" if scope == "user" else None
    policy = SourcePolicy(scope=scope, user_id=user, owners={"sensor.steps": "owner"})
    period = Period(days[1], days[1] + timedelta(days=1))
    ctx = PeriodContext(period, Inputs(), scope, user)
    ctx.inputs.energy = {"gas": ("sensor.gas",)}
    ctx.inputs.temperature_places = {"sensor.patio": "outdoor"}
    ctx.inputs.area_temperatures = {"sensor.den": "Den"}
    await StatisticsProvider(hass, policy).collect(ctx)
    prior = ctx.inputs.prior_statistics
    if scope == "user":
        assert set(prior) == {"sensor.steps"}
        [fact] = my_steps(ctx)
        assert (fact.value, fact.comparison) == (48, 24)
        return
    assert set(prior) == {"sensor.gas", "sensor.patio", "sensor.den"}
    assert prior["sensor.gas"].total == 24
    assert prior["sensor.patio"].days == {"2024-06-01": (480.0, 24)}
    [fact] = hottest_day(ctx)
    assert (fact.value, fact.comparison) == (21, 20)


def _ranked(
    insight: str, value: float, fraction: float | None, days: int, **details: object
) -> Candidate:
    coverage = Coverage(END - timedelta(days=days), END, fraction, "")
    fact = Fact(insight, value, "", None, insight, PERIOD, (), coverage, details)
    # One category each, so only the score decides.
    return Candidate(HomeInsight(insight, insight, frozenset(), lambda _: []), fact)


def test_full_year_facts_outrank_large_counts_from_a_few_weeks() -> None:
    candidates = [
        _ranked("weeks_of_changes", 2_000_000, None, 45),
        _ranked("year_of_changes", 2_000_000, None, 365),
        _ranked("year_of_humidity", 60, 1.0, 365),
        _ranked("year_of_warmth", 60, 1.0, 365, comparison_valid=True),
    ]
    expected = ["year_of_warmth", "year_of_changes", "year_of_humidity", "weeks_of_changes"]
    for order in (candidates, candidates[::-1]):
        cards = assemble(PeriodContext(PERIOD, Inputs()), order)
        assert [card["insight_id"] for card in cards if "insight_id" in card] == expected


def test_an_unknown_window_gets_the_lowest_confidence() -> None:
    known = _ranked("known", 1000, None, 45)
    unknown = Fact("x", 1000, "", None, "x", PERIOD, (), Coverage(None, None, None, ""))
    ctx = PeriodContext(PERIOD, Inputs())
    assert known.insight.score(unknown, ctx) < known.insight.score(known.fact, ctx)
