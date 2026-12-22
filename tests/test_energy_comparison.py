"""Year-over-year energy comparison and the Energy Saver archetype (issue #120)."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Statistics
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from sqlalchemy import Engine

from custom_components.ha_wrapped.checkpoints import CheckpointSession, CheckpointStorage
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
from custom_components.ha_wrapped.providers.statistics import (
    StatisticsProvider,
    comparison_windows,
    prior_year,
)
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
    assert "This period" in grid.details["comparison_reason"]  # Not always a year.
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


def _append_year(
    engine: Engine, rate: float, year: int = 2025, days: int = 365, seeded: int = 366
) -> None:
    """Continue sensor.grid (metadata 1) from the last sum of a `seeded`-day fixture."""
    summed = 1000.0 + seeded * 24 + 1  # The fixture also seeds a baseline hour.
    rows = []
    for hour in range(days * 24):
        stamp = datetime(year, 1, 1, tzinfo=UTC) + timedelta(hours=hour)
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


def _day(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, tzinfo=UTC)


SYDNEY = ZoneInfo("Australia/Sydney")


@pytest.mark.parametrize(
    ("period", "now", "current_end", "prior"),
    [
        # Finished periods are untouched.
        ((START, END), _day(2026, 3, 1), END, (PRIOR.start, PRIOR.end)),
        # An unfinished year stops at the last complete hour.
        (
            (_day(2026, 1, 1), _day(2027, 1, 1)),
            _day(2026, 12, 1, 9) + timedelta(minutes=45),
            _day(2026, 12, 1, 9),
            (_day(2025, 1, 1), _day(2025, 12, 1, 9)),
        ),
        # On 29 February the same number of hours is taken a year earlier.
        (
            (_day(2028, 2, 1), _day(2028, 3, 1)),
            _day(2028, 2, 29),
            _day(2028, 2, 29),
            (_day(2027, 2, 1), _day(2027, 3, 1)),
        ),
        (
            (_day(2028, 2, 29), _day(2028, 3, 2)),
            _day(2028, 2, 29, 6),
            _day(2028, 2, 29, 6),
            (_day(2027, 2, 28), _day(2027, 2, 28, 6)),
        ),
    ],
)
def test_comparison_windows(
    period: tuple[datetime, datetime],
    now: datetime,
    current_end: datetime,
    prior: tuple[datetime, datetime],
) -> None:
    current, earlier = comparison_windows(Period(*period), now)
    assert current == Period(period[0], current_end)
    assert earlier == Period(*prior)


def test_comparison_windows_follow_the_local_clock_across_dst() -> None:
    """Sydney leaves DST on 6 April 2025 and on 5 April 2026."""
    period = Period(_day(2025, 12, 31, 13), _day(2026, 12, 31, 13), SYDNEY)
    # 12:00 local on 5 April 2026 is after that year's change (UTC+10); 2025's was later.
    _, earlier = comparison_windows(period, _day(2026, 4, 5, 2))
    assert earlier.end == _day(2025, 4, 5, 1)  # 12:00 local, still UTC+11 a year earlier.
    assert earlier.start == _day(2024, 12, 31, 13)


@pytest.mark.parametrize(("rate", "saver"), [(1.0, False), (0.5, True)])
async def test_december_preview_compares_matching_spans(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    monkeypatch: pytest.MonkeyPatch,
    rate: float,
    saver: bool,
) -> None:
    """On 1 December only January to November of each year are compared."""
    await hass.config.async_set_time_zone("UTC")
    engine = recorder_mock.engine
    assert engine is not None
    await recorder_mock.async_add_executor_job(
        partial(seed_database, engine, size="small", year=2025, days=365)
    )
    # 2026 up to 1 December (334 days).
    await recorder_mock.async_add_executor_job(_append_year, engine, rate, 2026, 334, 365)
    monkeypatch.setattr(dt_util, "utcnow", lambda: _day(2026, 12, 1, 0))
    providers = [_energy_preferences({"import": ("sensor.grid",)}), StatisticsProvider(hass)]
    story = await generate(hass, "home", 2026, lambda _: None, providers=providers)
    grid = next(
        card["fact"]
        for card in story.cards
        if card.get("insight_id") == "energy_totals" and card["fact"]["subject"] == "sensor.grid"
    )
    archetype = next((card for card in story.cards if card["id"] == "archetype"), {})
    assert grid["value"] == pytest.approx(334 * 24 * rate, abs=1)
    assert grid["comparison"] == pytest.approx(334 * 24, abs=1)
    assert grid["details"]["comparison_coverage"] == pytest.approx(1, abs=0.001)
    assert grid["details"]["comparison_period"]["end"] == _day(2025, 12, 1).isoformat()
    assert (archetype.get("headline") == "Energy Saver") is saver


async def test_checkpoints_never_reuse_another_clipped_window(
    hass: HomeAssistant, recorder_mock: Recorder, monkeypatch: pytest.MonkeyPatch
) -> None:
    await hass.config.async_set_time_zone("UTC")
    engine = recorder_mock.engine
    assert engine is not None
    await recorder_mock.async_add_executor_job(
        partial(seed_database, engine, size="small", year=2025, days=365)
    )
    await recorder_mock.async_add_executor_job(_append_year, engine, 1.0, 2026, 334, 365)

    async def guard() -> None:
        """Consent never changes during this test."""

    session = CheckpointSession(
        storage=CheckpointStorage(hass, "entry"),
        key={},
        privacy_token="token",  # noqa: S106 -- not a secret
        version=1,
        publication_lock=asyncio.Lock(),
        guard=guard,
    )
    totals = []
    # Mid-month cut-offs, so the month the window ends in is rebuilt from a saved month.
    for now in (_day(2026, 11, 11), _day(2026, 11, 21)):
        monkeypatch.setattr(dt_util, "utcnow", lambda now=now: now)
        ctx = PeriodContext(Period(_day(2026, 1, 1), _day(2027, 1, 1)), Inputs())
        ctx.inputs.energy = {"import": ("sensor.grid",)}
        await StatisticsProvider(hass, checkpoints=session).collect(ctx)
        totals.append(ctx.inputs.prior_statistics["sensor.grid"].total)
    assert totals == [pytest.approx(314 * 24, abs=1), pytest.approx(324 * 24, abs=1)]


@pytest.mark.parametrize(
    ("hours", "prior_hours", "used", "before", "saver"),
    [
        (672, 696, 672, 696, False),  # Steady use, February against a leap February.
        (672, 696, 600, 696, True),
        (8760, 8760, 8700, 8760, False),  # Under 1 % is noise.
        (240, 240, 100, 240, False),  # Ten days say little about a year.
    ],
)
def test_energy_saver_needs_a_real_drop_in_rate(hours, prior_hours, used, before, saver) -> None:
    ctx = _context({"grid": _meter("grid", PRIOR_HOURS, 3500, PRIOR.start, PRIOR.end)})
    grid = _by_group(ctx)["import"]
    details = {**grid.details, "compared_hours": hours, "comparison_hours": prior_hours}
    fact = replace(grid, value=float(used), comparison=float(before), details=details)
    archetype = choose(ctx, [fact])
    assert (archetype is not None and archetype["headline"] == "Energy Saver") is saver
