"""Additional catalogue facts use measured evidence and fail closed for missing sources."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Statistics, StatisticsMeta
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
import pytest

from custom_components.ha_wrapped.engine.redact import share
from custom_components.ha_wrapped.engine.types import Coverage, EntityActivity, Skip, Statistic
from custom_components.ha_wrapped.insights.catalogue import (
    CATALOGUE_INSIGHTS,
    areas_created,
    automation_cadence,
    automation_noisiest,
    automation_steadiest,
    automation_streak,
    biggest_energy_month,
    coffee_cycles,
    doorbell_rings,
    heating_cooling_hours,
    lights_on_hours,
    media_sources,
    motion_per_area,
    peak_power,
    quietest_day,
    recording_time,
    room_temperature_extremes,
    utility_totals,
    vacuum_runs,
)
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.home import EnergyProvider, RegistryProvider
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider

from .test_activity import START, activity_context


def test_activity_cards_do_not_invent_absent_days_or_source_labels() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture observations")
    ctx.inputs.activity_sources = ("S3",)
    ctx.inputs.event_sources = ("S4",)
    ctx.inputs.activity = {
        "binary_sensor.motion": EntityActivity(
            "binary_sensor.motion",
            "Motion",
            opened=3,
            device_class="motion",
            days={"2025-01-01": 12, "2025-01-03": 2},
        ),
        "binary_sensor.door": EntityActivity(
            "binary_sensor.door", "Door", opened=7, device_class="door"
        ),
        "media_player.tv": EntityActivity(
            "media_player.tv", "TV", media_sources={"Music": 7200, "HDMI": 3600}
        ),
        "media_player.other": EntityActivity(
            "media_player.other", "Other", media_sources={"Truncated": 99999}, media_incomplete=True
        ),
        "vacuum.robot": EntityActivity("vacuum.robot", "Robot", cleaning_starts=2),
        "event.doorbell": EntityActivity(
            "event.doorbell", "Doorbell", changes=4, device_class="doorbell"
        ),
        "event.button": EntityActivity("event.button", "Button", changes=80, device_class="button"),
        "switch.coffee": EntityActivity("switch.coffee", "Coffee", opened=5),
        "switch.light": EntityActivity("switch.light", "Light", opened=99),
    }
    ctx.inputs.rooms = {"binary_sensor.motion": "Kitchen", "binary_sensor.door": "Hall"}
    ctx.inputs.event_days = {
        "automation_triggered": {
            "automation.a": {"2025-01-01": 7, "2025-01-03": 2},
            "automation.b": {"2025-01-01": 9},
        }
    }
    quiet = quietest_day(ctx)[0]
    assert quiet.value == 2
    assert quiet.details["observed_day"] == "2025-01-03"  # Missing January 2 is not a zero.
    assert motion_per_area(ctx)[0].value == 3
    assert media_sources(ctx)[0].value == 2
    assert media_sources(ctx)[0].details["ranking"][0]["label"] == "TV: Music"
    assert automation_cadence(ctx)[0].value == 9
    assert automation_cadence(ctx)[0].sources == ("S4",)
    # Ties break by automation, then day; only the top five are kept.
    ctx.inputs.event_days["automation_triggered"]["automation.c"] = {
        f"2025-02-0{day}": 7 for day in range(1, 7)
    }
    ranking = automation_cadence(ctx)[0].details["ranking"]
    assert [(row["subject"], row["day"], row["value"]) for row in ranking] == [
        ("automation.b", "2025-01-01", 9),
        ("automation.a", "2025-01-01", 7),
        ("automation.c", "2025-02-01", 7),
        ("automation.c", "2025-02-02", 7),
        ("automation.c", "2025-02-03", 7),
    ]
    assert vacuum_runs(ctx)[0].value == 2
    assert doorbell_rings(ctx)[0].value == 4
    assert coffee_cycles(ctx)[0].value == 5
    ctx.inputs.activity["vacuum.robot"].cleaning_complete = False
    assert not vacuum_runs(ctx)


def test_heating_and_cooling_hours_count_only_reported_actions() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture observations")
    ctx.inputs.activity_sources = ("S3",)
    ctx.inputs.activity = {
        "climate.hall": EntityActivity(
            "climate.hall", "Private hall", seconds={"heating": 3 * 3600, "cooling": 1800}
        ),
        "climate.loft": EntityActivity("climate.loft", "Loft", seconds={"heating": 3600}),
        # A switch named like a heater is not a thermostat action.
        "switch.heater": EntityActivity("switch.heater", "Heater", seconds={"heating": 9000}),
    }
    fact = heating_cooling_hours(ctx)[0]
    assert fact.value == 4.5
    assert fact.unit == "hours"
    assert fact.label == "Recorded heating and cooling hours"
    assert fact.details["heating_hours"] == 4
    assert fact.details["cooling_hours"] == 0.5
    assert fact.details["ranking"] == [
        {"label": "Heating", "value": 4},
        {"label": "Cooling", "value": 0.5},
    ]
    assert share(fact, "comfort") == {"headline": fact.label, "rows": ["Heating", "Cooling"]}
    text = f"{fact.label} {fact.details['method']}".lower()
    assert not any(word in text for word in ("cost", "comfort", "kwh", "saved"))
    ctx.inputs.activity["climate.hall"].seconds = {"heat": 7200, "idle": 3600}
    ctx.inputs.activity["climate.loft"].seconds = {"off": 3600}
    assert not heating_cooling_hours(ctx)  # Modes, idle and off are never run time.


async def test_missing_sources_omit_every_additional_card() -> None:
    ctx = activity_context()
    for insight in CATALOGUE_INSIGHTS:
        assert await insight.compute(ctx) == []


def test_statistics_cards_preserve_units_timestamps_and_configured_groups() -> None:
    ctx = activity_context()
    ctx.inputs.statistics = {
        "grid": Statistic(
            "grid",
            "Grid",
            "kWh",
            "energy",
            START,
            ctx.period.end,
            8,
            10,
            months={"2025-01": 7, "2025-02": 3},
        ),
        "water": Statistic("water", "Water", "m³", "volume", START, ctx.period.end, 8, 2),
        "gas": Statistic("gas", "Gas", "kWh", "energy", START, ctx.period.end, 8, 5),
        "power": Statistic(
            "power", "Power", "W", "power", START, ctx.period.end, 8, maximum=1500, maximum_at=START
        ),
        "temp": Statistic(
            "temp",
            "Temp",
            "°C",
            "temperature",
            START,
            ctx.period.end,
            8,
            minimum=-2,
            maximum=29,
            minimum_at=START,
            maximum_at=START + timedelta(hours=1),
        ),
    }
    ctx.inputs.energy = {"import": ("grid",), "water": ("water",), "gas": ("gas",)}
    ctx.inputs.area_temperatures = {"temp": "Patio", "missing": "Unavailable"}
    assert biggest_energy_month(ctx)[0].value == 7
    assert biggest_energy_month(ctx)[0].details["month"] == "2025-01"
    assert [(fact.value, fact.unit) for fact in utility_totals(ctx)] == [(5, "kWh"), (2, "m³")]
    assert peak_power(ctx)[0].value == 1500
    assert peak_power(ctx)[0].details["hour"] == START.isoformat()
    assert room_temperature_extremes(ctx)[0].details["minimum"] == -2
    glitch = replace(ctx.inputs.statistics["temp"], minimum=-127)
    ctx.inputs.statistics["temp"] = glitch
    assert not room_temperature_extremes(ctx)  # A sensor error is never a record.
    ctx.inputs.statistics["temp"] = replace(glitch, minimum=-2)
    ctx.inputs.energy["import"] = ("grid", "missing")
    ctx.inputs.energy["water"] = ("water", "gas")
    with pytest.raises(Skip) as skip:
        biggest_energy_month(ctx)
    assert skip.value.reason == "import_meters_missing"
    assert "grid import meter" in skip.value.message
    assert len(utility_totals(ctx)) == 1  # Incompatible units cannot be added.
    ctx.inputs.uptime_coverage = Coverage(START, ctx.period.end, None, "Verified sessions")
    ctx.inputs.uptime_sources = ("S3.sessions",)
    ctx.inputs.uptime_seconds = 7200
    assert recording_time(ctx)[0].value == 2


async def test_area_inventory_and_utilities_apply_exclusions(hass: HomeAssistant) -> None:
    areas = ar.async_get(hass)
    included = areas.async_create("Kitchen")
    excluded = areas.async_create("Private")
    hass.states.async_set("sensor.kitchen", "20", {"device_class": "temperature"})
    hass.states.async_set("sensor.private", "20", {"device_class": "temperature"})
    areas.async_update(included.id, temperature_entity_id="sensor.kitchen")
    areas.async_update(excluded.id, temperature_entity_id="sensor.private")
    ctx = activity_context()
    policy = SourcePolicy(excluded_areas=frozenset({excluded.id}))
    await RegistryProvider(hass, policy).collect(ctx)
    assert len(ctx.inputs.areas) == 1
    assert ctx.inputs.area_temperatures == {"sensor.kitchen": "Kitchen"}
    ctx.inputs.areas = (START,)
    assert areas_created(ctx)[0].value == 1
    hass.config.components.add("energy")
    prefs = {
        "energy_sources": [
            {"type": "gas", "stat_energy_from": "sensor.gas"},
            {"type": "water", "stat_energy_from": "sensor.water"},
        ],
        "device_consumption": [],
    }
    with patch(
        "custom_components.ha_wrapped.providers.home.async_get_energy_manager",
        return_value=SimpleNamespace(data=prefs),
    ):
        await EnergyProvider(hass, SourcePolicy(patterns=("sensor.water",))).collect(ctx)
    assert ctx.inputs.energy["gas"] == ("sensor.gas",)
    assert not ctx.inputs.energy["water"]


async def test_real_statistics_helpers_convert_power_and_volume(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    def seed_statistics() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            for index, (sid, unit, cumulative) in enumerate(
                (
                    ("sensor.power", "kW", False),
                    ("sensor.water", "L", True),
                    ("sensor.last_clean", "m²", False),
                ),
                9800,
            ):
                meta = {
                    "id": index,
                    "statistic_id": sid,
                    "source": "recorder",
                    "unit_of_measurement": unit,
                    "has_sum": cumulative,
                    "has_mean": not cumulative,
                }
                if "mean_type" in StatisticsMeta.__table__.columns:
                    meta["mean_type"] = int(not cumulative)
                conn.execute(StatisticsMeta.__table__.insert(), meta)
                conn.execute(
                    Statistics.__table__.insert(),
                    [
                        {
                            "metadata_id": index,
                            "start_ts": (START + timedelta(hours=hour)).timestamp(),
                            "sum": 1000 + hour * 100 if cumulative else None,
                            "mean": None if cumulative else 2,
                            "min": None if cumulative else 1,
                            "max": None if cumulative else 3,
                        }
                        for hour in (-1, 0, 1)
                    ],
                )

    await recorder_mock.async_add_executor_job(seed_statistics)
    ctx = activity_context()
    await StatisticsProvider(hass).collect(ctx)
    assert ctx.inputs.statistics["sensor.power"].maximum == 3000
    assert ctx.inputs.statistics["sensor.power"].unit == "W"
    assert ctx.inputs.statistics["sensor.water"].total == pytest.approx(0.2)
    assert ctx.inputs.statistics["sensor.water"].unit == "m³"
    assert "sensor.last_clean" not in ctx.inputs.statistics  # Last-run area is not cumulative area.


def test_automation_steadiness_and_noise_need_a_week_and_never_claim_success() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture observations")
    ctx.inputs.event_sources = ("S4",)
    week = [f"2025-03-{day:02d}" for day in range(1, 31)]
    ctx.inputs.event_days = {
        "automation_triggered": {
            # Every day of the month, once.
            "automation.porch": dict.fromkeys(week, 1),
            # Ten days, forty triggers each: noisiest, less steady.
            "automation.fan": dict.fromkeys(week[:10], 40),
            # One huge burst is never ranked, nor a zero-count day counted.
            "automation.burst": {"2025-03-01": 500, "2025-03-02": 0},
            # Exactly a week is enough; six days is not.
            "automation.week": dict.fromkeys(week[:7], 2),
            "automation.short": dict.fromkeys(week[:6], 2),
        }
    }
    steady = automation_steadiest(ctx)[0]
    assert steady.value == 30
    assert steady.unit == "days"
    assert [row["subject"] for row in steady.details["ranking"]] == [
        "automation.porch",
        "automation.fan",
        "automation.week",
    ]
    assert steady.details["ranking"][1]["triggers"] == 400
    noisy = automation_noisiest(ctx)[0]
    assert noisy.value == 40
    assert [row["subject"] for row in noisy.details["ranking"]] == [
        "automation.fan",
        "automation.week",
        "automation.porch",
    ]
    for fact in (steady, noisy):
        assert "reliab" not in fact.label.lower()
        assert "not ranked" in fact.details["method"]
    ctx.inputs.event_days["automation_triggered"] = {"automation.short": dict.fromkeys(week[:6], 2)}
    for insight in (automation_steadiest, automation_noisiest):
        with pytest.raises(Skip) as skip:
            insight(ctx)
        assert skip.value.reason == "automation_too_few_days"
        assert "7 observed days" in skip.value.message
    # No triggers at all is ordinary missing data, not a too-short history.
    ctx.inputs.event_days["automation_triggered"] = {"automation.idle": {"2025-03-01": 0}}
    assert not automation_steadiest(ctx)
    assert not automation_noisiest(ctx)


def test_automation_streak_counts_unbroken_trigger_days() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture observations")
    ctx.inputs.event_sources = ("S4",)
    march = [f"2025-03-{day:02d}" for day in range(1, 32)]
    ctx.inputs.event_days = {
        "automation_triggered": {
            # 25 active days, but a missing March 11 and a zero-count March 21 split them.
            "automation.gappy": {
                **dict.fromkeys(march[:10], 3),
                **dict.fromkeys(march[11:20], 1),
                "2025-03-21": 0,
                **dict.fromkeys(march[21:27], 5),
            },
            # Two 8-day runs: the earlier one is kept.
            "automation.twice": {**dict.fromkeys(march[0:8], 1), **dict.fromkeys(march[20:28], 1)},
            # Ties with "twice" on length but starts later.
            "automation.later": dict.fromkeys(march[5:13], 9),
            # The streak crosses a month boundary.
            "automation.porch": {**dict.fromkeys(march[18:], 1), "2025-04-01": 1, "2025-04-02": 1},
            # Six consecutive days is not a streak.
            "automation.short": dict.fromkeys(march[:6], 50),
        }
    }
    fact = automation_streak(ctx)[0]
    assert fact.value == 15
    assert fact.unit == "days"
    assert fact.sources == ("S4",)
    assert [
        (row["subject"], row["value"], row["start"], row["end"]) for row in fact.details["ranking"]
    ] == [
        ("automation.porch", 15, "2025-03-19", "2025-04-02"),
        ("automation.gappy", 10, "2025-03-01", "2025-03-10"),
        ("automation.twice", 8, "2025-03-01", "2025-03-08"),
        ("automation.later", 8, "2025-03-06", "2025-03-13"),
    ]
    assert "not ranked" in fact.details["method"]
    ctx.inputs.event_days["automation_triggered"] = {
        "automation.short": dict.fromkeys(march[:6], 50),
        "automation.split": {**dict.fromkeys(march[:6], 1), **dict.fromkeys(march[7:13], 1)},
    }
    assert not automation_streak(ctx)


def test_lights_on_hours_rank_assigned_rooms_only() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture observations")
    ctx.inputs.activity_sources = ("S3",)
    ctx.inputs.activity = {
        "light.kitchen_a": EntityActivity(
            "light.kitchen_a", "Kitchen A", seconds={"on": 7200, "off": 3600}
        ),
        "light.kitchen_b": EntityActivity("light.kitchen_b", "Kitchen B", seconds={"on": 1800}),
        "light.hall": EntityActivity("light.hall", "Hall", seconds={"on": 3600}),
        "light.garden": EntityActivity("light.garden", "Garden", seconds={"on": 3600}),
        # Unassigned lights, other domains and off-only lights never rank.
        "light.loose": EntityActivity("light.loose", "Loose", seconds={"on": 99_999}),
        "switch.kettle": EntityActivity("switch.kettle", "Kettle", seconds={"on": 99_999}),
        "light.cellar": EntityActivity("light.cellar", "Cellar", seconds={"off": 3600}),
    }
    ctx.inputs.rooms = {
        "light.kitchen_a": "Kitchen",
        "light.kitchen_b": "Kitchen",
        "light.hall": "Hall",
        "light.garden": "Garden",
        "switch.kettle": "Kitchen",
        "light.cellar": "Cellar",
    }
    fact = lights_on_hours(ctx)[0]
    assert fact.value == 2.5
    assert fact.unit == "hours"
    assert fact.details["ranking"] == [
        {"label": "Kitchen", "value": 2.5},
        {"label": "Garden", "value": 1.0},
        {"label": "Hall", "value": 1.0},
    ]
    assert "Loose" not in str(fact.as_dict())
    ctx.inputs.rooms = {"light.loose": ""}
    assert not lights_on_hours(ctx)
