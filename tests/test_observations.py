"""Observed events survive reload, respect exclusions and never backfill invented history."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
import json
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import (
    CONF_AUTO_GENERATE,
    CONF_ROLLUPS,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext
from custom_components.ha_wrapped.insights.observations import core_version_changes, devices_removed
from custom_components.ha_wrapped.observation_storage import ObservationStorage
from custom_components.ha_wrapped.observations import INIT_ERROR, WRITE_ERROR
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.observations import ObservationProvider

from .test_activity import OTHER, START, USER, activity_context


@pytest.fixture
def options() -> dict:
    return {**DEFAULT_OPTIONS, CONF_ROLLUPS: True, CONF_AUTO_GENERATE: False}


def snapshot(**changes: object) -> dict:
    return {
        "device": "fixture-device",
        "entities": ["switch.fixture"],
        "areas": ["kitchen"],
        "entries": ["fixture-entry"],
        "owners": [],
        "bounded": True,
        "unresolved": False,
        **changes,
    }


async def test_baseline_changes_removals_periods_reload_and_removal(hass: HomeAssistant) -> None:
    store = ObservationStorage(hass, "observed-fixture")
    await store.start("2025.1.0", START)
    ctx = activity_context()
    await ObservationProvider(hass, SourcePolicy(), store).collect(ctx)
    assert not core_version_changes(ctx)
    assert not devices_removed(ctx)
    await store.start("2025.1.0", START + timedelta(hours=1))
    await store.start("2025.2.0", START + timedelta(hours=2))
    await store.start(
        "2025.1.0", START + timedelta(hours=3)
    )  # A downgrade is a change, not an upgrade.
    await store.record_removal(START + timedelta(hours=4), snapshot())
    await store.record_removal(
        START + timedelta(hours=4), snapshot()
    )  # Same acknowledged event retries once.
    await store.record_removal(ctx.period.end, snapshot(device="at-end"))
    reloaded = ObservationStorage(hass, "observed-fixture")
    result = activity_context()
    await ObservationProvider(hass, SourcePolicy(), reloaded).collect(result)
    assert devices_removed(result)[0].value == 1
    assert core_version_changes(result)[0].value == 2
    assert "2025.2.0" in core_version_changes(result)[0].details["ranking"][0]["label"]
    assert result.inputs.observations_coverage.fraction is None
    facts = json.dumps(
        [fact.as_dict() for fact in (*devices_removed(result), *core_version_changes(result))]
    )
    assert all(
        value not in facts for value in ("switch.fixture", "fixture-entry", "fixture-device")
    )
    before = PeriodContext(Period(START - timedelta(days=2), START), Inputs())
    await ObservationProvider(hass, SourcePolicy(), reloaded).collect(before)
    assert "historical" in before.inputs.unavailable["S13"]
    await reloaded.remove()
    assert await ObservationStorage(hass, "observed-fixture").read(START, ctx.period.end) == (
        None,
        [],
    )


@pytest.mark.parametrize(
    "kind", ["entity", "area", "entry", "device", "owner", "deleted", "unresolved", "bounded"]
)
async def test_current_privacy_filters_deleted_device_metadata(
    hass: HomeAssistant, kind: str
) -> None:
    store = ObservationStorage(hass, "privacy-fixture")
    await store.start("2025.1", START)
    policy = SourcePolicy()
    source = snapshot()
    if kind == "entity":
        policy = replace(policy, patterns=("switch.*",))
    elif kind == "area":
        policy = replace(policy, excluded_areas=frozenset({"kitchen"}))
    elif kind == "entry":
        policy = replace(policy, blocked_entries=frozenset({"fixture-entry"}))
    elif kind == "device":
        policy = replace(policy, blocked_devices=frozenset({"fixture-device"}))
    elif kind in {"owner", "deleted"}:
        source = snapshot(owners=[USER])
        policy = (
            replace(policy, excluded_users=frozenset({USER}))
            if kind == "owner"
            else replace(policy, eligible_users=frozenset({OTHER}))
        )
    elif kind == "unresolved":
        source = snapshot(unresolved=True)
    else:
        source = snapshot(bounded=False)
    await store.record_removal(START + timedelta(hours=1), source)
    ctx = activity_context()
    await ObservationProvider(hass, policy, store).collect(ctx)
    assert not devices_removed(ctx)
    assert "S13.privacy" in ctx.inputs.unavailable


@pytest.mark.parametrize("failure", ["year", "ack"])
async def test_version_write_ahead_recovers_original_transition_without_duplicates(
    hass: HomeAssistant,
    failure: str,
) -> None:
    store = ObservationStorage(hass, "failed-version")
    await store.start("2025.1", START)
    year_store = store._year(2025)
    original_save = store._index.async_save

    async def fail_ack(data: dict) -> None:
        if data["pending"] is None:
            raise OSError("fixture failure")
        await original_save(data)

    with (
        patch.object(store, "_year", return_value=year_store),
        patch.object(year_store, "async_save", side_effect=OSError("fixture failure"))
        if failure == "year"
        else patch.object(store._index, "async_save", side_effect=fail_ack),
        pytest.raises(OSError, match="fixture failure"),
    ):
        await store.start("2025.2", START + timedelta(hours=1))
    retry = ObservationStorage(hass, "failed-version")
    await retry.start("2025.2", START + timedelta(hours=3))
    await retry.start("2025.2", START + timedelta(hours=4))
    _, years = await retry.read(START, START + timedelta(days=1))
    assert len(years[0]["versions"]) == 1
    assert years[0]["versions"][0]["when"] == (START + timedelta(hours=1)).isoformat()


async def test_observation_limit_opt_out_and_optional_source(hass: HomeAssistant) -> None:
    store = ObservationStorage(hass, "bounded-observations")
    await store.start("2025.1", START)
    with patch("custom_components.ha_wrapped.observation_storage.MAX_YEAR_EVENTS", 1):
        await store.record_removal(START + timedelta(hours=1), snapshot(owners=[USER]))
        await store.record_removal(START + timedelta(hours=2), snapshot(device="overflow"))
    ctx = activity_context()
    await ObservationProvider(hass, SourcePolicy(), store).collect(ctx)
    assert devices_removed(ctx)[0].value == 1
    assert "S13.limit" in ctx.inputs.unavailable
    await store.purge_user(USER)
    _, years = await store.read(START, ctx.period.end)
    assert USER not in json.dumps(years)
    missing = activity_context()
    await ObservationProvider(hass, SourcePolicy(), None).collect(missing)
    assert "S13" in missing.inputs.unavailable
    with pytest.raises(PermissionDeniedError):
        await ObservationProvider(hass, SourcePolicy(), store).collect(
            activity_context(user_id=USER)
        )
    with patch.object(store, "read", side_effect=OSError("fixture failure")):
        await ObservationProvider(hass, SourcePolicy(), store).collect(missing)
    assert "could not be read" in missing.inputs.unavailable["S13"]


async def test_registry_listener_snapshot_survives_entity_deletion_and_stops_on_disable(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    coordinator = setup_integration.runtime_data.observations
    assert coordinator.status["enabled"]
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=setup_integration.entry_id,
        identifiers={("wrapped_fixture", "lamp")},
        name="Private fixture name",
    )
    registry = er.async_get(hass)
    entity = registry.async_get_or_create(
        "switch", "wrapped_fixture", "lamp", config_entry=setup_integration, device_id=device.id
    )
    await hass.async_block_till_done()
    registry.async_remove(entity.entity_id)
    await hass.async_block_till_done()
    devices.async_remove_device(device.id)
    await hass.async_block_till_done()
    await coordinator.async_flush()
    now = dt_util.utcnow()
    period = Period(now - timedelta(days=1), now + timedelta(days=1))
    ctx = PeriodContext(period, Inputs())
    store = setup_integration.runtime_data.jobs.observation_storage
    await ObservationProvider(hass, SourcePolicy(), store).collect(ctx)
    assert devices_removed(ctx)[0].value == 1
    hidden = PeriodContext(period, Inputs())
    await ObservationProvider(hass, SourcePolicy(patterns=(entity.entity_id,)), store).collect(
        hidden
    )
    assert not devices_removed(hidden)
    _, rows = await store.read(period.start, period.end)
    assert "Private fixture name" not in json.dumps(rows)
    coordinator.async_stop()
    assert not coordinator.status["enabled"]
    second = devices.async_get_or_create(
        config_entry_id=setup_integration.entry_id, identifiers={("wrapped_fixture", "unobserved")}
    )
    devices.async_remove_device(second.id)
    await hass.async_block_till_done()
    after = PeriodContext(period, Inputs())
    await ObservationProvider(hass, SourcePolicy(), store).collect(after)
    assert devices_removed(after)[0].value == 1


async def test_removal_commit_retry_is_idempotent_and_health_recovers(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    coordinator = setup_integration.runtime_data.observations
    store = setup_integration.runtime_data.jobs.observation_storage
    original = store.record_removal

    async def fail_after_commit(when, source) -> None:
        await original(when, source)
        raise OSError("fixture failure after acknowledged write")

    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=setup_integration.entry_id, identifiers={("wrapped_fixture", "retry")}
    )
    await hass.async_block_till_done()
    with patch.object(store, "record_removal", side_effect=fail_after_commit):
        devices.async_remove_device(device.id)
        await hass.async_block_till_done()
        await coordinator.async_flush()
    assert coordinator.status["pending"] == 1
    assert coordinator.status["error"]
    await coordinator.async_configure()
    await coordinator.async_flush()
    assert coordinator.status["pending"] == 0
    assert coordinator.status["error"] is None
    now = dt_util.utcnow()
    _, years = await store.read(now - timedelta(days=1), now + timedelta(days=1))
    assert len(years[0]["removals"]) == 1


async def test_opt_out_erases_observation_ownership_via_job_manager(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    user = await hass.auth.async_create_user("Fixture person")
    jobs = setup_integration.runtime_data.jobs
    now = dt_util.utcnow()
    await jobs.observation_storage.record_removal(now, snapshot(owners=[user.id]))
    await jobs.async_set_opt_out(user.id, True)
    _, years = await jobs.observation_storage.read(now - timedelta(days=1), now + timedelta(days=1))
    assert user.id not in json.dumps(years)


@pytest.mark.parametrize("known", [True, False])
async def test_mobile_device_owner_is_captured_and_unknown_ownership_fails_closed(
    hass: HomeAssistant, setup_integration: MockConfigEntry, known: bool
) -> None:
    user = await hass.auth.async_create_user("Fixture mobile owner")
    phone = MockConfigEntry(
        domain="mobile_app", data={"user_id": user.id} if known else {}, title="PRIVATE_TITLE"
    )
    phone.add_to_hass(hass)
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=phone.entry_id,
        identifiers={("mobile_app", "phone")},
        name="PRIVATE_NAME",
        serial_number="PRIVATE_SERIAL",
    )
    er.async_get(hass).async_get_or_create(
        "sensor", "mobile_app", "phone", config_entry=phone, device_id=device.id
    )
    await hass.async_block_till_done()
    devices.async_remove_device(device.id)
    await hass.async_block_till_done()
    await setup_integration.runtime_data.observations.async_flush()
    jobs = setup_integration.runtime_data.jobs
    now = dt_util.utcnow()
    _, years = await jobs.observation_storage.read(now - timedelta(days=1), now + timedelta(days=1))
    records = [record for year in years for record in year["removals"]]
    assert len(records) == int(known)
    raw = json.dumps(years)
    assert all(secret not in raw for secret in ("PRIVATE_NAME", "PRIVATE_SERIAL", "PRIVATE_TITLE"))
    if known:
        assert records[0]["source"]["owners"] == [user.id]
        await jobs.async_set_opt_out(user.id, True)
        _, after = await jobs.observation_storage.read(
            now - timedelta(days=1), now + timedelta(days=1)
        )
        assert user.id not in json.dumps(after)


async def test_failed_observation_initialization_is_optional_and_recoverable(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    coordinator = setup_integration.runtime_data.observations
    coordinator.async_stop()
    with patch.object(coordinator.storage, "start", side_effect=OSError("fixture failure")):
        await coordinator.async_configure()
    assert not coordinator.status["enabled"]
    assert coordinator.status["error"]
    await coordinator.async_configure()
    assert coordinator.status["enabled"]
    assert coordinator.status["error"] is None


async def test_area_and_person_owner_references_are_captured_at_removal(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    user = await hass.auth.async_create_user("Fixture person owner")
    areas = ar.async_get(hass)
    room, desk = areas.async_create("Fixture room"), areas.async_create("Fixture desk")
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=setup_integration.entry_id, identifiers={("wrapped_fixture", "tracker")}
    )
    devices.async_update_device(device.id, area_id=room.id)
    registry = er.async_get(hass)
    person = registry.async_get_or_create(
        "person", "person", "fixture", config_entry=setup_integration
    )
    # The owner is known before the entity joins the device; otherwise capture fails closed.
    hass.states.async_set(person.entity_id, "home", {"user_id": user.id})
    registry.async_update_entity(person.entity_id, device_id=device.id)
    lamp = registry.async_get_or_create(
        "light", "wrapped_fixture", "tracker", config_entry=setup_integration, device_id=device.id
    )
    registry.async_update_entity(lamp.entity_id, name="Fixture lamp", area_id=desk.id)
    await hass.async_block_till_done()
    devices.async_remove_device(device.id)
    await hass.async_block_till_done()
    await setup_integration.runtime_data.observations.async_flush()
    now = dt_util.utcnow()
    store = setup_integration.runtime_data.jobs.observation_storage
    _, years = await store.read(now - timedelta(days=1), now + timedelta(days=1))
    source = years[0]["removals"][0]["source"]
    assert source["areas"] == sorted([room.id, desk.id])
    assert source["owners"] == [user.id]
    assert not source["unresolved"]


async def test_unknown_device_events_are_ignored_and_pending_removals_are_bounded(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    coordinator = setup_integration.runtime_data.observations
    for action in ("update", "remove"):
        hass.bus.async_fire(
            dr.EVENT_DEVICE_REGISTRY_UPDATED, {"action": action, "device_id": "unknown-device"}
        )
    await hass.async_block_till_done()
    assert coordinator.status == {"enabled": True, "pending": 0, "error": None}
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=setup_integration.entry_id, identifiers={("wrapped_fixture", "bound")}
    )
    await hass.async_block_till_done()
    with patch("custom_components.ha_wrapped.observations.MAX_PENDING", 0):
        dr.async_get(hass).async_remove_device(device.id)
        await hass.async_block_till_done()
    assert coordinator.status["pending"] == 0
    assert "pending bound" in coordinator.status["error"]


async def test_disabling_during_a_removal_write_discards_the_rest_of_the_queue(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    coordinator = setup_integration.runtime_data.observations
    store = setup_integration.runtime_data.jobs.observation_storage
    original = store.record_removal

    async def stop_while_writing(when, source) -> None:
        coordinator.async_stop()
        await original(when, source)

    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=setup_integration.entry_id, identifiers={("wrapped_fixture", "racing")}
    )
    await hass.async_block_till_done()
    with patch.object(store, "record_removal", side_effect=stop_while_writing):
        dr.async_get(hass).async_remove_device(device.id)
        await hass.async_block_till_done()
        await coordinator.async_flush()
    assert coordinator.status == {"enabled": False, "pending": 0, "error": None}


@pytest.mark.parametrize(
    ("index", "year"),
    [
        ({"version": "2025.1.0"}, None),
        ({"started": "x", "version": 1, "years": [], "pending": None}, None),
        ({"started": "x", "version": "x", "years": ["2025"], "pending": None}, None),
        ({"started": "x", "version": "x", "years": [], "pending": {"id": 1}}, None),
        (["not", "a", "mapping"], None),
        (
            {
                "started": "2025-01-01T00:00:00+00:00",
                "version": "2025.1.0",
                "years": [2025],
                "pending": {
                    "id": "2025-02-01T00:00:00+00:00:2025.1.0:2025.2.0",
                    "when": "2025-02-01T00:00:00+00:00",
                    "from": "2025.1.0",
                    "to": "2025.2.0",
                },
            },
            {"versions": {"id": "not a list"}, "removals": [], "limited": False},
        ),
    ],
)
async def test_corrupt_observation_files_pause_collection_but_entry_loads(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_storage: dict,
    index: object,
    year: object,
) -> None:
    """A corrupt index or year file sets INIT_ERROR instead of escaping setup (#111)."""
    config_entry.add_to_hass(hass)
    prefix = f"{DOMAIN}/{config_entry.entry_id}/observations"
    hass_storage[f"{prefix}/index"] = {"version": 1, "key": f"{prefix}/index", "data": index}
    if year is not None:
        hass_storage[f"{prefix}/2025"] = {"version": 1, "key": f"{prefix}/2025", "data": year}
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.LOADED
    coordinator = config_entry.runtime_data.observations
    assert coordinator.status == {"enabled": False, "pending": 0, "error": INIT_ERROR}


async def test_corrupt_year_file_fails_a_removal_commit_safely(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_storage: dict
) -> None:
    """A year file corrupted after startup marks the commit failed and keeps it queued."""
    coordinator = setup_integration.runtime_data.observations
    assert coordinator.status["enabled"]
    key = f"{DOMAIN}/{setup_integration.entry_id}/observations/{dt_util.utcnow().year}"
    hass_storage[key] = {"version": 1, "key": key, "data": {"versions": [], "removals": None}}
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=setup_integration.entry_id, identifiers={("wrapped_fixture", "corrupt")}
    )
    await hass.async_block_till_done()
    devices.async_remove_device(device.id)
    await hass.async_block_till_done()
    await coordinator.async_flush()
    assert coordinator.status == {"enabled": True, "pending": 1, "error": WRITE_ERROR}


async def test_setup_does_not_wait_for_observation_start(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """The journal load and device scan run after setup returns, in an entry-owned task (#108)."""
    config_entry.add_to_hass(hass)
    started, release = asyncio.Event(), asyncio.Event()
    original = ObservationStorage.start

    async def _blocked(self: ObservationStorage, version: str, now: object) -> None:
        started.set()
        await release.wait()
        await original(self, version, now)

    with patch.object(ObservationStorage, "start", _blocked):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
        assert config_entry.state is ConfigEntryState.LOADED
        assert started.is_set()
        coordinator = config_entry.runtime_data.observations
        assert not coordinator.status["enabled"]
        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert coordinator.status == {"enabled": True, "pending": 0, "error": None}


async def test_unload_during_observation_start_attaches_no_listeners(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """A start still loading storage when the entry unloads finishes without listening."""
    config_entry.add_to_hass(hass)
    release = asyncio.Event()
    original = ObservationStorage.start

    async def _blocked(self: ObservationStorage, version: str, now: object) -> None:
        await release.wait()
        await original(self, version, now)

    with patch.object(ObservationStorage, "start", _blocked):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
        coordinator = config_entry.runtime_data.observations
        coordinator.async_stop()
        release.set()
        await coordinator.async_flush()
    assert coordinator.status == {"enabled": False, "pending": 0, "error": None}


async def test_concurrent_configure_attaches_listeners_once(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """An options update racing the startup task doesn't register listeners twice."""
    coordinator = setup_integration.runtime_data.observations
    coordinator.async_stop()
    before = hass.bus.async_listeners().get(dr.EVENT_DEVICE_REGISTRY_UPDATED, 0)
    original = coordinator.storage.start

    async def _yielding(version: str, now: object) -> None:
        await asyncio.sleep(0)
        await original(version, now)

    with patch.object(coordinator.storage, "start", _yielding):
        await asyncio.gather(coordinator.async_configure(), coordinator.async_configure())
    assert hass.bus.async_listeners()[dr.EVENT_DEVICE_REGISTRY_UPDATED] == before + 1
    coordinator.async_stop()
    assert hass.bus.async_listeners().get(dr.EVENT_DEVICE_REGISTRY_UPDATED, 0) == before


async def test_corrupt_journal_costs_only_its_own_cards(
    hass: HomeAssistant, hass_storage: dict
) -> None:
    key = f"{DOMAIN}/broken/observations/index"
    hass_storage[key] = {"version": 1, "key": key, "data": {"years": "2025"}}
    ctx = activity_context()
    await ObservationProvider(hass, SourcePolicy(), ObservationStorage(hass, "broken")).collect(ctx)
    assert ctx.inputs.unavailable["S13"] == "Live observation storage could not be read."
