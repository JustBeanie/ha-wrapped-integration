"""Native entity lifecycle, authenticated controls and committed ready events."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity_platform import async_get_platforms
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache,
    mock_restore_cache_with_extra_data,
)

from custom_components.ha_wrapped import async_unload_entry
from custom_components.ha_wrapped.const import DOMAIN
from custom_components.ha_wrapped.helpers import default_year
from custom_components.ha_wrapped.models import JobState, RecapKey
from custom_components.ha_wrapped.sensor import STATUS_DESCRIPTION, WrappedStatusSensor
from custom_components.ha_wrapped.storage import RecapStorage

STATUS = "sensor.ha_wrapped_status"
BUTTON = "button.ha_wrapped_generate"
EVENT = "event.ha_wrapped_recap"
LAST = "sensor.ha_wrapped_last_generated"
PROGRESS = "sensor.ha_wrapped_progress"


@pytest.fixture
async def with_progress(hass: HomeAssistant, config_entry: MockConfigEntry) -> MockConfigEntry:
    """Set up with the disabled-by-default progress sensor enabled."""
    config_entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        f"{config_entry.entry_id}_progress",
        suggested_object_id="ha_wrapped_progress",
        config_entry=config_entry,
    )
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    return config_entry


def _state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None
    return state


async def _press(hass: HomeAssistant, user_id: str | None = None) -> None:
    await hass.services.async_call(
        "button", "press", {"entity_id": BUTTON}, blocking=True, context=Context(user_id=user_id)
    )


async def test_entities_share_one_service_device_and_stable_translated_ids(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    registry = er.async_get(hass)
    entries = [
        registry.async_get(entity_id) for entity_id in (STATUS, BUTTON, EVENT, LAST, PROGRESS)
    ]
    assert all(entry is not None for entry in entries)
    assert len({entry.device_id for entry in entries}) == 1
    assert [entry.unique_id for entry in entries] == [
        f"{setup_integration.entry_id}_{key}"
        for key in ("status", "generate", "recap", "last_generated", "progress")
    ]
    progress = entries.pop()
    assert progress.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert progress.entity_category is er.EntityCategory.DIAGNOSTIC
    assert hass.states.get(PROGRESS) is None
    device = dr.async_get(hass).async_get(entries[0].device_id)
    assert device is not None
    assert device.entry_type is dr.DeviceEntryType.SERVICE
    assert device.name == "HA Wrapped"
    assert all(entry.config_entry_id == setup_integration.entry_id for entry in entries)
    assert entries[0].entity_category is er.EntityCategory.DIAGNOSTIC
    assert entries[3].entity_category is er.EntityCategory.DIAGNOSTIC
    assert all(entry.disabled_by is None for entry in entries)
    assert _state(hass, STATUS).attributes["friendly_name"] == "HA Wrapped Status"
    assert _state(hass, BUTTON).attributes["friendly_name"] == "HA Wrapped Generate"
    assert _state(hass, EVENT).attributes["friendly_name"] == "HA Wrapped Recap"
    assert _state(hass, LAST).attributes["friendly_name"] == "HA Wrapped Last generated"
    assert _state(hass, LAST).attributes["device_class"] == "timestamp"
    assert _state(hass, LAST).state == "unknown"
    assert _state(hass, STATUS).state == "idle"
    assert _state(hass, STATUS).attributes["options"] == ["idle", "generating", "ready", "error"]
    assert _state(hass, EVENT).attributes["event_types"] == ["recap_ready"]
    identities = [(entry.id, entry.unique_id, entry.device_id) for entry in entries]
    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert identities == [
        (entry.id, entry.unique_id, entry.device_id)
        for entity_id in (STATUS, BUTTON, EVENT, LAST)
        if (entry := registry.async_get(entity_id)) is not None
    ]


async def test_button_generates_default_home_period_with_admin_context(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    await _press(hass, hass_admin_user.id)
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_wait_stopped()
    job = jobs.jobs[RecapKey("home", default_year())]
    assert job.actor_id == hass_admin_user.id
    assert job.state is JobState.READY
    assert _state(hass, STATUS).state == "ready"
    assert dt_util.parse_datetime(_state(hass, LAST).state) == job.finished.replace(microsecond=0)
    assert (
        _state(hass, EVENT).attributes["period"]
        == job.key.period(dt_util.get_default_time_zone()).as_dict()
    )
    ready_event = _state(hass, EVENT).state
    last_generated = _state(hass, LAST).state
    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert _state(hass, STATUS).state == "idle"
    assert _state(hass, LAST).state == last_generated
    assert _state(hass, EVENT).state == ready_event


async def test_button_supports_automations_and_refuses_non_admin_and_unknown_users(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    for user_id in (hass_read_only_user.id, "missing-user"):
        with pytest.raises(Unauthorized):
            await _press(hass, user_id)
        assert not jobs.jobs
    await _press(hass)
    await jobs.async_wait_stopped()
    assert next(iter(jobs.jobs.values())).state is JobState.READY


async def test_inactive_admin_cannot_start_a_job_from_button_or_action(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    hass_admin_user.is_active = False
    with pytest.raises(Unauthorized):
        await _press(hass, hass_admin_user.id)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            "generate",
            {"scope": "home"},
            blocking=True,
            context=Context(user_id=hass_admin_user.id),
        )
    assert not setup_integration.runtime_data.jobs.jobs


async def test_running_progress_cancellation_and_busy_button(
    hass: HomeAssistant, with_progress: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    jobs = with_progress.runtime_data.jobs
    assert _state(hass, PROGRESS).state == "0"
    assert _state(hass, PROGRESS).attributes["unit_of_measurement"] == "%"
    await _press(hass)
    job = jobs.running
    assert job is not None
    assert _state(hass, STATUS).state == "generating"
    with pytest.raises(HomeAssistantError) as err:
        await _press(hass)
    assert err.value.translation_key == "already_running"
    job.progress = 0.4
    jobs._async_notify(job)
    assert _state(hass, PROGRESS).state == "40"
    assert await jobs.async_request_cancel(job.key, job.id)
    await jobs.async_wait_stopped()
    assert _state(hass, STATUS).state == "idle"
    assert _state(hass, PROGRESS).state == "0"
    assert _state(hass, LAST).state == "unknown"
    assert _state(hass, EVENT).state == "unknown"


async def test_ready_event_waits_for_commit_and_deduplicates_progress(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered, release = asyncio.Event(), asyncio.Event()
    original = RecapStorage.save

    async def save(storage, recap):
        entered.set()
        await release.wait()
        await original(storage, recap)

    with patch.object(RecapStorage, "save", save):
        job = jobs.async_start(RecapKey("home", 2025, month=3))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            assert _state(hass, STATUS).state == "generating"
            assert _state(hass, EVENT).state == "unknown"
            assert _state(hass, LAST).state == "unknown"
        finally:
            release.set()
        await jobs.async_wait_stopped()
    assert await RecapStorage(hass, setup_integration.entry_id).get(job.key) is not None
    event = _state(hass, EVENT)
    assert event.attributes["event_type"] == "recap_ready"
    assert event.attributes["scope"] == "home"
    assert event.attributes["period"] == job.key.period(dt_util.get_default_time_zone()).as_dict()
    jobs._async_notify(job)
    assert _state(hass, EVENT) is event


async def test_private_scope_event_and_status_never_publish_owner_or_story(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_read_only_user.id, start="2025-03-01", end="2025-03-03")
    job = jobs.async_start(key, actor_id=hass_read_only_user.id)
    await jobs.async_wait_stopped()
    assert job.state is JobState.READY
    event = _state(hass, EVENT)
    assert event.attributes["scope"] == "user"
    assert event.attributes["period"] == key.period(dt_util.get_default_time_zone()).as_dict()
    payload = json.dumps([_state(hass, entity_id).as_dict() for entity_id in (STATUS, EVENT, LAST)])
    assert hass_read_only_user.id not in payload
    assert "cards" not in payload
    assert "user_id" not in event.attributes
    assert event.context.user_id is None
    assert set(_state(hass, STATUS).attributes) == {
        "device_class",
        "friendly_name",
        "options",
    }


async def test_failed_commit_preserves_last_generated_and_fires_no_ready_event(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await jobs.async_wait_stopped()
    event, last = _state(hass, EVENT), _state(hass, LAST)
    original = Store._async_write_data

    async def fail(store, data):
        if store.key.endswith("2025.recaps"):
            raise OSError("private source name and payload")
        await original(store, data)

    with patch.object(Store, "_async_write_data", fail):
        job = jobs.async_start(key)
        await jobs.async_wait_stopped()
    assert job.state is JobState.ERROR
    assert _state(hass, STATUS).state == "error"
    assert _state(hass, LAST) is last
    assert _state(hass, EVENT) is event
    assert "private source" not in json.dumps(_state(hass, STATUS).as_dict())


@pytest.mark.parametrize(
    ("restored", "expected"),
    [
        (
            {"__type": "<class 'datetime.datetime'>", "isoformat": "2025-12-02T20:00:00+00:00"},
            "2025-12-02T20:00:00+00:00",
        ),
        ("malformed", "unknown"),
        (None, "unknown"),
    ],
)
async def test_restore_only_last_generated_never_stale_running_state(
    hass: HomeAssistant, config_entry: MockConfigEntry, restored: object, expected: str
) -> None:
    mock_restore_cache(hass, [State(STATUS, "generating"), State(PROGRESS, "70")])
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(LAST, "2025-12-02T20:00:00+00:00"),
                {"native_value": restored, "native_unit_of_measurement": None},
            )
        ],
    )
    config_entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    assert _state(hass, STATUS).state == "idle"
    assert _state(hass, LAST).state == expected


async def test_unload_removes_subscriptions_and_failed_unload_keeps_runtime(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    listeners = tuple(jobs._listeners)
    assert setup_integration.runtime_data.notifications._updated in listeners
    with patch.object(hass.config_entries, "async_unload_platforms", return_value=False):
        assert not await async_unload_entry(hass, setup_integration)
    assert tuple(jobs._listeners) == listeners
    assert not jobs._stopping
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert not jobs._listeners
    assert all(
        _state(hass, entity_id).state == "unavailable"
        for entity_id in (STATUS, BUTTON, EVENT, LAST)
    )


async def test_sensors_added_later_start_from_the_latest_job(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    job = jobs.async_start(RecapKey("home", 2025))
    await jobs.async_wait_stopped()
    platform = next(
        platform for platform in async_get_platforms(hass, DOMAIN) if platform.domain == "sensor"
    )
    await platform.async_remove_entity(STATUS)
    await platform.async_add_entities([WrappedStatusSensor(setup_integration, STATUS_DESCRIPTION)])
    await hass.async_block_till_done()
    assert job.state is JobState.READY
    assert _state(hass, STATUS).state == "ready"
