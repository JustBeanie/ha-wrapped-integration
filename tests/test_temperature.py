"""Location classification requires user choices, scoped sources and measured temperatures."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Statistics, StatisticsMeta
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import (
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    DEFAULT_OPTIONS,
)
from custom_components.ha_wrapped.diagnostics import async_get_config_entry_diagnostics
from custom_components.ha_wrapped.engine.fun import quip
from custom_components.ha_wrapped.engine.redact import share
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    EntityActivity,
    Inputs,
    Period,
    PeriodContext,
    Statistic,
)
from custom_components.ha_wrapped.insights.home import temperature_extremes
from custom_components.ha_wrapped.insights.temperature import (
    TEMPERATURE_INSIGHTS,
    hottest_day,
    indoor_extremes,
    outdoor_extremes,
)
from custom_components.ha_wrapped.models import RecapKey, Settings
from custom_components.ha_wrapped.providers.access import SourcePolicy, async_source_policy
from custom_components.ha_wrapped.providers.home import RegistryProvider
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.providers.statistics_checkpoints import encode, restore

from .test_activity import START, activity_context


def test_classification_keeps_units_rooms_and_home_local_dates_separate() -> None:
    ctx = activity_context()
    ctx = replace(ctx, period=replace(ctx.period, zone=ZoneInfo("America/Denver")))
    for sid, unit, low, high in (
        ("sensor.kitchen", "°F", 68, 86),
        ("sensor.bedroom", "K", 282.15, 295.15),
        ("sensor.middle", "°C", 15, 25),
        ("sensor.patio", "°C", -10, 40),
        ("sensor.cpu", "°C", 20, 100),
    ):
        ctx.inputs.statistics[sid] = Statistic(
            sid,
            sid,
            unit,
            "temperature",
            START,
            ctx.period.end,
            8,
            minimum=low,
            maximum=high,
            minimum_at=START,
            maximum_at=START + timedelta(hours=1),
        )
    ctx.inputs.temperature_places = {
        "sensor.kitchen": "indoor",
        "sensor.bedroom": "indoor",
        "sensor.middle": "indoor",
        "sensor.patio": "outdoor",
    }
    ctx.inputs.rooms = {
        "sensor.kitchen": "Kitchen",
        "sensor.bedroom": "Bedroom",
        "sensor.patio": "Patio",
    }
    ctx.inputs.statistics["sensor.middle"].samples = 1
    inside = indoor_extremes(ctx)[0]
    assert inside.value == 30
    assert inside.details["minimum"] == pytest.approx(9)
    assert inside.details["maximum_room"] == "Kitchen"
    assert inside.details["minimum_room"] == "Bedroom"
    assert inside.details["maximum_date"] == "2024-12-31"
    assert inside.details["minimum_date"] == "2024-12-31"
    assert inside.unit == "°C"
    assert inside.sources == ("S1", "S5")
    assert (
        inside.coverage.fraction == 0.125
    )  # Include the sparsest considered sensor, not just winners.
    outside = outdoor_extremes(ctx)[0]
    assert outside.value == 40
    assert outside.details["minimum"] == -10
    assert "sensor.cpu" not in inside.details["statistic_ids"]
    assert not temperature_extremes(ctx)  # Selected placement replaces the unclassified mixed card.
    ctx.inputs.temperature_places.clear()
    assert not indoor_extremes(ctx)
    assert not outdoor_extremes(ctx)
    assert temperature_extremes(ctx)


async def test_selected_sources_obey_area_overrides_and_exclusions(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    rooms = ar.async_get(hass)
    kitchen, private = rooms.async_create("Kitchen"), rooms.async_create("Private")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("fixture", "temperature")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=private.id)
    registry = er.async_get(hass)
    sensor = registry.async_get_or_create(
        "sensor", "fixture", "ambient", config_entry=config_entry, device_id=device.id
    )
    registry.async_update_entity(sensor.entity_id, area_id=kitchen.id, name="Ambient")
    policy = await async_source_policy(hass, "home", None, excluded_areas=frozenset({private.id}))
    ctx = activity_context()
    await RegistryProvider(
        hass,
        policy,
        indoor_temperatures=(sensor.entity_id,),
        outdoor_temperatures=("sensor.patio",),
    ).collect(ctx)
    assert ctx.inputs.temperature_places == {sensor.entity_id: "indoor", "sensor.patio": "outdoor"}
    assert ctx.inputs.rooms[sensor.entity_id] == "Kitchen"
    blocked = activity_context()
    await RegistryProvider(
        hass, replace(policy, patterns=(sensor.entity_id,)), indoor_temperatures=(sensor.entity_id,)
    ).collect(blocked)
    assert not blocked.inputs.temperature_places
    conflicted = activity_context()
    await RegistryProvider(
        hass,
        SourcePolicy(),
        indoor_temperatures=(sensor.entity_id,),
        outdoor_temperatures=(sensor.entity_id,),
    ).collect(conflicted)
    assert not conflicted.inputs.temperature_places
    assert "S5.temperature" in conflicted.inputs.unavailable


async def test_placement_changes_invalidate_cached_recaps_and_diagnostics_redact_ids(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    entry = setup_integration
    jobs = entry.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await jobs.async_get_recap(key) is not None
    before = jobs.settings.privacy_token(0)
    selected = {
        **entry.options,
        CONF_INDOOR_TEMPERATURES: ["sensor.private_room"],
        CONF_OUTDOOR_TEMPERATURES: ["sensor.private_patio"],
    }
    hass.config_entries.async_update_entry(entry, options=selected)
    await hass.async_block_till_done()
    assert jobs.settings.privacy_token(0) != before
    assert await jobs.async_get_recap(key) is None
    swapped = Settings.from_options(
        {
            **selected,
            CONF_INDOOR_TEMPERATURES: ["sensor.private_patio"],
            CONF_OUTDOOR_TEMPERATURES: ["sensor.private_room"],
        }
    )
    assert swapped.privacy_token(0) != jobs.settings.privacy_token(0)
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["options"][CONF_INDOOR_TEMPERATURES] == "**REDACTED**"
    assert diagnostics["options"][CONF_OUTDOOR_TEMPERATURES] == "**REDACTED**"
    assert Settings.from_options(DEFAULT_OPTIONS).indoor_temperatures == ()


def test_missing_extrema_dates_and_non_temperature_sources_do_not_prove_location() -> None:
    ctx = activity_context()
    ctx.inputs.temperature_places = {"sensor.power": "indoor", "sensor.no_dates": "outdoor"}
    ctx.inputs.statistics = {
        "sensor.power": Statistic(
            "sensor.power",
            "Power",
            "W",
            "power",
            minimum=1,
            maximum=100,
            minimum_at=START,
            maximum_at=START,
        ),
        "sensor.no_dates": Statistic(
            "sensor.no_dates", "Temperature", "°C", "temperature", minimum=1, maximum=20
        ),
    }
    assert not indoor_extremes(ctx)
    assert not outdoor_extremes(ctx)


def outdoor(sid: str, unit: str, days: dict[str, tuple[float, int]]) -> Statistic:
    """Build a plausible selected sensor whose daily means are already reduced."""
    return Statistic(
        sid,
        sid,
        unit,
        "temperature",
        START,
        START + timedelta(days=3),
        72,
        minimum=-5,
        maximum=40,
        minimum_at=START,
        maximum_at=START,
        days=days,
    )


def test_hottest_day_averages_outdoor_sensors_and_pairs_the_days_changes() -> None:
    ctx = activity_context()
    ctx.inputs.temperature_places = {
        "sensor.patio": "outdoor",
        "sensor.garden": "outdoor",
        "sensor.glitch": "outdoor",
        "sensor.lounge": "indoor",
    }
    ctx.inputs.statistics = {
        "sensor.patio": outdoor(
            "sensor.patio",
            "°C",
            {
                "2025-01-01": (24 * 30.0, 24),
                "2025-01-02": (24 * 31.0, 24),
                "2025-01-03": (10 * 45.0, 10),  # Partial day: never the hottest.
            },
        ),
        "sensor.garden": outdoor(
            "sensor.garden", "°F", {"2025-01-01": (24 * 86.0, 24), "2025-01-02": (24 * 86.0, 24)}
        ),
        "sensor.glitch": replace(
            outdoor("sensor.glitch", "°C", {"2025-01-01": (24 * 90.0, 24)}), maximum=500
        ),
        "sensor.lounge": outdoor("sensor.lounge", "°C", {"2025-01-01": (24 * 50.0, 24)}),
    }
    fact = hottest_day(ctx)[0]
    assert fact.value == pytest.approx(30.5)  # (31 °C + 86 °F) / 2 on January 2.
    assert fact.unit == "°C"
    assert fact.label == "Your hottest day: Thursday, January 2"
    assert fact.details["date"] == "2025-01-02"
    assert fact.details["sensors"] == 2
    assert fact.details["statistic_ids"] == ["sensor.garden", "sensor.patio"]
    assert "changes" not in fact.details
    assert "minimum" not in fact.details  # A big number, not the extremes comparison.
    assert fact.sources == ("S1", "S5")
    assert quip(fact) is None
    assert share(fact, "comfort")["headline"] == fact.label
    ctx.inputs.capabilities.add(Capability.ACTIVITY)
    ctx.inputs.activity_sources = ("S3",)
    ctx.inputs.activity_coverage = Coverage(START, START + timedelta(days=3), None, "Fixture")
    ctx.inputs.activity = {
        "light.kitchen": EntityActivity(
            "light.kitchen", "Kitchen", days={"2025-01-02": 1200, "2025-01-01": 5}
        ),
        "switch.fan": EntityActivity("switch.fan", "Fan", days={"2025-01-02": 34}),
    }
    paired = hottest_day(ctx)[0]
    assert paired.details["changes"] == 1234
    assert paired.sources == ("S1", "S5", "S3")
    assert quip(paired) == "A Thursday at 30.5 °C, and 1,234 changes at home."
    ctx.inputs.activity = {
        "switch.fan": EntityActivity("switch.fan", "Fan", days={"2025-01-02": 1}),
    }
    assert quip(hottest_day(ctx)[0]) == "A Thursday at 30.5 °C, and 1 change at home."


@pytest.mark.parametrize(
    ("changes", "covered"),
    [
        (0, (0, 72)),  # No recorded changes that day.
        (12, (30, 72)),  # History starts during the hottest day.
        (12, (0, 40)),  # History ends during it.
        (12, None),  # No observed history bounds at all.
    ],
)
def test_hottest_day_omits_changes_without_evidence(
    changes: int, covered: tuple[int, int] | None
) -> None:
    ctx = activity_context()
    ctx.inputs.temperature_places = {"sensor.patio": "outdoor"}
    ctx.inputs.statistics = {
        "sensor.patio": outdoor("sensor.patio", "°C", {"2025-01-02": (24 * 31.0, 24)})
    }
    ctx.inputs.capabilities.add(Capability.ACTIVITY)
    ctx.inputs.activity_sources = ("S3",)
    if covered:
        start, end = (START + timedelta(hours=hours) for hours in covered)
        ctx.inputs.activity_coverage = Coverage(start, end, None, "Fixture")
    ctx.inputs.activity = {
        "switch.fan": EntityActivity("switch.fan", "Fan", days={"2025-01-02": changes})
    }
    fact = hottest_day(ctx)[0]
    assert "changes" not in fact.details
    assert fact.sources == ("S1", "S5")
    assert quip(fact) is None


def test_hottest_day_ties_choose_the_earlier_date_and_skip_without_outdoor_sensors() -> None:
    ctx = activity_context()
    ctx.inputs.statistics = {
        "sensor.patio": outdoor(
            "sensor.patio", "°C", {"2025-01-02": (24 * 20.0, 24), "2025-01-01": (24 * 20.0, 24)}
        )
    }
    assert not hottest_day(ctx)  # No outdoor placement selected: nothing is guessed.
    ctx.inputs.temperature_places = {"sensor.patio": "indoor"}
    assert not hottest_day(ctx)
    ctx.inputs.temperature_places = {"sensor.patio": "outdoor"}
    assert hottest_day(ctx)[0].details["date"] == "2025-01-01"
    ctx.inputs.statistics["sensor.patio"].days = {"2025-01-01": (17 * 20.0, 17)}
    assert not hottest_day(ctx)
    assert TEMPERATURE_INSIGHTS[-1].id == "hottest_day"


async def test_statistics_reduce_outdoor_daily_means_on_local_dates(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    zone = ZoneInfo("America/Denver")  # UTC-7: 07:00 UTC is local midnight.

    def seed_statistics() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            for index, (sid, unit) in enumerate(
                (("sensor.patio", "°F"), ("sensor.lounge", "°C")), 9850
            ):
                meta = {
                    "id": index,
                    "statistic_id": sid,
                    "source": "recorder",
                    "unit_of_measurement": unit,
                    "has_sum": False,
                    "has_mean": True,
                }
                if "mean_type" in StatisticsMeta.__table__.columns:
                    meta["mean_type"] = 1
                conn.execute(StatisticsMeta.__table__.insert(), meta)
                conn.execute(
                    Statistics.__table__.insert(),
                    [
                        {
                            "metadata_id": index,
                            "start_ts": (START + timedelta(hours=hour)).timestamp(),
                            # 50 °F (10 °C) before local midnight on Jan 1, 68 °F (20 °C) after.
                            "mean": 50 if hour < 7 else 68,
                            "min": 50 if hour < 7 else 68,
                            "max": 50 if hour < 7 else 68,
                        }
                        for hour in range(31)
                    ],
                )

    await recorder_mock.async_add_executor_job(seed_statistics)
    ctx = PeriodContext(Period(START, START + timedelta(days=2), zone), Inputs())
    ctx.inputs.temperature_places = {"sensor.patio": "outdoor", "sensor.lounge": "indoor"}
    await StatisticsProvider(hass).collect(ctx)
    patio = ctx.inputs.statistics["sensor.patio"]
    assert patio.days == {
        "2024-12-31": (pytest.approx(70.0), 7),
        "2025-01-01": (pytest.approx(480.0), 24),
    }
    assert not ctx.inputs.statistics["sensor.lounge"].days  # Indoor sensors keep no days.
    fact = hottest_day(ctx)[0]
    assert fact.details["date"] == "2025-01-01"
    assert fact.value == pytest.approx(20.0)
    raw = encode(patio)
    assert raw["days"]["2025-01-01"] == [pytest.approx(480.0), 24]
    restored = restore(patio, raw)
    assert restored is not None
    assert restored.days == patio.days
