"""Upload and serve saved Media panel items, checking the recap's permissions every time."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from aiohttp import web
from homeassistant.auth.models import User
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.components.websocket_api.connection import current_connection
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import current_request

from .const import DOMAIN
from .helpers import InvalidRequestError, async_resolve_key, loaded_entry
from .media_library import MEDIA_TYPES, MediaItem, MediaRejectedError
from .permissions import PermissionDeniedError, check_view

if TYPE_CHECKING:
    from .models import RecapKey, WrappedConfigEntry

MEDIA_URL = "/api/ha_wrapped/media"
DATA_VIEWS = f"{DOMAIN}_media_views"
MONTHS = (
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)  # fmt: skip


def media_url(item: MediaItem) -> str:
    """Return the authenticated path that serves an item."""
    return f"{MEDIA_URL}/{item.id}"


def current_viewer() -> User | None:
    """Return the user behind the WebSocket message or HTTP request being handled.

    The media_source API passes no user, but HA keeps the active connection and request in
    context variables. With neither (an automation), nobody is assumed: nothing is visible.
    """
    if (connection := current_connection.get()) is not None:
        return connection.user
    if (request := current_request.get()) is not None:
        user = request.get(KEY_HASS_USER)
        return user if isinstance(user, User) else None
    return None


def can_view(entry: WrappedConfigEntry, user: User | None, key: RecapKey) -> bool:
    """Return True when this user may open the recap the item belongs to."""
    if user is None:
        return False
    try:
        check_view(user, entry.runtime_data.settings, key)
    except PermissionDeniedError:
        return False
    return True


def recap_title(key: RecapKey, owner: str | None) -> str:
    """Name a recap the way the panel does: 'Home Wrapped 2026', 'My Wrapped March 2026'."""
    if key.scope == "home":
        return _period_title("Home Wrapped", key)
    return _period_title(f"{owner}'s Wrapped" if owner else "My Wrapped", key)


def _period_title(who: str, key: RecapKey) -> str:
    if key.start and key.end:
        return f"{who} {key.start} to {key.end}"
    if key.month:
        return f"{who} {MONTHS[key.month - 1]} {key.year}"
    return f"{who} {key.year}"


def async_register_views(hass: HomeAssistant) -> None:
    """Register once per HA run: views can't be removed, so they look the entry up per call."""
    if hass.data.get(DATA_VIEWS):
        return
    hass.data[DATA_VIEWS] = True
    hass.http.register_view(MediaUploadView())
    hass.http.register_view(MediaItemView())


def _error(status: HTTPStatus, reason: str) -> web.Response:
    return web.json_response({"error": reason}, status=status)


class _RejectedError(Exception):
    def __init__(self, status: HTTPStatus, reason: str) -> None:
        super().__init__(reason)
        self.status, self.reason = status, reason


async def _async_read_capped(request: web.Request, cap: int) -> bytes:
    """Read the body, stopping as soon as it outgrows the cap (chunked bodies have no length)."""
    data = bytearray()
    async for chunk in request.content.iter_any():
        data += chunk
        if len(data) > cap:
            raise _RejectedError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "too_large")
    return bytes(data)


async def _async_upload_key(
    hass: HomeAssistant, entry: WrappedConfigEntry, user: User, request: web.Request
) -> RecapKey:
    """Return the recap an upload belongs to, or raise why it can't be saved there."""
    query = request.query
    mime = request.content_type
    if loaded_entry(hass) is not entry:
        raise _RejectedError(HTTPStatus.NOT_FOUND, "not_loaded")
    if mime not in MEDIA_TYPES:
        raise _RejectedError(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_type")
    if (request.content_length or 0) > MEDIA_TYPES[mime][3]:
        raise _RejectedError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "too_large")
    if query.get("scope") not in {"home", "user"}:
        raise _RejectedError(HTTPStatus.BAD_REQUEST, "invalid_recap")
    try:
        key = await async_resolve_key(
            hass,
            query["scope"],
            int(query["year"]) if "year" in query else None,
            query.get("user_id"),
            user.id,
            month=int(query["month"]) if "month" in query else None,
            start=query.get("start"),
            end=query.get("end"),
        )
        check_view(user, entry.runtime_data.settings, key)
    except (InvalidRequestError, ValueError) as err:
        raise _RejectedError(HTTPStatus.BAD_REQUEST, "invalid_recap") from err
    except PermissionDeniedError as err:
        raise _RejectedError(HTTPStatus.FORBIDDEN, "forbidden") from err
    try:
        recap = await entry.runtime_data.jobs.async_get_recap(key)
    except PermissionDeniedError as err:
        raise _RejectedError(HTTPStatus.FORBIDDEN, "forbidden") from err
    if recap is None:
        raise _RejectedError(HTTPStatus.NOT_FOUND, "no_recap")
    return key


class MediaUploadView(HomeAssistantView):
    """POST a file the browser drew, filed under a recap the caller may view."""

    url = MEDIA_URL
    name = "api:ha_wrapped:media"

    async def post(self, request: web.Request) -> web.Response:
        """Validate the recap, the caller and the bytes, then save."""
        hass: HomeAssistant = request.app["hass"]
        user: User = request[KEY_HASS_USER]
        if (entry := loaded_entry(hass)) is None:
            return _error(HTTPStatus.NOT_FOUND, "not_loaded")
        try:
            await _async_upload_key(hass, entry, user, request)
            data = await _async_read_capped(request, MEDIA_TYPES[request.content_type][3])
            jobs = entry.runtime_data.jobs
            # A slow upload can outlive an opt-out or unload. Opt-out cleanup takes this lock
            # too, so check again inside it: the file is refused, or saved in time to be erased.
            async with jobs.publication_lock:
                key = await _async_upload_key(hass, entry, user, request)
                item = await jobs.media.async_add(
                    key,
                    request.query.get("title", ""),
                    request.content_type,
                    data,
                    names=request.query.get("names") == "1",
                )
        except _RejectedError as err:
            return _error(err.status, err.reason)
        except MediaRejectedError as err:
            too_large = err.reason == "too_large"
            return _error(
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                if too_large
                else HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                err.reason,
            )
        except OSError:
            return _error(HTTPStatus.INSUFFICIENT_STORAGE, "storage_error")
        return web.json_response({"id": item.id, "url": media_url(item)})


class MediaItemView(HomeAssistantView):
    """GET one saved file; core's auth middleware verifies signed paths before this runs."""

    url = MEDIA_URL + "/{item_id}"
    name = "api:ha_wrapped:media:item"

    async def get(self, request: web.Request, item_id: str) -> web.StreamResponse:
        """Serve the bytes only to someone who may open the recap."""
        hass: HomeAssistant = request.app["hass"]
        entry = loaded_entry(hass)
        item = await entry.runtime_data.jobs.media.async_get(item_id) if entry else None
        # Missing and forbidden look the same, so ids can't be probed.
        if entry is None or item is None or not can_view(entry, request[KEY_HASS_USER], item.key):
            return _error(HTTPStatus.NOT_FOUND, "not_found")
        return web.FileResponse(
            entry.runtime_data.jobs.media.path(item),
            headers={
                "Content-Type": item.mime,
                "Cache-Control": "private, no-cache",
                "X-Content-Type-Options": "nosniff",
            },
        )
