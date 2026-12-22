"""M2 calculations, real-recorder fixtures, reproducibility and storage contracts."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sqlalchemy import create_engine

from custom_components.ha_wrapped.engine.runner import _compute, generate, year_period
from custom_components.ha_wrapped.engine.story import Candidate, assemble
from custom_components.ha_wrapped.engine.types import (
    SKIP_REASONS,
    Capability,
    Fact,
    Inputs,
    Period,
    PeriodContext,
    Skip,
    Statistic,
)
from custom_components.ha_wrapped.insights.home import INSIGHTS, statistics_coverage
from custom_components.ha_wrapped.models import JobManager, JobState, RecapKey
from custom_components.ha_wrapped.providers.home import (
    EnergyProvider,
    RegistryProvider,
    SystemProvider,
    UserProvider,
)
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider, statistic_kind
from custom_components.ha_wrapped.storage import RecapStorage
from tools.fixtures.generate import seed_database

START = datetime(2025, 1, 1, tzinfo=UTC)


def context() -> PeriodContext:
    """Supply all ten insights with independent, known numeric inputs."""
    inputs = Inputs(capabilities=set(Capability))
    period = Period(START, START + timedelta(days=1))
    for sid, kind, unit, total in (
        ("grid", "energy", "kWh", 10),
        ("solar", "energy", "kWh", 20),
        ("export", "energy", "kWh", 5),
        ("device", "energy", "Wh", 9000),
        ("other", "energy", "kWh", 2),
        ("temperature", "temperature", "°C", 0),
        ("fahrenheit", "temperature", "°F", 0),
        ("humidity", "humidity", "%", 0),
        ("co2", "co2", "ppm", 0),
        ("battery", "battery", "%", 0),
    ):
        inputs.statistics[sid] = Statistic(
            sid,
            sid,
            unit,
            kind,
            START,
            period.end,
            24,
            float(total),
            minimum=10,
            maximum=30,
            minimum_at=START,
            maximum_at=START,
        )
    inputs.statistics["fahrenheit"].minimum = 32
    inputs.statistics["fahrenheit"].maximum = 95
    inputs.statistics["co2"].maximum = 950
    inputs.statistics["battery"].battery_rises = 2
    inputs.energy = {
        "import": ("grid",),
        "solar": ("solar",),
        "export": ("export",),
        "device": ("device", "other"),
    }
    inputs.devices = (datetime(1970, 1, 1, tzinfo=UTC),) + (START,) * 7
    inputs.integrations = (START - timedelta(days=1), START, period.end)
    inputs.backups = (START, START + timedelta(hours=1), period.end)
    return PeriodContext(period, inputs)


async def test_ten_insight_calculations_and_story() -> None:
    """Numbers have independent expected values, unit conversion and date boundaries."""
    ctx = context()
    candidates = []
    facts = {}
    for insight in INSIGHTS:
        computed = await insight.compute(ctx)
        assert computed, insight.id
        facts[insight.id] = computed
        candidates.extend(Candidate(insight, fact) for fact in computed)
    assert [f.value for f in facts["energy_totals"]] == [10, 5, 20]
    assert facts["self_sufficiency"][0].value == 60
    assert facts["top_consumer"][0].value == 9  # Wh and kWh must compare in the same unit.
    assert facts["temperature_extremes"][0].value == 35
    assert facts["temperature_extremes"][0].details["minimum"] == 0
    assert facts["humidity_range"][0].details["minimum"] == 10
    assert facts["co2_peak"][0].value == 950
    assert facts["devices_added"][0].value == 7
    assert facts["integrations_added"][0].value == 1
    assert facts["batteries_replaced"][0].value == 2
    assert facts["backups_taken"][0].value == 2
    cards = assemble(ctx, candidates)
    assert cards == assemble(ctx, list(reversed(candidates)))
    assert cards[0]["id"] == "intro"
    assert [card["id"] for card in cards[-3:]] == ["archetype", "summary", "outro"]
    assert [badge["id"] for badge in cards[-2]["achievements"]] == ["self_sufficient_50"]
    assert cards[1]["insight_id"] == "energy_totals"
    for card in cards:
        if "fact" in card:
            assert card["fact"]["sources"]
            assert card["fact"]["coverage"]["start"]


@pytest.mark.parametrize(
    "missing", ["grid", "solar", "export", "battery", "gap", "zero", "negative", "unit"]
)
async def test_energy_balance_requires_complete_inputs(missing: str) -> None:
    """Never invent missing grid/export flows or use incompatible coverage for a ratio."""
    ctx = context()
    if missing in {"grid", "solar", "export"}:
        del ctx.inputs.statistics[missing]
    elif missing == "battery":
        ctx.inputs.energy["battery"] = ("unknown_meter",)
    elif missing == "gap":
        ctx.inputs.statistics["solar"].samples = 2
    elif missing == "zero":
        ctx.inputs.statistics["export"].total = 30
    elif missing == "unit":
        ctx.inputs.statistics["grid"].kind = "humidity"
    else:
        ctx.inputs.statistics["export"].total = 25
    assert await INSIGHTS[1].compute(ctx) == []


async def test_sparse_sources_and_coverage() -> None:
    """A statistics-only installation still has useful facts; gaps lower confidence."""
    ctx = context()
    ctx.inputs.energy = {}
    energy = await INSIGHTS[0].compute(ctx)
    assert len(energy) == 5
    assert all(f.sources == ("S1",) for f in energy)
    ctx.inputs.devices = ()
    assert await INSIGHTS[6].compute(ctx) == []
    stat = ctx.inputs.statistics["grid"]
    stat.samples = 6
    assert statistics_coverage(ctx, [stat]).fraction == 0.25
    empty = statistics_coverage(ctx, [])
    assert empty.start is None
    assert empty.end is None
    assert empty.fraction == 0
    assert empty.as_dict()["start"] is None
    # Unknown extrema are skipped, rather than interpreted as zero.
    ctx.inputs.statistics = {}
    for insight in INSIGHTS[:6] + INSIGHTS[8:9]:
        assert await insight.compute(ctx) == []
    assert assemble(ctx, [])[0]["id"] == "empty"


async def test_self_sufficiency_accounts_for_battery_storage() -> None:
    """Stored energy charged/discharged changes household consumption, not solar production."""
    ctx = context()
    for sid, value in (("charge", 2), ("discharge", 7)):
        ctx.inputs.statistics[sid] = replace(
            ctx.inputs.statistics["grid"], statistic_id=sid, total=value
        )
    ctx.inputs.energy.update(
        {
            "battery": ("discharge",),
            "battery_charge": ("charge",),
            "battery_discharge": ("discharge",),
        }
    )
    fact = (await INSIGHTS[1].compute(ctx))[0]
    assert fact.value == pytest.approx(100 * 20 / 30)
    assert fact.sources == ("S1", "S6")
    assert fact.details["statistic_ids"] == ["charge", "discharge", "export", "grid", "solar"]


def test_calendar_year_and_temperature_units() -> None:
    """Year boundaries follow the home's timezone and preserve leap-year duration."""
    period = year_period(2024, ZoneInfo("America/Denver"))
    assert period.start == datetime(2024, 1, 1, 7, tzinfo=UTC)
    assert (period.end - period.start).days == 366
    ctx = context()
    ctx.inputs.statistics["temperature"].unit = "K"
    ctx.inputs.statistics["temperature"].minimum = 273.15
    ctx.inputs.statistics["temperature"].maximum = 310.15
    fact = INSIGHTS[3].build(ctx)[0]
    assert fact.value == pytest.approx(37)


def test_composite_coverage_handles_disjoint_sensor_history() -> None:
    """Extrema from different parts of the year must never produce inverted date bounds."""
    ctx = context()
    ctx = replace(ctx, period=year_period(2025, ZoneInfo("UTC")))
    early = replace(
        ctx.inputs.statistics["temperature"],
        first=START,
        last=START + timedelta(days=1),
        samples=24,
    )
    late = replace(
        ctx.inputs.statistics["fahrenheit"],
        first=START + timedelta(days=300),
        last=START + timedelta(days=302),
        samples=48,
    )
    coverage = statistics_coverage(ctx, [early, late])
    assert coverage.start == early.first
    assert coverage.end == late.last
    assert coverage.fraction == pytest.approx(1 / 365)


@pytest.mark.parametrize(
    ("unit", "device_class", "sid", "expected"),
    [
        ("Wh", "", "removed:id", "energy"),
        ("°C", "", "sensor.temp", "temperature"),
        ("%", "battery", "sensor.level", "battery"),
        ("%", "humidity", "sensor.level", "humidity"),
        ("%", "", "sensor.other", ""),
        ("ppm", "carbon_dioxide", "sensor.air", "co2"),
        ("ppm", "", "sensor.voc", ""),
        ("V", "", "sensor.voltage", ""),
    ],
)
def test_statistic_classification(unit: str, device_class: str, sid: str, expected: str) -> None:
    """Similar units must not turn unrelated measurements into a claimed insight."""
    assert statistic_kind(unit, device_class, sid) == expected


@pytest.mark.parametrize(("size", "days"), [("small", 365), ("medium", 14), ("large", 2)])
async def test_recorder_golden_stories(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    size: str,
    days: int,
) -> None:
    """Read synthetic SQLite through real HA statistics helpers and snapshot the story."""
    await hass.config.async_set_time_zone("UTC")
    # A live entity display-unit override must not alter the persisted meter's arithmetic.
    hass.states.async_set("sensor.grid", "1", {"unit_of_measurement": "MWh"})
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(
        partial(seed_database, recorder_mock.engine, size=size, days=days)
    )
    story = await generate(hass, "home", 2025, lambda _: None, providers=[StatisticsProvider(hass)])
    facts = [card["fact"] for card in story.cards if "fact" in card]
    grid = next(fact for fact in facts if fact["subject"] == "sensor.grid")
    assert grid["value"] == days * 24
    assert grid["coverage"]["fraction"] == pytest.approx(days / 365, abs=1e-6)
    if size == "small":
        month = next(
            fact
            for fact in facts
            if fact["insight_id"] == "biggest_energy_month" and fact["subject"] == "sensor.grid"
        )
        assert month["value"] == 31 * 24
        assert month["details"]["month"] == "2025-01"
    assert len([card for card in story.cards if "fact" in card]) <= 14
    assert (
        story.cards
        == (
            await generate(hass, "home", 2025, lambda _: None, providers=[StatisticsProvider(hass)])
        ).cards
    )
    snapshot = {"cards": story.cards, "skipped": story.skipped, "capabilities": story.capabilities}
    path = Path(__file__).parent / "golden" / f"{size}.json"
    if os.environ.get("UPDATE_GOLDENS") == "1":
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n")
    assert json.loads(json.dumps(snapshot)) == json.loads(path.read_text())


async def test_capability_failures_and_scope_isolation(hass: HomeAssistant) -> None:
    """Failed optional sources are explained; personal recaps never collect household data."""
    source = SimpleNamespace(
        id="broken", collect=AsyncMock(side_effect=HomeAssistantError("private"))
    )
    insight = replace(INSIGHTS[0], scope="user")
    result = await generate(
        hass, "home", 2025, lambda _: None, providers=[source], insights=[insight]
    )
    assert result.unavailable == {"broken": "Source could not be read."}
    assert "private" not in str(result)
    source.collect.reset_mock()
    assert not (await generate(hass, "user", 2025, lambda _: None, providers=[source])).cards
    source.collect.assert_not_called()


async def test_home_providers(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Registry dates, old placeholders, user identity minimisation and energy migrations."""
    config_entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    registry.async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("fixture", "device")}
    )
    ctx = context()
    await RegistryProvider(hass).collect(ctx)
    assert len(ctx.inputs.devices) == 1
    await UserProvider(hass).collect(ctx)
    assert Capability.USERS in ctx.inputs.capabilities
    provider = EnergyProvider(hass)
    await provider.collect(ctx)
    assert "S6" in ctx.inputs.unavailable
    hass.config.components.add("energy")
    with patch(
        "custom_components.ha_wrapped.providers.home.async_get_energy_manager",
        return_value=SimpleNamespace(data=None),
    ):
        await provider.collect(ctx)
        assert "empty" in ctx.inputs.unavailable["S6"]
    for grid in (
        {"flow_from": [{"stat_energy_from": "grid"}], "flow_to": [{"stat_energy_to": "export"}]},
        {"stat_energy_from": "grid", "stat_energy_to": "export"},
    ):
        prefs = {
            "energy_sources": [
                {"type": "grid", **grid},
                {"type": "solar", "stat_energy_from": "solar"},
                {"type": "battery", "stat_energy_from": "battery", "stat_energy_to": "charge"},
                {"type": "gas"},
            ],
            "device_consumption": [{"stat_consumption": "device"}],
        }
        with patch(
            "custom_components.ha_wrapped.providers.home.async_get_energy_manager",
            return_value=SimpleNamespace(data=prefs),
        ):
            await provider.collect(ctx)
        assert ctx.inputs.energy["import"] == ("grid",)
        assert ctx.inputs.energy["export"] == ("export",)
        assert ctx.inputs.energy["solar"] == ("solar",)
        assert ctx.inputs.energy["device"] == ("device",)
    hass.config.components.add("backup")
    backups = {
        "one": SimpleNamespace(date="2025-01-01T00:00:00+00:00"),
        "bad": SimpleNamespace(date="invalid"),
    }
    with patch(
        "custom_components.ha_wrapped.providers.home.async_get_backup_manager",
        return_value=SimpleNamespace(
            async_get_backups=AsyncMock(return_value=(backups, {"agent": RuntimeError()}))
        ),
    ):
        await SystemProvider(hass).collect(ctx)
    assert ctx.inputs.backups == (START,)
    assert "Some backup" in ctx.inputs.unavailable["S8"]


async def test_recap_reload_versions_and_failed_save(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
) -> None:
    """A recap survives manager recreation; failed writes never publish a new version."""
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    job = jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.READY
    original = jobs.recaps[key].as_dict()
    reloaded = JobManager(hass, setup_integration)
    recap = await reloaded.async_get_recap(key)
    assert recap is not None
    assert recap.as_dict() == original
    assert await reloaded.async_get_recap(RecapKey("user", 2025, "someone")) is None
    assert await reloaded.async_get_recap(RecapKey("home", 2024)) is None
    job = reloaded.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert reloaded.recaps[key].version == 2
    assert jobs.recaps[key].version == 1
    with patch.object(RecapStorage, "save", side_effect=OSError("disk full")):
        job = reloaded.async_start(key)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.ERROR
    assert reloaded.recaps[key].version == 2
    again = JobManager(hass, setup_integration)
    assert (await again.async_get_recap(key)).version == 2
    await hass.config_entries.async_reload(setup_integration.entry_id)
    loaded = await setup_integration.runtime_data.jobs.async_get_recap(key)
    assert loaded is not None
    assert loaded.version == 2
    await hass.config_entries.async_remove(setup_integration.entry_id)
    assert await RecapStorage(hass, setup_integration.entry_id).get(key) is None


def test_statistic_reduction_missing_baselines_and_invalid_values(hass: HomeAssistant) -> None:
    """A lone reading is not consumption; NaNs, end boundaries and gaps are handled explicitly."""
    ctx = context()
    meter = Statistic("meter", "meter", "kWh", "energy")
    battery = Statistic("battery", "battery", "%", "battery")
    stamp = START.timestamp()
    rows = {
        "meter": [
            {"start": stamp - 3600, "sum": None},
            {"start": stamp, "sum": 100},
            {"start": stamp + 3600, "sum": 102},
            {"start": stamp + 7200, "sum": float("nan")},
            {"start": ctx.period.end.timestamp(), "sum": 200},
        ],
        "battery": [
            {"start": stamp, "mean": 10},
            {"start": stamp + 3600, "mean": 60},
            {"start": stamp + 10800, "mean": 10},
            {"start": stamp + 14400, "mean": 90},
        ],
    }
    with patch(
        "custom_components.ha_wrapped.providers.statistics.recorder_statistics.statistics_during_period",
        return_value=rows,
    ):
        StatisticsProvider(hass)._reduce(
            ctx, {"meter": meter, "battery": battery}, START, ctx.period.end
        )
    assert meter.total == 2
    assert meter.samples == 1
    assert meter.first == START + timedelta(hours=1)
    assert battery.battery_rises == 2


def test_fixture_validation() -> None:
    """Reject unsupported fixture shapes before modifying a database."""
    engine = create_engine("sqlite://")
    with pytest.raises(ValueError, match="supported size"):
        seed_database(engine, size="invalid")
    engine.dispose()


async def test_statistics_only_home_recap_survives_reload(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    setup_integration: MockConfigEntry,
) -> None:
    """Prove M2's exit check through the production job, recorder and storage path."""
    await hass.config.async_set_time_zone("UTC")
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_database, recorder_mock.engine))
    key = RecapKey("home", 2025)
    jobs = setup_integration.runtime_data.jobs
    job = jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.READY
    original = jobs.recaps[key].as_dict()
    grid = next(
        card["fact"]
        for card in original["cards"]
        if card.get("fact", {}).get("subject") == "sensor.grid"
    )
    assert grid["value"] == 8760
    assert grid["coverage"]["fraction"] == 1
    await hass.config_entries.async_reload(setup_integration.entry_id)
    recap = await setup_integration.runtime_data.jobs.async_get_recap(key)
    assert recap is not None
    assert recap.as_dict() == original


async def test_insights_yield_to_the_loop_between_each_other(hass: HomeAssistant) -> None:
    """A year of synchronous insights is many short loop steps, never one long one."""
    order: list[str] = []

    def first(ctx: PeriodContext) -> list[Fact]:
        hass.loop.call_soon(order.append, "loop")
        order.append("first")
        return []

    def second(ctx: PeriodContext) -> list[Fact]:
        order.append("second")
        return []

    insights = [
        replace(INSIGHTS[0], id="first", requires=frozenset(), build=first),
        replace(INSIGHTS[0], id="second", requires=frozenset(), build=second),
    ]
    await generate(hass, "home", 2025, lambda _: None, providers=[], insights=insights)
    assert order == ["first", "loop", "second"]


async def test_insights_report_specific_skip_reasons(hass: HomeAssistant) -> None:
    """A typed Skip names its reason; empty results and unknown keys keep the generic one."""

    def missing_meter(ctx: PeriodContext) -> list[Fact]:
        raise Skip("import_meters_missing")

    def unknown(ctx: PeriodContext) -> list[Fact]:
        raise Skip("not_a_reason")

    insights = [
        replace(INSIGHTS[0], id="meter", requires=frozenset(), build=missing_meter),
        replace(INSIGHTS[0], id="unknown", requires=frozenset(), build=unknown),
        replace(INSIGHTS[0], id="empty", requires=frozenset(), build=lambda ctx: []),
    ]
    story = await generate(hass, "home", 2025, lambda _: None, providers=[], insights=insights)
    assert story.skipped == {
        "meter": SKIP_REASONS["import_meters_missing"],
        "unknown": SKIP_REASONS["insufficient_data"],
        "empty": SKIP_REASONS["insufficient_data"],
    }


async def test_one_broken_insight_does_not_cost_the_recap(caplog: pytest.LogCaptureFixture) -> None:
    async def broken(_ctx: PeriodContext) -> list[Fact]:
        raise ValueError("private payload")

    ctx = PeriodContext(year_period(2025, ZoneInfo("UTC")), Inputs())
    found, reason = await _compute(SimpleNamespace(id="broken", compute=broken), ctx)
    assert found == []
    assert reason == "This insight could not be worked out."
    assert "ValueError" in caplog.text
    assert "private payload" not in caplog.text
