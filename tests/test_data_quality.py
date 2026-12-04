"""Real installs exposed raw IDs, sensor glitches as records and noisy number formats."""

from __future__ import annotations

from datetime import UTC, datetime

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.ha_wrapped.engine.runner import _entity_names
from custom_components.ha_wrapped.engine.types import (
    Coverage,
    EntityActivity,
    Inputs,
    Statistic,
    readable_id,
)
from custom_components.ha_wrapped.insights.activity import busiest_day, media_played
from custom_components.ha_wrapped.insights.catalogue import (
    automation_cadence,
    peak_power,
    quietest_day,
)
from custom_components.ha_wrapped.insights.home import (
    co2_peak,
    display,
    humidity_range,
    temperature_extremes,
)
from custom_components.ha_wrapped.providers.statistics import _statistic_name

from .test_activity import START, activity_context


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        (213.0, "starts", "213 starts"),
        (191.0, "count", "191"),
        (14083069.0, "changes", "14,083,069 changes"),
        (2150.818, "kWh", "2,151 kWh"),
        (25.66, "days", "25.7 days"),
        (60.999, "%", "61 %"),
        (1.5, "kWh", "1.5 kWh"),
        (0.25, "%", "0.25 %"),
    ],
)
def test_display_keeps_whole_numbers_whole(value: float, unit: str, expected: str) -> None:
    assert display(value, unit) == expected


async def test_rankings_use_friendly_names_even_from_saved_rollups(hass: HomeAssistant) -> None:
    """Roll-ups store bare IDs; the runner resolves names for admitted entities only."""
    hass.states.async_set("media_player.tv", "playing", {"friendly_name": "Living Room TV"})
    er.async_get(hass).async_get_or_create(
        "script", "test", "lightbar", suggested_object_id="lightbar", original_name="Lightbar"
    )
    hass.states.async_set("sensor.unrelated", "1", {"friendly_name": "Never ranked"})
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture")
    ctx.inputs.activity = {
        "media_player.tv": EntityActivity(
            "media_player.tv", "media_player.tv", seconds={"playing": 7200}
        ),
        "media_player.gone": EntityActivity(
            "media_player.gone", "media_player.gone", seconds={"playing": 3600}
        ),
    }
    ctx.inputs.events = {"script_started": {"script.lightbar": 4}}
    ctx.inputs.event_days = {"automation_triggered": {"automation.fan": {"2025-01-01": 3}}}
    ctx.inputs.entity_names = _entity_names(hass, ctx.inputs)
    assert "sensor.unrelated" not in ctx.inputs.entity_names
    assert ctx.inputs.entity_names["script.lightbar"] == "Lightbar"

    fact = media_played(ctx)[0]
    labels = [row["label"] for row in fact.details["ranking"]]
    assert labels == ["Living Room TV", "Gone"]  # A removed entity reads as words.
    assert fact.label == "Your most-played media player"
    assert fact.value == 2  # The leader, never a sum: one TV is often several entities.

    cadence = automation_cadence(ctx)[0]
    assert cadence.details["ranking"][0]["subject"] == "automation.fan"


def test_glitched_sensor_peaks_never_become_records() -> None:
    ctx = activity_context()
    end = ctx.period.end
    ctx.inputs.statistics = {
        "co2_glitch": Statistic(
            "co2_glitch", "CO2", "ppm", "co2", START, end, 8, 0, None, 400, 21293
        ),
        "co2_real": Statistic(
            "co2_real", "Office CO2", "ppm", "co2", START, end, 8, 0, None, 410, 1900
        ),
        "rh_glitch": Statistic(
            "rh_glitch", "Bath", "%", "humidity", START, end, 8, 0, None, -5, 80
        ),
        "rh_real": Statistic("rh_real", "Bedroom", "%", "humidity", START, end, 8, 0, None, 30, 60),
        "t_glitch": Statistic(
            "t_glitch", "Attic", "°C", "temperature", START, end, 8, 0, None, 5, 850
        ),
        "t_real": Statistic(
            "t_real", "Kitchen", "°F", "temperature", START, end, 8, 0, None, 50, 95
        ),
    }
    for item in ctx.inputs.statistics.values():
        item.minimum_at = item.maximum_at = START
    assert co2_peak(ctx)[0].value == 1900
    assert humidity_range(ctx)[0].value == 60
    assert humidity_range(ctx)[0].details["minimum"] == 30
    assert round(temperature_extremes(ctx)[0].value) == 35  # 95 °F, never the 850 °C glitch.

    ctx.inputs.statistics = {"only": ctx.inputs.statistics["co2_glitch"]}
    assert co2_peak(ctx) == []


def test_headlines_read_like_sentences() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture")
    ctx.inputs.activity = {
        "light.a": EntityActivity("light.a", "A", days={"2025-01-02": 9, "2025-01-03": 4})
    }
    day = busiest_day(ctx)[0]
    assert day.label == "Your busiest day: Thursday, January 2"
    assert day.details["date"] == "2025-01-02"

    ctx.inputs.statistics = {
        "power": Statistic(
            "power", "Washer", "W", "power", START, ctx.period.end, 8, 0, None, 0, 1195
        )
    }
    ctx.inputs.statistics["power"].maximum_at = START
    assert peak_power(ctx)[0].label == "Biggest power spike: Washer"


def test_inputs_default_to_no_names() -> None:
    assert Inputs().entity_names == {}
    ctx = activity_context()
    assert ctx.name("light.x") == "X"
    assert ctx.name("light.x", "Desk lamp") == "Desk lamp"
    ctx.inputs.entity_names["light.x"] = "Resolved"
    assert ctx.name("light.x", "Desk lamp") == "Resolved"


def test_removed_entities_read_as_words() -> None:
    assert readable_id("automation.shelly_gen2_mqtt_discovery") == "Shelly gen2 mqtt discovery"
    assert readable_id("vacuum.jaws_2026") == "Jaws 2026"
    assert readable_id("broken") == "broken"


def test_quietest_day_skips_partly_observed_days() -> None:
    """Today is still running, so it must never be called the quietest day."""
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(
        datetime(2025, 1, 2, 11, 12, tzinfo=UTC),
        datetime(2025, 1, 5, 16, 42, tzinfo=UTC),
        None,
        "x",
    )
    ctx.inputs.activity = {
        "light.a": EntityActivity(
            "light.a",
            "A",
            days={"2025-01-02": 1, "2025-01-03": 9, "2025-01-04": 4, "2025-01-05": 2},
        )
    }
    fact = quietest_day(ctx)[0]
    assert fact.details["observed_day"] == "2025-01-04"
    assert fact.label == "Your quietest day: Saturday, January 4"
    ctx.inputs.activity = {
        "light.a": EntityActivity("light.a", "A", days={"2025-01-02": 1, "2025-01-05": 2})
    }
    assert quietest_day(ctx) == []


async def test_statistics_use_the_full_friendly_name(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.washer_power", "5", {"friendly_name": "Washing Machine Power"})
    entry = er.async_get(hass).async_get_or_create(
        "sensor", "test", "washer", suggested_object_id="washer_power", original_name="Power"
    )
    assert _statistic_name(hass, "sensor.washer_power", {}, entry) == "Washing Machine Power"
    assert _statistic_name(hass, "sensor.gone", {"name": "Old meter"}, None) == "Old meter"
    assert _statistic_name(hass, "sensor.gone", {}, None) == "sensor.gone"
