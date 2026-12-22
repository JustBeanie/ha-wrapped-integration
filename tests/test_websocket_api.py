"""WebSocket API tests, above all the permission checks (SPEC §2)."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.models import User
from homeassistant.components.websocket_api import ERR_UNAUTHORIZED
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped import websocket_api
from custom_components.ha_wrapped.const import (
    CONF_ADMINS_VIEW_USERS,
    CONF_AUTO_GENERATE,
    CONF_EXCLUDED_USERS,
    CONF_HOME_VISIBILITY,
    DEFAULT_OPTIONS,
    ENGINE_REVISION,
)

pytestmark = pytest.mark.usefixtures("setup_integration")


async def test_exclusion_blocks_cached_personal_recap(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    setup_integration: MockConfigEntry,
) -> None:
    """Exclusion also revokes reads, even for an administrator's own recap."""
    client = await hass_ws_client(hass)
    started = await _call(client, type="ha_wrapped/generate", scope="user", year=2025)
    await hass.async_block_till_done(wait_background_tasks=True)
    hass.config_entries.async_update_entry(
        setup_integration,
        options={
            **setup_integration.options,
            CONF_EXCLUDED_USERS: [started["result"]["job"]["user_id"]],
            CONF_ADMINS_VIEW_USERS: True,
        },
    )
    response = await _call(client, type="ha_wrapped/recap/get", scope="user", year=2025)
    assert not response["success"]
    assert response["error"]["code"] == "unauthorized"


async def _call(client: Any, **msg: Any) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()  # type: ignore[no-any-return]


async def test_info_admin(hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """Admins can see and generate Home Wrapped."""
    client = await hass_ws_client(hass)
    resp = await _call(client, type="ha_wrapped/info")
    assert resp["success"]
    assert resp["result"]["can_view_home"] is True
    assert resp["result"]["can_generate_home"] is True
    assert resp["result"]["is_admin"] is True
    assert resp["result"]["has_user_wrapped"] is True
    assert resp["result"]["auto_generate"] is False  # Off in the test options.


async def test_info_user(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_access_token: str
) -> None:
    """Non-admins can't see Home Wrapped by default."""
    client = await hass_ws_client(hass, hass_read_only_access_token)
    resp = await _call(client, type="ha_wrapped/info")
    assert resp["result"]["can_view_home"] is False
    assert resp["result"]["can_generate_home"] is False


async def test_default_year(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, freezer: FrozenDateTimeFactory
) -> None:
    """December previews this year; other months show last year."""
    client = await hass_ws_client(hass)
    freezer.move_to("2026-12-03 12:00:00")
    info = (await _call(client, type="ha_wrapped/info"))["result"]
    assert info["default_year"] == 2026
    assert info["engine"] == ENGINE_REVISION
    freezer.move_to("2027-03-01 12:00:00")
    assert (await _call(client, type="ha_wrapped/info"))["result"]["default_year"] == 2026


async def test_generate_and_get_own_recap(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_access_token: str
) -> None:
    """A user generates their own recap and reads it back; versions count up."""
    client = await hass_ws_client(hass, hass_read_only_access_token)
    resp = await _call(client, type="ha_wrapped/recap/get", scope="user", year=2025)
    assert resp["success"]
    assert resp["result"] == {"recap": None}

    resp = await _call(client, type="ha_wrapped/generate", scope="user", year=2025)
    assert resp["success"]
    # Jobs start eagerly; an empty recorder can complete immediately.
    assert resp["result"]["job"]["state"] in {"generating", "ready"}
    await hass.async_block_till_done(wait_background_tasks=True)

    resp = await _call(client, type="ha_wrapped/recap/get", scope="user", year=2025)
    recap = resp["result"]["recap"]
    assert recap["version"] == 1
    assert recap["scope"] == "user"
    assert [card["visual"] for card in recap["cards"]] == ["empty"]

    await _call(client, type="ha_wrapped/generate", scope="user", year=2025)
    await hass.async_block_till_done(wait_background_tasks=True)
    resp = await _call(client, type="ha_wrapped/recap/get", scope="user", year=2025)
    assert resp["result"]["recap"]["version"] == 2


async def test_non_admin_cannot_view_or_generate_home(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_access_token: str
) -> None:
    """Home Wrapped is admin-only by default, and generating it is always admin-only."""
    client = await hass_ws_client(hass, hass_read_only_access_token)
    resp = await _call(client, type="ha_wrapped/recap/get", scope="home", year=2025)
    assert not resp["success"]
    assert resp["error"]["code"] == "unauthorized"
    resp = await _call(client, type="ha_wrapped/generate", scope="home", year=2025)
    assert resp["error"]["code"] == "unauthorized"


@pytest.mark.parametrize(
    "options", [{**DEFAULT_OPTIONS, CONF_AUTO_GENERATE: False, CONF_HOME_VISIBILITY: "everyone"}]
)
async def test_home_visible_to_everyone(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_access_token: str
) -> None:
    """With visibility 'everyone' a non-admin can read Home Wrapped but still not generate it."""
    client = await hass_ws_client(hass, hass_read_only_access_token)
    resp = await _call(client, type="ha_wrapped/recap/get", scope="home", year=2025)
    assert resp["success"]
    resp = await _call(client, type="ha_wrapped/generate", scope="home", year=2025)
    assert resp["error"]["code"] == "unauthorized"


async def test_cannot_read_other_users_recap(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    hass_admin_user: User,
    hass_read_only_user: User,
) -> None:
    """Neither a user nor (by default) an admin can read someone else's recap."""
    user_client = await hass_ws_client(hass, hass_read_only_access_token)
    resp = await _call(
        user_client, type="ha_wrapped/recap/get", scope="user", user_id=hass_admin_user.id
    )
    assert resp["error"]["code"] == "unauthorized"
    resp = await _call(
        user_client, type="ha_wrapped/generate", scope="user", user_id=hass_admin_user.id
    )
    assert resp["error"]["code"] == "unauthorized"

    admin_client = await hass_ws_client(hass)
    resp = await _call(
        admin_client, type="ha_wrapped/recap/get", scope="user", user_id=hass_read_only_user.id
    )
    assert resp["error"]["code"] == "unauthorized"
    # Admins may start a user's recap (it reveals nothing), as automations can.
    resp = await _call(
        admin_client, type="ha_wrapped/generate", scope="user", user_id=hass_read_only_user.id
    )
    assert resp["success"]


@pytest.mark.parametrize(
    "options", [{**DEFAULT_OPTIONS, CONF_AUTO_GENERATE: False, CONF_ADMINS_VIEW_USERS: True}]
)
async def test_admin_can_read_users_when_enabled(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_user: User
) -> None:
    """With the option on, admins can read other users' recaps."""
    client = await hass_ws_client(hass)
    resp = await _call(
        client, type="ha_wrapped/recap/get", scope="user", user_id=hass_read_only_user.id
    )
    assert resp["success"]


async def test_excluded_user(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    hass_read_only_user: User,
    setup_integration: MockConfigEntry,
) -> None:
    """An excluded user can't generate a recap and info says so."""
    hass.config_entries.async_update_entry(
        setup_integration,
        options={**setup_integration.options, CONF_EXCLUDED_USERS: [hass_read_only_user.id]},
    )
    await hass.async_block_till_done()
    client = await hass_ws_client(hass, hass_read_only_access_token)
    info = (await _call(client, type="ha_wrapped/info"))["result"]
    assert info["has_user_wrapped"] is False
    assert info["user_excluded_by_admin"] is True
    resp = await _call(client, type="ha_wrapped/generate", scope="user")
    assert resp["error"]["code"] == "unauthorized"
    assert "excluded" in resp["error"]["message"]


@pytest.mark.parametrize(
    ("msg", "error"),
    [
        ({"scope": "home", "year": 1999}, "invalid_format"),
        ({"scope": "home", "year": 2999}, "invalid_format"),
        ({"scope": "user", "user_id": "nobody"}, "invalid_format"),
        ({"scope": "everyone"}, "invalid_format"),
    ],
)
async def test_invalid_requests(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, msg: dict[str, Any], error: str
) -> None:
    """Bad years, unknown users and unknown scopes are rejected."""
    client = await hass_ws_client(hass)
    for command in ("ha_wrapped/recap/get", "ha_wrapped/generate"):
        resp = await _call(client, type=command, **msg)
        assert resp["error"]["code"] == error


@pytest.mark.parametrize("command", ["ha_wrapped/recap/get", "ha_wrapped/narration/preview"])
@pytest.mark.parametrize("err", [OSError("disk"), HomeAssistantError("store")])
async def test_unreadable_recap_is_a_storage_error(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    setup_integration: MockConfigEntry,
    command: str,
    err: Exception,
) -> None:
    """A recap that can't be read reports storage_error instead of an unknown error."""
    client = await hass_ws_client(hass)
    with patch.object(setup_integration.runtime_data.jobs, "async_get_recap", side_effect=err):
        resp = await _call(client, type=command, scope="home", year=2025)
    assert resp["error"]["code"] == "storage_error"


async def test_system_user_has_no_recap(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """System-generated users can't have a My Wrapped."""
    system = await hass.auth.async_create_system_user("bot")
    client = await hass_ws_client(hass)
    resp = await _call(client, type="ha_wrapped/generate", scope="user", user_id=system.id)
    assert resp["error"]["code"] == "invalid_format"


async def test_one_job_at_a_time(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, blocked_job: asyncio.Event
) -> None:
    """A second generate while one runs is refused; status reports the running job."""
    client = await hass_ws_client(hass)
    assert (await _call(client, type="ha_wrapped/generate", scope="home", year=2025))["success"]
    resp = await _call(client, type="ha_wrapped/generate", scope="user", year=2025)
    assert resp["error"]["code"] == "already_running"

    status = (await _call(client, type="ha_wrapped/status"))["result"]
    assert status["running"] is True
    assert status["jobs"][0]["state"] == "generating"
    assert status["recorder"] == {
        "dialect": "sqlite",
        "schema_version": 53,
        "schema_supported": True,
    }

    blocked_job.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    status = (await _call(client, type="ha_wrapped/status"))["result"]
    assert status["running"] is False
    assert status["jobs"][0]["state"] == "ready"


async def test_status_hides_what_user_cannot_see(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_access_token: str
) -> None:
    """Non-admins see only their own jobs and no recorder details."""
    admin = await hass_ws_client(hass)
    await _call(admin, type="ha_wrapped/generate", scope="home", year=2025)
    await hass.async_block_till_done(wait_background_tasks=True)

    user = await hass_ws_client(hass, hass_read_only_access_token)
    await _call(user, type="ha_wrapped/generate", scope="user", year=2025)
    await hass.async_block_till_done(wait_background_tasks=True)

    status = (await _call(user, type="ha_wrapped/status"))["result"]
    assert "recorder" not in status
    assert [job["scope"] for job in status["jobs"]] == ["user"]


async def test_subscribe(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, hass_read_only_access_token: str
) -> None:
    """Subscribers get updates for jobs they may see, and nothing else."""
    user = await hass_ws_client(hass, hass_read_only_access_token)
    resp = await _call(user, type="ha_wrapped/subscribe")
    assert resp["success"]
    sub_id = resp["id"]

    admin = await hass_ws_client(hass)
    await _call(admin, type="ha_wrapped/generate", scope="home", year=2025)
    await hass.async_block_till_done(wait_background_tasks=True)

    await user.send_json_auto_id({"type": "ha_wrapped/generate", "scope": "user", "year": 2025})
    events = []
    while not events or events[-1]["state"] != "ready":
        msg = await user.receive_json()
        if msg["type"] == "event":
            assert msg["id"] == sub_id
            events.append(msg["event"]["job"])
    assert {e["scope"] for e in events} == {"user"}
    assert events[0]["state"] == "generating"
    assert events[-1]["state"] == "ready"
    assert [e["progress"] for e in events] == sorted(e["progress"] for e in events)


async def test_not_loaded(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, setup_integration: MockConfigEntry
) -> None:
    """Commands answer not_loaded while the entry is unloaded."""
    await hass.config_entries.async_unload(setup_integration.entry_id)
    client = await hass_ws_client(hass)
    for msg in (
        {"type": "ha_wrapped/info"},
        {"type": "ha_wrapped/status"},
        {"type": "ha_wrapped/subscribe"},
        {"type": "ha_wrapped/recap/get", "scope": "home"},
        {"type": "ha_wrapped/generate", "scope": "home"},
        {"type": "ha_wrapped/cancel", "scope": "home", "job_id": "old-attempt"},
        {"type": "ha_wrapped/sources/get"},
        {
            "type": "ha_wrapped/sources/set",
            "calendars": [],
            "todos": [],
            "share_manual_actions": False,
        },
        {"type": "ha_wrapped/narration/preview", "scope": "home"},
    ):
        resp = await _call(client, **msg)
        assert resp["error"]["code"] == "not_loaded"


SOURCES_SET = {
    "type": "ha_wrapped/sources/set",
    "calendars": [],
    "todos": [],
    "share_manual_actions": True,
}


async def test_system_user_has_no_personal_sources(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A system-generated caller can neither list nor save personal sources."""
    system = await hass.auth.async_create_system_user("bot")
    token = hass.auth.async_create_access_token(await hass.auth.async_create_refresh_token(system))
    client = await hass_ws_client(hass, token)
    for msg in ({"type": "ha_wrapped/sources/get"}, SOURCES_SET):
        resp = await _call(client, **msg)
        assert resp["error"]["code"] == ERR_UNAUTHORIZED
        assert resp["error"]["message"] == websocket_api.MESSAGES["unknown_user"]


@pytest.mark.parametrize("msg", [{"type": "ha_wrapped/sources/get"}, SOURCES_SET])
async def test_privacy_change_during_source_policy_is_refused(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    setup_integration: MockConfigEntry,
    msg: dict[str, Any],
) -> None:
    """A policy built under superseded options is never used, and subscribers are told."""
    client = await hass_ws_client(hass)
    subscribed = await _call(client, type="ha_wrapped/subscribe")
    assert subscribed["success"]
    original = websocket_api.async_source_policy

    async def options_change_meanwhile(*args: Any, **kwargs: Any) -> Any:
        policy = await original(*args, **kwargs)
        hass.config_entries.async_update_entry(
            setup_integration,
            options={**setup_integration.options, CONF_HOME_VISIBILITY: "everyone"},
        )
        await hass.async_block_till_done()
        return policy

    with patch.object(websocket_api, "async_source_policy", options_change_meanwhile):
        await client.send_json_auto_id(msg)
        received = [await client.receive_json() for _ in range(2)]
    event = next(item for item in received if item["type"] == "event")
    result = next(item for item in received if item["type"] == "result")
    assert event == {
        "id": subscribed["id"],
        "type": "event",
        "event": {"privacy_changed": True},
    }
    assert result["error"]["code"] == ERR_UNAUTHORIZED
    assert result["error"]["message"] == websocket_api.MESSAGES["privacy_changed"]
    jobs = setup_integration.runtime_data.jobs
    assert not jobs.privacy.sources
