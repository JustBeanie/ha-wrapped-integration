"""WebSocket commands for the panel and the card (SPEC §2, §4).

Every command checks permissions on the server against `connection.user`.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from ._compat import vol
from .const import SCOPES
from .helpers import InvalidRequestError, async_resolve_key, default_year, loaded_entry
from .models import AlreadyRunningError, Job, WrappedConfigEntry
from .permissions import (
    PermissionDeniedError,
    can_view_home,
    check_generate,
    check_view,
    eligible_user,
)

ERR_NOT_LOADED = "not_loaded"
ERR_ALREADY_RUNNING = "already_running"

MESSAGES = {
    "invalid_period": "Choose a valid month or up to one year of dates through today.",
    "home_admin_only": "Home Wrapped is only available to administrators.",
    "other_user": "You can only see your own Wrapped.",
    "user_excluded": "This user is excluded from Wrapped.",
    "invalid_year": "That year is outside the supported range.",
    "user_required": "A user is required for a user recap.",
    "unknown_user": "That user does not exist or cannot have a Wrapped.",
}

KEY_SCHEMA: dict[Any, Any] = {
    vol.Required("scope"): vol.In(SCOPES),
    vol.Optional("year"): vol.Coerce(int),
    vol.Optional("user_id"): str,
    vol.Optional("month"): vol.Coerce(int),
    vol.Optional("start"): str,
    vol.Optional("end"): str,
}


@callback
def async_register(hass: HomeAssistant) -> None:
    """Register the WebSocket commands."""
    websocket_api.async_register_command(hass, ws_info)
    websocket_api.async_register_command(hass, ws_recap_get)
    websocket_api.async_register_command(hass, ws_generate)
    websocket_api.async_register_command(hass, ws_status)
    websocket_api.async_register_command(hass, ws_subscribe)


def _entry_or_error(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int
) -> WrappedConfigEntry | None:
    entry = loaded_entry(hass)
    if entry is None:
        connection.send_error(msg_id, ERR_NOT_LOADED, "HA Wrapped is not set up.")
    return entry


def _job_visible(
    entry: WrappedConfigEntry, connection: websocket_api.ActiveConnection, job: Job
) -> bool:
    try:
        check_view(connection.user, entry.runtime_data.settings, job.key)
    except PermissionDeniedError:
        return False
    return True


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/info"})
@callback
def ws_info(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Tell the frontend what this user may do."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    settings = entry.runtime_data.settings
    user = connection.user
    connection.send_result(
        msg["id"],
        {
            "default_year": default_year(),
            "can_view_home": can_view_home(user, settings),
            "can_generate_home": user.is_admin,
            "has_user_wrapped": eligible_user(user) and user.id not in settings.excluded_users,
            "is_admin": user.is_admin,
        },
    )


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/recap/get", **KEY_SCHEMA})
@websocket_api.async_response
async def ws_recap_get(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return a recap, or null if it has not been generated."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    user = connection.user
    try:
        key = await async_resolve_key(
            hass,
            msg["scope"],
            msg.get("year"),
            msg.get("user_id"),
            user.id,
            month=msg.get("month"),
            start=msg.get("start"),
            end=msg.get("end"),
        )
        check_view(user, entry.runtime_data.settings, key)
    except InvalidRequestError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, MESSAGES[err.reason])
        return
    except PermissionDeniedError as err:
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
        return
    recap = await entry.runtime_data.jobs.async_get_recap(key)
    connection.send_result(msg["id"], {"recap": recap.as_dict() if recap else None})


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/generate", **KEY_SCHEMA})
@websocket_api.async_response
async def ws_generate(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Start generating a recap."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    user = connection.user
    try:
        key = await async_resolve_key(
            hass,
            msg["scope"],
            msg.get("year"),
            msg.get("user_id"),
            user.id,
            month=msg.get("month"),
            start=msg.get("start"),
            end=msg.get("end"),
        )
        check_generate(user, entry.runtime_data.settings, key)
        job = entry.runtime_data.jobs.async_start(key)
    except InvalidRequestError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, MESSAGES[err.reason])
        return
    except PermissionDeniedError as err:
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
        return
    except AlreadyRunningError:
        connection.send_error(
            msg["id"], ERR_ALREADY_RUNNING, "Another recap is being generated. Try again shortly."
        )
        return
    connection.send_result(msg["id"], {"job": job.as_dict()})


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/status"})
@callback
def ws_status(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return the jobs this user may see; admins also get the recorder check."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    data = entry.runtime_data
    result: dict[str, Any] = {
        "jobs": [
            job.as_dict() for job in data.jobs.jobs.values() if _job_visible(entry, connection, job)
        ],
        "running": data.jobs.running is not None,
    }
    if connection.user.is_admin:
        result["recorder"] = {
            "dialect": data.dialect,
            "schema_version": data.schema_version,
            "schema_supported": data.schema_supported,
        }
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Push job updates this user may see."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return

    @callback
    def _forward(job: Job) -> None:
        if _job_visible(entry, connection, job):
            connection.send_message(websocket_api.event_message(msg["id"], {"job": job.as_dict()}))

    connection.subscriptions[msg["id"]] = entry.runtime_data.jobs.async_subscribe(_forward)
    connection.send_result(msg["id"])
