"""Authenticated access to one user's optional Companion notification targets."""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from ._compat import vol
from .helpers import loaded_entry
from .notifications import MAX_TARGETS, owned_targets
from .permissions import PermissionDeniedError, eligible_user


@callback
def async_register(hass: HomeAssistant) -> None:
    """Add the two self-only preference commands."""
    websocket_api.async_register_command(hass, ws_get)
    websocket_api.async_register_command(hass, ws_set)


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/notifications/get"})
@websocket_api.async_response
async def ws_get(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Return only the caller's selected and currently registered devices."""
    entry = loaded_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "HA Wrapped is not set up.")
        return
    user = connection.user
    if not eligible_user(user):
        connection.send_error(
            msg["id"], websocket_api.ERR_UNAUTHORIZED, "This user is unavailable."
        )
        return
    jobs = entry.runtime_data.jobs
    enabled = user.id not in jobs.settings.excluded_users
    candidates = owned_targets(hass, user.id) if enabled else {}
    try:
        targets = await jobs.notification_preferences.get(user.id) if enabled else ()
    except (OSError, ValueError, HomeAssistantError):
        connection.send_error(msg["id"], "storage_error", "Notification settings could not load.")
        return
    connection.send_result(
        msg["id"],
        {
            "enabled": enabled,
            "targets": [target for target in targets if target in candidates],
            "candidates": [
                {"id": key, "name": value.name}
                for key, value in sorted(
                    candidates.items(), key=lambda item: item[1].name.casefold()
                )
            ],
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ha_wrapped/notifications/set",
        vol.Required("targets"): vol.All([str], vol.Length(max=MAX_TARGETS)),
    }
)
@websocket_api.async_response
async def ws_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Take the owner only from authentication, including when the caller is an admin."""
    entry = loaded_entry(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_loaded", "HA Wrapped is not set up.")
        return
    targets = tuple(sorted(set(msg["targets"])))
    try:
        await entry.runtime_data.jobs.async_set_notifications(connection.user.id, targets)
    except PermissionDeniedError:
        connection.send_error(
            msg["id"],
            websocket_api.ERR_UNAUTHORIZED,
            "Choose your own registered Companion app devices while Wrapped is enabled.",
        )
        return
    except (OSError, ValueError, HomeAssistantError):
        connection.send_error(
            msg["id"], "storage_error", "Notification settings could not be saved. Try again."
        )
        return
    connection.send_result(msg["id"], {"targets": list(targets)})
