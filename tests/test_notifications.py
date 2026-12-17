"""Ready messages are generic, owner-only, opt-in and sent only after verified publication."""

from __future__ import annotations

import asyncio
import builtins
import importlib.util
import sys
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped import notifications
from custom_components.ha_wrapped.models import JobManager, JobState, RecapKey
from custom_components.ha_wrapped.notifications import (
    NotificationCoordinator,
    NotificationPreferences,
    owned_targets,
    panel_url,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from tests.test_schedule import build


def test_companion_integration_is_optional_even_when_its_dependencies_are_absent(
    hass: HomeAssistant,
) -> None:
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name.startswith("homeassistant.components.mobile_app"):
            raise ModuleNotFoundError("Optional Companion dependencies are unavailable")
        return original(name, *args, **kwargs)

    name = "custom_components.ha_wrapped._optional_notification_probe"
    spec = importlib.util.spec_from_file_location(name, notifications.__file__)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {name: module}), patch("builtins.__import__", guarded):
        spec.loader.exec_module(module)
        assert not module.owned_targets(hass, "a-user")


def phone(hass, user_id, calls, *, name="Owner phone", service="mobile_app_owner"):
    entry = MockConfigEntry(domain="mobile_app", title=name, data={"user_id": user_id})
    entry.add_to_hass(hass)
    mobile = hass.data.setdefault(
        "mobile_app", {"notify": SimpleNamespace(registered_targets={}), "config_entries": {}}
    )
    registration = f"synthetic-secret-{entry.entry_id}"
    mobile["config_entries"][registration] = entry
    mobile["notify"].registered_targets[service] = registration

    async def receive(call: ServiceCall):
        calls.append(call)

    hass.services.async_register("notify", service, receive)
    return entry


async def finish(entry, key):
    with patch.object(JobManager, "_async_build", build([])):
        job = entry.runtime_data.jobs.async_start(key)
        await entry.runtime_data.jobs.async_wait_stopped()
    await entry.runtime_data.notifications.async_wait_stopped()
    return job


async def test_self_only_api_uses_registered_ownership_and_persists_without_consent_changes(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
    hass_ws_client: WebSocketGenerator,
) -> None:
    calls = []
    own = phone(hass, hass_admin_user.id, calls)
    other = phone(
        hass, hass_read_only_user.id, calls, name="Other phone", service="mobile_app_other"
    )
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "ha_wrapped/notifications/get"})
    response = await client.receive_json()
    assert response["result"] == {
        "enabled": True,
        "targets": [],
        "candidates": [{"id": own.entry_id, "name": "Owner phone"}],
    }
    jobs = setup_integration.runtime_data.jobs
    token, revision = jobs.privacy_token, jobs.privacy.revision
    await client.send_json(
        {"id": 2, "type": "ha_wrapped/notifications/set", "targets": [own.entry_id]}
    )
    assert (await client.receive_json())["success"]
    assert await NotificationPreferences(hass, setup_integration.entry_id).get(
        hass_admin_user.id
    ) == (own.entry_id,)
    assert (jobs.privacy_token, jobs.privacy.revision) == (token, revision)
    await client.send_json(
        {"id": 3, "type": "ha_wrapped/notifications/set", "targets": [other.entry_id]}
    )
    assert (await client.receive_json())["error"]["code"] == "unauthorized"
    await client.send_json(
        {
            "id": 4,
            "type": "ha_wrapped/notifications/set",
            "targets": [],
            "user_id": hass_read_only_user.id,
        }
    )
    assert (await client.receive_json())["error"]["code"] == "invalid_format"
    assert not calls


async def test_notification_is_once_after_publication_with_no_owner_facts_or_push_credentials(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
) -> None:
    calls = []
    own = phone(hass, hass_admin_user.id, calls)
    other = phone(hass, hass_read_only_user.id, calls, service="mobile_app_other")
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (own.entry_id,))
    await jobs.async_set_notifications(hass_read_only_user.id, (other.entry_id,))
    key = RecapKey("user", 2025, hass_admin_user.id, month=3)
    job = await finish(setup_integration, key)
    assert job.state is JobState.READY
    assert len(calls) == 1
    call = calls[0]
    assert call.service == "mobile_app_owner"
    assert call.context.user_id == hass_admin_user.id
    assert dict(call.data) == {
        "title": "HA Wrapped",
        "message": "Your Wrapped is ready. Open Home Assistant to read it.",
        "data": {
            "url": "/wrapped?scope=user&year=2025&month=3",
            "clickAction": "/wrapped?scope=user&year=2025&month=3",
        },
    }
    assert hass_admin_user.id not in str(call.data)
    jobs._async_notify(job)
    await setup_integration.runtime_data.notifications.async_wait_stopped()
    assert len(calls) == 1
    # Attaching a new listener never replays a previously completed recap.
    listener = NotificationCoordinator(hass, setup_integration, jobs)
    await hass.async_block_till_done()
    assert len(calls) == 1
    listener.async_stop()


async def test_home_recipients_need_current_view_permission_and_opt_in(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
) -> None:
    calls = []
    admin = phone(hass, hass_admin_user.id, calls)
    ordinary = phone(hass, hass_read_only_user.id, calls, service="mobile_app_other")
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (admin.entry_id,))
    await jobs.async_set_notifications(hass_read_only_user.id, (ordinary.entry_id,))
    await finish(setup_integration, RecapKey("home", 2025))
    assert [call.service for call in calls] == ["mobile_app_owner"]
    calls.clear()
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    assert not await jobs.notification_preferences.get(hass_admin_user.id)
    await finish(setup_integration, RecapKey("home", 2025))
    assert not calls


async def test_current_registration_owner_and_service_are_checked_at_delivery(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    calls = []
    device = phone(hass, hass_admin_user.id, calls)
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    hass.config_entries.async_update_entry(device, data={"user_id": "another-owner"})
    await finish(setup_integration, RecapKey("user", 2025, hass_admin_user.id))
    assert not calls
    hass.config_entries.async_update_entry(device, data={"user_id": hass_admin_user.id})
    hass.services.async_remove("notify", "mobile_app_owner")
    assert not owned_targets(hass, hass_admin_user.id)
    await finish(setup_integration, RecapKey("user", 2025, hass_admin_user.id))
    assert not calls


async def test_failed_publication_and_notify_service_errors_do_not_change_saved_success(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls = []
    device = phone(hass, hass_admin_user.id, calls)
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    key = RecapKey("user", 2025, hass_admin_user.id)
    with patch.object(jobs._storage, "save", side_effect=OSError("private payload")):
        job = await finish(setup_integration, key)
    assert job.state is JobState.ERROR
    assert not calls

    async def failure(_call):
        raise HomeAssistantError("private push credentials")

    hass.services.async_register("notify", "mobile_app_owner", failure)
    job = await finish(setup_integration, key)
    assert job.state is JobState.READY
    assert await jobs.async_get_recap(key)
    assert "Wrapped ready notification unavailable (HomeAssistantError)" in caplog.text
    # The integration's own log never includes an exception payload.
    assert not any(
        "private push credentials" in record.message
        for record in caplog.records
        if record.name.startswith("custom_components.ha_wrapped")
    )


async def test_notification_storage_errors_are_atomic_and_opt_out_revokes_selection(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    device = phone(hass, hass_admin_user.id, [])
    jobs = setup_integration.runtime_data.jobs
    prefs = jobs.notification_preferences
    with (
        patch.object(prefs._store, "async_save", side_effect=OSError("unwritable")),
        pytest.raises(OSError, match="unwritable"),
    ):
        await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    assert not await prefs.get(hass_admin_user.id)
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    with (
        patch.object(prefs._store, "async_save", side_effect=OSError("unwritable")),
        pytest.raises(OSError, match="unwritable"),
    ):
        await jobs.async_set_notifications(hass_admin_user.id, ())
    assert await prefs.get(hass_admin_user.id) == (device.entry_id,)
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    with pytest.raises(PermissionDeniedError):
        await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    await prefs._store.async_save({"broken": "not a target list"})
    with pytest.raises(ValueError, match="Invalid notification"):
        await prefs.get(hass_admin_user.id)
    await prefs.remove()


async def test_privacy_revocation_before_delivery_suppresses_the_pending_message(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    calls = []
    device = phone(hass, hass_admin_user.id, calls)
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    waiting, release = asyncio.Event(), asyncio.Event()
    original = jobs.notification_preferences.get

    async def hold(user_id):
        waiting.set()
        await release.wait()
        return await original(user_id)

    with (
        patch.object(jobs.notification_preferences, "get", hold),
        patch.object(JobManager, "_async_build", build([])),
    ):
        jobs.async_start(RecapKey("user", 2025, hass_admin_user.id))
        await jobs.async_wait_stopped()
        await waiting.wait()
        await jobs.async_set_opt_out(hass_admin_user.id, True)
        release.set()
        await setup_integration.runtime_data.notifications.async_wait_stopped()
    assert not calls


async def test_unload_waits_for_an_accepted_notification_service_call(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    device = phone(hass, hass_admin_user.id, [])
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    begun, release = asyncio.Event(), asyncio.Event()

    async def held(_call):
        begun.set()
        await release.wait()

    hass.services.async_register("notify", "mobile_app_owner", held)
    coordinator = setup_integration.runtime_data.notifications
    stopping = asyncio.Event()
    original = coordinator.async_stop

    def stop():
        original()
        stopping.set()

    with patch.object(JobManager, "_async_build", build([])):
        jobs.async_start(RecapKey("user", 2025, hass_admin_user.id))
        await jobs.async_wait_stopped()
        await begun.wait()
        with patch.object(coordinator, "async_stop", stop):
            stopped = asyncio.create_task(
                hass.config_entries.async_unload(setup_integration.entry_id)
            )
            await stopping.wait()
            assert not stopped.done()
            release.set()
            assert await stopped


def test_notification_links_exclude_owner_and_keep_exact_custom_period() -> None:
    assert panel_url(
        RecapKey("user", 2025, "private-owner", start="2025-02-03", end="2025-03-04")
    ) == ("/wrapped?scope=user&year=2025&start=2025-02-03&end=2025-03-04")


async def test_notification_commands_need_a_loaded_entry_and_an_eligible_caller(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_ws_client: WebSocketGenerator,
) -> None:
    device = phone(hass, hass_admin_user.id, [])
    client = await hass_ws_client(hass)
    hass_admin_user.is_active = False
    await client.send_json({"id": 1, "type": "ha_wrapped/notifications/get"})
    assert (await client.receive_json())["error"]["code"] == "unauthorized"
    await client.send_json(
        {"id": 2, "type": "ha_wrapped/notifications/set", "targets": [device.entry_id]}
    )
    assert (await client.receive_json())["error"]["code"] == "unauthorized"
    hass_admin_user.is_active = True
    await hass.config_entries.async_unload(setup_integration.entry_id)
    await client.send_json({"id": 3, "type": "ha_wrapped/notifications/get"})
    assert (await client.receive_json())["error"]["code"] == "not_loaded"
    await client.send_json({"id": 4, "type": "ha_wrapped/notifications/set", "targets": []})
    assert (await client.receive_json())["error"]["code"] == "not_loaded"


async def test_notification_commands_report_storage_errors_and_opted_out_state(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_ws_client: WebSocketGenerator,
) -> None:
    device = phone(hass, hass_admin_user.id, [])
    jobs = setup_integration.runtime_data.jobs
    prefs = jobs.notification_preferences
    client = await hass_ws_client(hass)
    with patch.object(prefs._store, "async_save", side_effect=OSError("unwritable")):
        await client.send_json(
            {"id": 1, "type": "ha_wrapped/notifications/set", "targets": [device.entry_id]}
        )
        response = await client.receive_json()
    assert response["error"]["code"] == "storage_error"
    assert "unwritable" not in response["error"]["message"]
    await prefs._store.async_save({hass_admin_user.id: "not a target list"})
    await client.send_json({"id": 2, "type": "ha_wrapped/notifications/get"})
    assert (await client.receive_json())["error"]["code"] == "storage_error"
    await prefs.remove()
    await client.send_json(
        {"id": 3, "type": "ha_wrapped/notifications/set", "targets": [device.entry_id] * 2}
    )
    assert (await client.receive_json())["result"] == {"targets": [device.entry_id]}
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    await client.send_json({"id": 4, "type": "ha_wrapped/notifications/get"})
    assert (await client.receive_json())["result"] == {
        "enabled": False,
        "targets": [],
        "candidates": [],
    }


async def test_preferences_reject_oversized_selections_and_malformed_registrations(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    prefs = setup_integration.runtime_data.jobs.notification_preferences
    with pytest.raises(ValueError, match="Too many"):
        await prefs.set(hass_admin_user.id, tuple(f"t{n}" for n in range(11)))
    assert not await prefs.get(hass_admin_user.id)
    phone(hass, hass_admin_user.id, [])
    hass.data["mobile_app"]["notify"] = SimpleNamespace(registered_targets=["not a mapping"])
    assert owned_targets(hass, hass_admin_user.id) == {}


async def test_preference_read_failure_during_delivery_is_logged_without_sending(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls = []
    device = phone(hass, hass_admin_user.id, calls)
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    with patch.object(jobs.notification_preferences, "get", side_effect=ValueError("corrupt")):
        job = await finish(setup_integration, RecapKey("user", 2025, hass_admin_user.id))
    assert job.state is JobState.READY
    assert not calls
    assert "Wrapped ready notification unavailable (ValueError)" in caplog.text


@pytest.mark.parametrize("change", ["deactivated", "excluded", "deselected", "stopped"])
async def test_changes_after_recipients_are_listed_suppress_the_message(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    change: str,
) -> None:
    calls = []
    device = phone(hass, hass_admin_user.id, calls)
    second = phone(hass, hass_admin_user.id, [], name="Tablet", service="mobile_app_tablet")
    jobs = setup_integration.runtime_data.jobs
    coordinator = setup_integration.runtime_data.notifications
    await jobs.async_set_notifications(hass_admin_user.id, (device.entry_id,))
    waiting, release = asyncio.Event(), asyncio.Event()
    original = hass.auth.async_get_user
    held = False

    async def hold_once(user_id):
        # Pause the delivery after its recipient list was read, before the final checks.
        nonlocal held
        if not held:
            held = True
            waiting.set()
            await release.wait()
        return await original(user_id)

    with (
        patch.object(hass.auth, "async_get_user", hold_once),
        patch.object(JobManager, "_async_build", build([])),
    ):
        jobs.async_start(RecapKey("home", 2025))
        await jobs.async_wait_stopped()
        await waiting.wait()
        if change == "deactivated":
            hass_admin_user.is_active = False
        elif change == "excluded":
            await jobs.async_set_opt_out(hass_admin_user.id, True)
        elif change == "deselected":
            await jobs.notification_preferences.set(hass_admin_user.id, (second.entry_id,))
        else:
            coordinator.async_stop()
        release.set()
        await coordinator.async_wait_stopped()
    hass_admin_user.is_active = True
    assert not calls
