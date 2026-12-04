"""1.1 fixes from a real home: one TV as several entities, nested meters, helper entries."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.engine.runner import _entity_groups, _entity_names, _same_name
from custom_components.ha_wrapped.engine.types import Coverage, EntityActivity, Statistic
from custom_components.ha_wrapped.insights.activity import media_played, most_toggled
from custom_components.ha_wrapped.insights.catalogue import media_sources
from custom_components.ha_wrapped.insights.home import top_consumer
from custom_components.ha_wrapped.providers.home import EnergyProvider, RegistryProvider

from .test_activity import START, activity_context


def _player(entity_id: str, hours: float, **sources: float) -> EntityActivity:
    return EntityActivity(
        entity_id,
        entity_id,
        seconds={"playing": hours * 3600},
        media_sources={name: value * 3600 for name, value in sources.items()},
    )


async def test_one_tv_ranks_once_under_its_device_name(hass: HomeAssistant) -> None:
    """Cast, ADB and the TV's own integration overlap: one row, the largest value."""
    entry = MockConfigEntry(domain="fixture")
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("fixture", "tv")}, name="Living Room TV"
    )
    entities = er.async_get(hass)
    for object_id in ("living_room_tv", "shield"):
        entities.async_get_or_create(
            "media_player",
            "fixture",
            object_id,
            suggested_object_id=object_id,
            device_id=device.id,
        )
    hass.states.async_set("media_player.shield", "playing", {"friendly_name": "SHIELD"})
    hass.states.async_set("media_player.kitchen", "playing", {"friendly_name": "Kitchen"})
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture")
    ctx.inputs.activity = {
        "media_player.living_room_tv": _player("media_player.living_room_tv", 6, Netflix=4),
        "media_player.shield": _player("media_player.shield", 5, Netflix=5, Plex=1),
        # No device: the same name in the same (no) area is the same TV.
        "media_player.living_room_tv_2": _player("media_player.living_room_tv_2", 2),
        "media_player.living_room_tv_3": _player("media_player.living_room_tv_3", 1),
        "media_player.kitchen": _player("media_player.kitchen", 3),
    }
    ctx.inputs.entity_names = _entity_names(hass, ctx.inputs)
    ctx.inputs.entity_groups = _entity_groups(hass, ctx.inputs)

    fact = media_played(ctx)[0]
    rows = [(row["label"], row["value"]) for row in fact.details["ranking"]]
    assert rows == [("Living Room TV", 6), ("Kitchen", 3), ("Living room tv 2", 2)]
    assert fact.value == 6  # The leader, never a sum across one TV's entities.

    sources = media_sources(ctx)[0].details["ranking"]
    assert [(row["label"], row["value"]) for row in sources] == [
        ("Living Room TV: Netflix", 5),
        ("Living Room TV: Plex", 1),
    ]


def test_without_groups_each_entity_is_its_own_row() -> None:
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture")
    ctx.inputs.activity = {
        "media_player.a": _player("media_player.a", 2),
        "media_player.b": _player("media_player.b", 1),
    }
    assert len(media_played(ctx)[0].details["ranking"]) == 2


def test_lights_on_one_device_stay_separate() -> None:
    """A two-relay switch is two loads: only media players merge by device."""
    ctx = activity_context()
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture")
    ctx.inputs.activity = {
        "switch.relay_1": EntityActivity("switch.relay_1", "Relay 1", changes=4),
        "switch.relay_2": EntityActivity("switch.relay_2", "Relay 2", changes=3),
    }
    ctx.inputs.entity_groups = {
        "switch.relay_1": ("device:x", "Shelly"),
        "switch.relay_2": ("device:x", "Shelly"),
    }
    labels = [row["label"] for row in most_toggled(ctx)[0].details["ranking"]]
    assert labels == ["Relay 1", "Relay 2"]


def test_same_name_ignores_case_underscores_and_trailing_numbers() -> None:
    assert _same_name("living_room_tv_2") == _same_name("Living Room TV") == "living room tv"


def _meter(sid: str, name: str, kwh: float) -> Statistic:
    return Statistic(sid, name, "kWh", "energy", START, START, 8, kwh)


def test_nested_meters_are_subtracted_from_their_parent() -> None:
    ctx = activity_context()
    ctx.inputs.statistics = {
        "ups": _meter("ups", "Desk UPS", 300),
        "pc": _meter("pc", "Desk PC", 200),
        "monitor": _meter("monitor", "Monitor", 120),
        "heater": _meter("heater", "Heater", 150),
        "strip": _meter("strip", "Strip", 10),
        "lamp": _meter("lamp", "Lamp", 10),
    }
    ctx.inputs.energy = {"device": tuple(ctx.inputs.statistics)}
    ctx.inputs.energy_parents = {
        "pc": "ups",
        "monitor": "ups",
        "lamp": "strip",
        "gone": "ups",  # A child that isn't a selected device meter changes nothing.
    }
    fact = top_consumer(ctx)[0]
    rows = [(row["label"], row["value"]) for row in fact.details["ranking"]]
    # The UPS's own use is 300 - 200 - 120 < 0, and the strip's is 0: neither ranks.
    assert rows == [("Desk PC", 200), ("Heater", 150), ("Monitor", 120), ("Lamp", 10)]
    assert fact.value == 200
    assert "subtracted" in fact.details["method"]


def test_without_nesting_there_is_no_method_note() -> None:
    ctx = activity_context()
    ctx.inputs.statistics = {"heater": _meter("heater", "Heater", 150)}
    ctx.inputs.energy = {"device": ("heater",)}
    assert "method" not in top_consumer(ctx)[0].details
    ctx.inputs.statistics["heater"] = _meter("heater", "Heater", 0)
    assert top_consumer(ctx) == []


async def test_energy_provider_reads_included_in_stat(hass: HomeAssistant) -> None:
    hass.config.components.add("energy")
    prefs = {
        "energy_sources": [],
        "device_consumption": [
            {"stat_consumption": "ups"},
            {"stat_consumption": "pc", "included_in_stat": "ups"},
        ],
    }
    ctx = activity_context()
    with patch(
        "custom_components.ha_wrapped.providers.home.async_get_energy_manager",
        return_value=SimpleNamespace(data=prefs),
    ):
        await EnergyProvider(hass).collect(ctx)
        await EnergyProvider(hass).collect(ctx)
    assert ctx.inputs.energy_parents == {"pc": "ups"}


async def test_helpers_and_ignored_entries_are_not_integrations(hass: HomeAssistant) -> None:
    """A real home had 143 helper entries counted as "integrations added"."""
    for domain, source in (
        ("template", "user"),  # A helper.
        ("min_max", "user"),  # A helper.
        ("hue", "ignore"),  # Discovered, then ignored: never added.
        ("hue", "user"),
        ("cast", "zeroconf"),
    ):
        MockConfigEntry(domain=domain, source=source).add_to_hass(hass)
    ctx = activity_context()
    ctx.inputs.capabilities.clear()
    await RegistryProvider(hass).collect(ctx)
    assert len(ctx.inputs.integrations) == 2
