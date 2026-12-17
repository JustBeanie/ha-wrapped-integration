"""Year-over-year energy comparison and the Energy Saver archetype (issue #120)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import partial
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Statistics
from homeassistant.core import HomeAssistant
import pytest
from sqlalchemy import Engine

from custom_components.ha_wrapped.engine.archetypes import choose
from custom_components.ha_wrapped.engine.runner import generate
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Inputs,
    Period,
    PeriodContext,
    Statistic,
)
from custom_components.ha_wrapped.insights.home import energy_totals
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider, prior_year
from tools.fixtures.generate import seed_database

START = datetime(2025, 1, 1, tzinfo=UTC)
END = datetime(2026, 1, 1, tzinfo=UTC)
PRIOR = Period(datetime(2024, 1, 1, tzinfo=UTC), START)
HOURS, PRIOR_HOURS = 365 * 24, 366 * 24


def _meter(sid: str, samples: int, total: float, start: datetime, end: datetime) -> Statistic:
    return Statistic(sid, sid, "kWh", "energy", start, end, samples, total)


def _context(prior: dict[str, Statistic] | None) -> PeriodContext:
    inputs = Inputs(capabilities={Capability.STATISTICS})
    inputs.statistics = {
        "grid": _meter("grid", HOURS, 3000, START, END),
        "solar": _meter("solar", HOURS, 2000, START, END),
    }
    inputs.energy = {"import": ("grid",), "solar": ("solar",)}
    if prior is not None:
        inputs.prior_period = PRIOR
        inputs.prior_statistics = prior
    return PeriodContext(Period(START, END), inputs)


def _by_group(ctx: PeriodContext) -> dict[str, object]:
    return {fact.details["group"]: fact for fact in energy_totals(ctx)}


def test_valid_comparison_awards_energy_saver() -> None:
    """Both windows at full coverage set the comparison, and lower import is Energy Saver."""
    ctx = _context(
        {
            "grid": _meter("grid", PRIOR_HOURS, 3500, PRIOR.start, PRIOR.end),
            "solar": _meter("solar", PRIOR_HOURS, 1800, PRIOR.start, PRIOR.end),
        }
    )
    facts = energy_totals(ctx)
    grid = next(fact for fact in facts if fact.details["group"] == "import")
    assert grid.comparison == 3500
    assert grid.details["comparison_valid"] is True
    assert grid.details["comparison_coverage"] == 1
    assert grid.details["comparison_period"] == PRIOR.as_dict()
    assert "comparison_reason" not in grid.details
    assert grid.as_dict()["comparison"] == 3500
    assert facts == energy_totals(ctx)  # Deterministic.
    archetype = choose(ctx, facts)
    assert archetype is not None
    assert archetype["headline"] == "Energy Saver"


def test_higher_import_is_compared_but_not_energy_saver() -> None:
    ctx = _context({"grid": _meter("grid", PRIOR_HOURS, 2000, PRIOR.start, PRIOR.end)})
    groups = _by_group(ctx)
    assert groups["import"].details["comparison_valid"] is True
    assert groups["import"].comparison == 2000
    # Solar has no prior-year meter, so only it is left without a comparison.
    assert groups["solar"].details["comparison_valid"] is False
    assert choose(ctx, energy_totals(ctx)) is None


def test_missing_prior_year_leaves_comparison_invalid() -> None:
    """No prior-year statistics: the fact stands alone, with a reason and no Energy Saver."""
    ctx = _context(None)
    facts = energy_totals(ctx)
    for fact in facts:
        assert fact.comparison is None
        assert fact.details["comparison_valid"] is False
        assert fact.details["comparison_reason"].startswith("No statistics")
        assert "comparison_period" not in fact.details
    assert choose(ctx, facts) is None


@pytest.mark.parametrize("window", ["current", "prior"])
def test_low_coverage_in_either_window_leaves_comparison_invalid(window: str) -> None:
    prior = {"grid": _meter("grid", PRIOR_HOURS, 3500, PRIOR.start, PRIOR.end)}
    ctx = _context(prior)
    gappy = ctx.inputs.statistics["grid"] if window == "current" else prior["grid"]
    gappy.samples = int(gappy.samples * 0.89)
    grid = _by_group(ctx)["import"]
    assert grid.comparison is None
    assert grid.details["comparison_valid"] is False
    assert "90%" in grid.details["comparison_reason"]
    assert choose(ctx, energy_totals(ctx)) is None


def test_meters_without_preferences_are_not_compared() -> None:
    ctx = _context(None)
    ctx.inputs.energy = {}
    assert all("comparison_valid" not in fact.details for fact in energy_totals(ctx))


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        (Period(START, END, UTC), PRIOR),
        (
            Period(datetime(2024, 2, 29, tzinfo=UTC), datetime(2024, 3, 1, tzinfo=UTC), UTC),
            Period(datetime(2023, 2, 28, tzinfo=UTC), datetime(2023, 3, 1, tzinfo=UTC), UTC),
        ),
        (
            # Local midnight in Sydney (UTC+11 in January both years).
            Period(
                datetime(2025, 12, 31, 13, tzinfo=UTC),
                datetime(2026, 12, 31, 13, tzinfo=UTC),
                ZoneInfo("Australia/Sydney"),
            ),
            Period(
                datetime(2024, 12, 31, 13, tzinfo=UTC),
                datetime(2025, 12, 31, 13, tzinfo=UTC),
                ZoneInfo("Australia/Sydney"),
            ),
        ),
    ],
)
def test_prior_year_window(period: Period, expected: Period) -> None:
    assert prior_year(period) == expected


def _append_year(engine: Engine, rate: float) -> None:
    """Continue sensor.grid (metadata 1) through 2025 from the 2024 fixture's last sum."""
    summed = 1000.0 + 366 * 24 + 1  # The fixture also seeds a baseline hour.
    rows = []
    for hour in range(365 * 24):
        stamp = START + timedelta(hours=hour)
        summed += rate
        rows.append(
            {
                "metadata_id": 1,
                "start_ts": stamp.timestamp(),
                "created_ts": stamp.timestamp() + 3600,
                "sum": summed,
                "state": summed,
            }
        )
    with engine.begin() as conn:
        conn.execute(Statistics.__table__.insert(), rows)


def _energy_preferences(energy: dict[str, tuple[str, ...]]) -> SimpleNamespace:
    async def collect(ctx: PeriodContext) -> None:
        ctx.inputs.energy = energy

    return SimpleNamespace(id="S6", collect=collect)


@pytest.mark.parametrize("prior_year_seeded", [True, False])
async def test_recorder_fixture_reads_prior_year(
    hass: HomeAssistant, recorder_mock: Recorder, prior_year_seeded: bool
) -> None:
    """Real recorder reads: a full 2024 enables the comparison; without it, a reason."""
    await hass.config.async_set_time_zone("UTC")
    assert recorder_mock.engine is not None
    engine = recorder_mock.engine
    if prior_year_seeded:
        # 2024 is a leap year: 366 days of 1 kWh/hour, then 2025 at 0.5 kWh/hour.
        await recorder_mock.async_add_executor_job(
            partial(seed_database, engine, size="small", year=2024, days=366)
        )
        await recorder_mock.async_add_executor_job(_append_year, engine, 0.5)
    else:
        await recorder_mock.async_add_executor_job(
            partial(seed_database, engine, size="small", year=2025, days=365)
        )
    providers = [_energy_preferences({"import": ("sensor.grid",)}), StatisticsProvider(hass)]
    story = await generate(hass, "home", 2025, lambda _: None, providers=providers)
    grid = next(
        card["fact"]
        for card in story.cards
        if card.get("insight_id") == "energy_totals" and card["fact"]["subject"] == "sensor.grid"
    )
    archetype = next((card for card in story.cards if card["id"] == "archetype"), {})
    if prior_year_seeded:
        assert grid["value"] == pytest.approx(365 * 24 * 0.5)
        assert grid["comparison"] == pytest.approx(366 * 24)
        assert grid["details"]["comparison_valid"] is True
        assert archetype["headline"] == "Energy Saver"
        assert "S1.prior_year" not in story.unavailable
    else:
        assert grid["comparison"] is None
        assert grid["details"]["comparison_valid"] is False
        assert grid["details"]["comparison_reason"]
        assert archetype.get("headline") != "Energy Saver"
        assert "S1.prior_year" in story.unavailable
