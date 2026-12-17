"""WebSocket commands for the panel and the card (SPEC §2, §4).

Every command checks permissions on the server against `connection.user`.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from ._compat import vol
from .const import ENGINE_REVISION, SCOPES
from .helpers import InvalidRequestError, async_resolve_key, default_year, loaded_entry
from .models import AlreadyRunningError, Job, Settings, WrappedConfigEntry
from .narration import build_request
from .notifications_api import async_register as async_register_notifications
from .permissions import (
    PermissionDeniedError,
    can_view_home,
    check_generate,
    check_view,
    eligible_user,
)
from .privacy import SIGNAL_PRIVACY_CHANGED, PersonalSources
from .providers.access import SourcePolicy, async_source_policy

ERR_NOT_LOADED = "not_loaded"
ERR_ALREADY_RUNNING = "already_running"

MESSAGES = {
    "storage_error": "The saved Wrapped could not be read. Try again.",
    "privacy_changed": "The privacy settings changed. Refresh and try again.",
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
    websocket_api.async_register_command(hass, ws_narration_preview)
    websocket_api.async_register_command(hass, ws_generate)
    websocket_api.async_register_command(hass, ws_cancel)
    websocket_api.async_register_command(hass, ws_status)
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_privacy_set)
    websocket_api.async_register_command(hass, ws_sources_get)
    websocket_api.async_register_command(hass, ws_sources_set)
    async_register_notifications(hass)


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
    # Runtime settings fold in personal opt-outs; this flag reports the admin's list alone.
    admin_excluded = Settings.from_options(entry.options).excluded_users
    user = connection.user
    connection.send_result(
        msg["id"],
        {
            "default_year": default_year(),
            "engine": ENGINE_REVISION,
            "can_view_home": can_view_home(user, settings),
            "can_generate_home": user.is_admin,
            "has_user_wrapped": eligible_user(user) and user.id not in settings.excluded_users,
            "is_admin": user.is_admin,
            "user_opted_out": user.id in entry.runtime_data.jobs.privacy.opted_out,
            "privacy_revision": entry.runtime_data.jobs.privacy.revision,
            "can_set_privacy": eligible_user(user),
            "user_excluded_by_admin": user.id in admin_excluded,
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
    try:
        recap = await entry.runtime_data.jobs.async_get_recap(key)
        check_view(user, entry.runtime_data.settings, key)
    except PermissionDeniedError as err:
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
        return
    except (OSError, HomeAssistantError):
        connection.send_error(msg["id"], "storage_error", MESSAGES["storage_error"])
        return
    connection.send_result(msg["id"], {"recap": recap.as_dict() if recap else None})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ha_wrapped/privacy/set",
        vol.Required("opted_out"): bool,
    }
)
@websocket_api.async_response
async def ws_privacy_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Only the authenticated user can change their own consent, including administrators."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    if not eligible_user(connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES["unknown_user"])
        return
    try:
        await entry.runtime_data.jobs.async_set_opt_out(connection.user.id, msg["opted_out"])
    except (OSError, HomeAssistantError):
        connection.send_error(
            msg["id"],
            "storage_error",
            "The preference could not be fully saved. Refresh and try again.",
        )
        return
    connection.send_result(
        msg["id"], {"opted_out": connection.user.id in entry.runtime_data.jobs.privacy.opted_out}
    )


async def _personal_policy(
    hass: HomeAssistant, entry: WrappedConfigEntry, user_id: str
) -> SourcePolicy:
    settings = entry.runtime_data.settings
    policy = await async_source_policy(
        hass,
        "user",
        user_id,
        excluded_users=settings.excluded_users,
        excluded_entities=settings.excluded_entities,
        excluded_areas=settings.excluded_areas,
    )
    if settings != entry.runtime_data.settings:
        raise PermissionDeniedError("privacy_changed")
    return policy


@websocket_api.websocket_command({vol.Required("type"): "ha_wrapped/sources/get"})
@websocket_api.async_response
async def ws_sources_get(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Offer readable list IDs; never fetch their contents or another user's selections."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    user_id = connection.user.id
    if not eligible_user(connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES["unknown_user"])
        return
    enabled = user_id not in entry.runtime_data.settings.excluded_users
    candidates = []
    if enabled:
        try:
            policy = await _personal_policy(hass, entry, user_id)
        except PermissionDeniedError as err:
            connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
            return
        candidates = [
            {"entity_id": state.entity_id, "name": state.name, "domain": state.domain}
            for domain in ("calendar", "todo")
            for state in hass.states.async_all(domain)
            if policy.allows(state.entity_id)
        ]
    sources = entry.runtime_data.jobs.privacy.sources.get(user_id, PersonalSources())
    if enabled:
        # Removed or newly unreadable selections must not prevent saving remaining sources.
        available = {item["entity_id"] for item in candidates}
        sources = PersonalSources(
            tuple(entity_id for entity_id in sources.calendars if entity_id in available),
            tuple(entity_id for entity_id in sources.todos if entity_id in available),
            sources.share_manual_actions,
        )
    connection.send_result(
        msg["id"], {"enabled": enabled, "sources": sources.as_dict(), "candidates": candidates}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "ha_wrapped/sources/set",
        vol.Required("calendars"): [cv.entity_id],
        vol.Required("todos"): [cv.entity_id],
        vol.Required("share_manual_actions"): bool,
    }
)
@websocket_api.async_response
async def ws_sources_set(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Persist only this caller's explicit source selections and comparison consent."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    if not eligible_user(connection.user):
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES["unknown_user"])
        return
    try:
        policy = await _personal_policy(hass, entry, connection.user.id)
        for key, domain in (("calendars", "calendar"), ("todos", "todo")):
            if any(
                entity_id.partition(".")[0] != domain or not policy.allows(entity_id)
                for entity_id in msg[key]
            ):
                connection.send_error(
                    msg["id"],
                    websocket_api.ERR_UNAUTHORIZED,
                    "Choose readable calendar or to-do lists.",
                )
                return
        sources = PersonalSources(
            tuple(sorted(set(msg["calendars"]))),
            tuple(sorted(set(msg["todos"]))),
            msg["share_manual_actions"],
        )
        await entry.runtime_data.jobs.async_set_sources(connection.user.id, sources)
    except PermissionDeniedError as err:
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
        return
    except (OSError, HomeAssistantError):
        connection.send_error(
            msg["id"], "storage_error", "Your sources could not be saved. Try again."
        )
        return
    connection.send_result(msg["id"], sources.as_dict())


@websocket_api.websocket_command(
    {vol.Required("type"): "ha_wrapped/narration/preview", **KEY_SCHEMA}
)
@websocket_api.async_response
async def ws_narration_preview(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Show exactly what AI narration sends for this recap, before any call (SPEC §7)."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    user = connection.user
    settings = entry.runtime_data.settings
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
        check_view(user, settings, key)
        recap = await entry.runtime_data.jobs.async_get_recap(key)
        check_view(user, settings, key)
    except InvalidRequestError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, MESSAGES[err.reason])
        return
    except PermissionDeniedError as err:
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
        return
    except (OSError, HomeAssistantError):
        connection.send_error(msg["id"], "storage_error", MESSAGES["storage_error"])
        return
    request = (
        build_request(recap.cards, key.scope, settings.ai_tone, settings.ai_include_names)
        if recap is not None
        else None
    )
    connection.send_result(
        msg["id"],
        {
            "enabled": settings.ai_task_entity is not None,
            "preview": request.preview(settings.ai_task_entity) if request else None,
        },
    )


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
        job = entry.runtime_data.jobs.async_start(key, actor_id=user.id)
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


@websocket_api.websocket_command(
    {vol.Required("type"): "ha_wrapped/cancel", vol.Required("job_id"): str, **KEY_SCHEMA}
)
@websocket_api.async_response
async def ws_cancel(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Cancel only the authorized current attempt; a stale request cannot stop its replacement."""
    if (entry := _entry_or_error(hass, connection, msg["id"])) is None:
        return
    try:
        key = await async_resolve_key(
            hass,
            msg["scope"],
            msg.get("year"),
            msg.get("user_id"),
            connection.user.id,
            month=msg.get("month"),
            start=msg.get("start"),
            end=msg.get("end"),
        )
        check_generate(connection.user, entry.runtime_data.settings, key)
        check_view(connection.user, entry.runtime_data.settings, key)
    except InvalidRequestError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, MESSAGES[err.reason])
        return
    except PermissionDeniedError as err:
        connection.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, MESSAGES[err.reason])
        return
    try:
        accepted = await entry.runtime_data.jobs.async_request_cancel(key, msg["job_id"])
    except (OSError, HomeAssistantError):
        connection.send_error(
            msg["id"], "storage_error", "The stop request could not be saved. Try again."
        )
        return
    connection.send_result(msg["id"], {"cancel_requested": accepted})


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
        result["recovery"] = data.jobs.recovery_status
        result["rollups"] = data.rollups.status if data.rollups is not None else None
        result["observations"] = data.observations.status if data.observations is not None else None
        result["schedule"] = data.schedule.status if data.schedule is not None else None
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

    stop_jobs = entry.runtime_data.jobs.async_subscribe(_forward)

    @callback
    def _privacy_changed() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"privacy_changed": True}))

    stop_privacy = async_dispatcher_connect(hass, SIGNAL_PRIVACY_CHANGED, _privacy_changed)

    @callback
    def _unsubscribe() -> None:
        stop_jobs()
        stop_privacy()

    connection.subscriptions[msg["id"]] = _unsubscribe
    connection.send_result(msg["id"])
