"""Saved images in the Media panel: only people who may open the recap ever see them."""

from __future__ import annotations

from collections.abc import AsyncIterator
from http import HTTPStatus
from pathlib import Path
from typing import Any
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.components.http import KEY_HASS_USER
from homeassistant.components.media_source import MediaSourceItem, Unresolvable
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import current_request
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.ha_wrapped import media_library
from custom_components.ha_wrapped.const import (
    CONF_ADMINS_VIEW_USERS,
    CONF_HOME_VISIBILITY,
    DOMAIN,
    VISIBILITY_EVERYONE,
)
from custom_components.ha_wrapped.media_http import current_viewer, recap_title
from custom_components.ha_wrapped.media_library import MediaItem, MediaRejectedError, check_media
from custom_components.ha_wrapped.media_source import WrappedMediaSource
from custom_components.ha_wrapped.models import RecapKey

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64
WEBM = b"\x1aE\xdf\xa3" + b"\0" * 64
MP4 = b"\0\0\0\x18ftypmp42" + b"\0" * 64


async def _recap(hass: HomeAssistant, entry: MockConfigEntry, key: RecapKey) -> None:
    entry.runtime_data.jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)


async def _upload(client: Any, data: Any = PNG, mime: str = "image/png", **query: str) -> Any:
    params = {"scope": "home", "year": "2025", "title": "Energy", **query}
    return await client.post(
        "/api/ha_wrapped/media", params=params, data=data, headers={"Content-Type": mime}
    )


async def _browse(client: Any, uri: str = "media-source://ha_wrapped") -> dict[str, Any]:
    await client.send_json_auto_id({"type": "media_source/browse_media", "media_content_id": uri})
    return await client.receive_json()


async def _media(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "media_source", {})


async def test_home_items_follow_home_visibility(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    await _media(hass)
    await _recap(hass, setup_integration, RecapKey("home", 2025))
    admin = await hass_client()
    response = await _upload(admin, names="1")
    assert response.status == HTTPStatus.OK
    saved = await response.json()
    assert saved["url"] == f"/api/ha_wrapped/media/{saved['id']}"

    ws = await hass_ws_client(hass)
    root = (await _browse(ws))["result"]
    assert [child["title"] for child in root["children"]] == ["Home Wrapped 2025"]
    folder = (await _browse(ws, root["children"][0]["media_content_id"]))["result"]
    [image] = folder["children"]
    assert (image["title"], image["media_class"], image["can_play"]) == ("Energy", "image", True)
    await ws.send_json_auto_id(
        {"type": "media_source/resolve_media", "media_content_id": image["media_content_id"]}
    )
    resolved = (await ws.receive_json())["result"]
    assert resolved["mime_type"] == "image/png"
    assert resolved["url"].startswith(saved["url"])
    served = await admin.get(saved["url"])
    assert served.status == HTTPStatus.OK
    assert await served.read() == PNG
    assert served.headers["Cache-Control"] == "private, no-cache"

    # Home Wrapped is admin-only by default: a regular user sees and fetches nothing.
    reader = await hass_ws_client(hass, hass_read_only_access_token)
    assert (await _browse(reader))["result"]["children"] == []
    other = await hass_client(hass_read_only_access_token)
    assert (await other.get(saved["url"])).status == HTTPStatus.NOT_FOUND
    await reader.send_json_auto_id(
        {"type": "media_source/resolve_media", "media_content_id": image["media_content_id"]}
    )
    assert not (await reader.receive_json())["success"]

    hass.config_entries.async_update_entry(
        setup_integration,
        options={**setup_integration.options, CONF_HOME_VISIBILITY: VISIBILITY_EVERYONE},
    )
    await hass.async_block_till_done()
    assert len((await _browse(reader))["result"]["children"]) == 1
    assert (await other.get(saved["url"])).status == HTTPStatus.OK


async def test_personal_items_are_only_their_owners(
    hass: HomeAssistant,
    *,
    setup_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    hass_read_only_user: User,
) -> None:
    await _media(hass)
    key = RecapKey("user", 2025, hass_read_only_user.id)
    await _recap(hass, setup_integration, key)
    owner = await hass_client(hass_read_only_access_token)
    response = await _upload(owner, scope="user", month="", title="Steps")
    assert response.status == HTTPStatus.BAD_REQUEST  # An empty month is not a month.
    response = await _upload(owner, scope="user", title="Steps")
    assert response.status == HTTPStatus.OK
    url = (await response.json())["url"]

    reader = await hass_ws_client(hass, hass_read_only_access_token)
    assert [c["title"] for c in (await _browse(reader))["result"]["children"]] == [
        "My Wrapped 2025"
    ]
    admin_ws = await hass_ws_client(hass)
    assert (await _browse(admin_ws))["result"]["children"] == []
    admin = await hass_client()
    assert (await admin.get(url)).status == HTTPStatus.NOT_FOUND
    # The admin can't file into someone else's recap either.
    forbidden = await _upload(admin, scope="user", user_id=hass_read_only_user.id)
    assert forbidden.status == HTTPStatus.FORBIDDEN

    hass.config_entries.async_update_entry(
        setup_integration, options={**setup_integration.options, CONF_ADMINS_VIEW_USERS: True}
    )
    await hass.async_block_till_done()
    titles = [c["title"] for c in (await _browse(admin_ws))["result"]["children"]]
    assert titles == [f"{hass_read_only_user.name}'s Wrapped 2025"]

    # Opting out erases the saved files with the recaps.
    library = setup_integration.runtime_data.jobs.media
    [item] = await library.async_items()
    path = library.path(item)
    assert path.exists()
    await setup_integration.runtime_data.jobs.async_set_opt_out(hass_read_only_user.id, True)
    assert await library.async_items() == []
    assert not path.exists()


@pytest.mark.parametrize(
    ("data", "mime", "query", "status", "reason"),
    [
        (PNG, "image/gif", {}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_type"),
        (WEBM, "image/png", {}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "not_that_type"),
        (PNG, "image/png", {"scope": "nope"}, HTTPStatus.BAD_REQUEST, "invalid_recap"),
        (PNG, "image/png", {"year": "1999"}, HTTPStatus.BAD_REQUEST, "invalid_recap"),
        (PNG, "image/png", {"year": "x"}, HTTPStatus.BAD_REQUEST, "invalid_recap"),
        (PNG, "image/png", {"year": "2024"}, HTTPStatus.NOT_FOUND, "no_recap"),
    ],
)
async def test_uploads_are_checked(
    hass: HomeAssistant,
    *,
    setup_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    data: bytes,
    mime: str,
    query: dict[str, str],
    status: HTTPStatus,
    reason: str,
) -> None:
    await _recap(hass, setup_integration, RecapKey("home", 2025))
    response = await _upload(await hass_client(), data, mime, **query)
    assert response.status == status
    assert (await response.json())["error"] == reason
    assert await setup_integration.runtime_data.jobs.media.async_items() == []


async def test_regular_users_cannot_file_into_home_and_size_is_capped(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    hass_read_only_access_token: str,
) -> None:
    await _recap(hass, setup_integration, RecapKey("home", 2025))
    reader = await hass_client(hass_read_only_access_token)
    assert (await _upload(reader)).status == HTTPStatus.FORBIDDEN
    admin = await hass_client()
    with patch.dict(media_library.MEDIA_TYPES, {"image/png": (PNG[:8], 0, ".png", 10)}):
        response = await _upload(admin)
    assert response.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    for data, mime in ((WEBM, "video/webm"), (MP4, "video/mp4")):
        assert (await _upload(admin, data, mime)).status == HTTPStatus.OK


async def test_bodies_without_a_length_are_capped_while_read(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    await _recap(hass, setup_integration, RecapKey("home", 2025))
    admin = await hass_client()

    async def chunked(data: bytes) -> AsyncIterator[bytes]:
        """Stream the body so the request carries no Content-Length."""
        for start in range(0, len(data), 8):
            yield data[start : start + 8]

    with patch.dict(media_library.MEDIA_TYPES, {"image/png": (PNG[:8], 0, ".png", 10)}):
        response = await _upload(admin, chunked(PNG))
    assert response.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    assert (await response.json())["error"] == "too_large"
    assert (await _upload(admin, chunked(PNG))).status == HTTPStatus.OK
    assert len(await setup_integration.runtime_data.jobs.media.async_items()) == 1


async def test_oldest_items_beyond_the_cap_are_removed(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    library = setup_integration.runtime_data.jobs.media
    key = RecapKey("home", 2025)
    with patch.object(media_library, "MAX_PER_RECAP", 2):
        first = await library.async_add(key, "One", "image/png", PNG, names=False)
        await library.async_add(key, "Two", "image/png", PNG, names=False)
        await library.async_add(key, "Three", "image/png", PNG, names=False)
        await library.async_add(RecapKey("home", 2024), "Other", "image/png", PNG, names=False)
    titles = sorted(item.title for item in await library.async_items())
    assert titles == ["Other", "Three", "Two"]
    assert not library.path(first).exists()
    assert await library.async_get(first.id) is None


async def test_a_failed_index_write_leaves_no_file(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    library = setup_integration.runtime_data.jobs.media
    with (
        patch.object(library._store, "async_save", side_effect=OSError("disk")),
        pytest.raises(OSError, match="disk"),
    ):
        await library.async_add(RecapKey("home", 2025), "", "image/png", PNG, names=False)
    assert await library.async_items() == []
    assert not any(library.folder.iterdir())


async def test_removing_the_integration_removes_the_files(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    library = setup_integration.runtime_data.jobs.media
    item = await library.async_add(RecapKey("home", 2025), "  ", "image/png", PNG, names=False)
    assert item.title == "HA Wrapped"
    folder: Path = library.folder
    assert await hass.async_add_executor_job(folder.exists)
    await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert not await hass.async_add_executor_job(folder.exists)


async def test_no_viewer_sees_nothing(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    """An automation has no user behind it, so the media source shows it nothing."""
    library = setup_integration.runtime_data.jobs.media
    item = await library.async_add(RecapKey("home", 2025), "Energy", "image/png", PNG, names=False)
    source = WrappedMediaSource(hass)
    assert current_viewer() is None
    root = await source.async_browse_media(MediaSourceItem(hass, DOMAIN, "", None))
    assert root.children == []
    with pytest.raises(Unresolvable):
        await source.async_resolve_media(MediaSourceItem(hass, DOMAIN, f"x/{item.id}", None))
    with pytest.raises(Unresolvable):
        await source.async_browse_media(MediaSourceItem(hass, DOMAIN, "nope", None))
    # An authenticated HTTP request is a viewer too (signed paths and REST calls).
    token = current_request.set({KEY_HASS_USER: hass_admin_user})  # type: ignore[arg-type]
    try:
        assert current_viewer() is hass_admin_user
        root = await source.async_browse_media(MediaSourceItem(hass, DOMAIN, "", None))
        assert len(root.children) == 1
    finally:
        current_request.reset(token)


@pytest.mark.parametrize(
    ("key", "owner", "title"),
    [
        (RecapKey("home", 2025), None, "Home Wrapped 2025"),
        (RecapKey("home", 2025, month=3), None, "Home Wrapped March 2025"),
        (RecapKey("user", 2025, "u"), None, "My Wrapped 2025"),
        (
            RecapKey("user", 2025, "u", start="2025-02-01", end="2025-03-01"),
            "Sam",
            "Sam's Wrapped 2025-02-01 to 2025-03-01",
        ),
    ],
)
def test_recap_titles(key: RecapKey, owner: str | None, title: str) -> None:
    assert recap_title(key, owner) == title


def test_malformed_index_entries_are_dropped() -> None:
    good = MediaItem.from_dict(
        {
            "id": "abc123",
            "scope": "home",
            "year": 2025,
            "title": "T",
            "mime": "image/png",
            "created": "2025-01-01T00:00:00+00:00",
            "names": False,
            "size": 3,
        }
    )
    assert good is not None
    assert MediaItem.from_dict({**good.as_dict(), "id": "../etc"}) is None
    assert MediaItem.from_dict({**good.as_dict(), "mime": "text/html"}) is None
    assert MediaItem.from_dict({**good.as_dict(), "created": "never"}) is None
    assert MediaItem.from_dict({"id": "x"}) is None


def test_check_media() -> None:
    check_media("video/mp4", MP4)
    with pytest.raises(MediaRejectedError, match="not_that_type"):
        check_media("video/mp4", PNG)


async def test_upload_that_outlives_an_opt_out_is_refused(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    hass_admin_user: User,
) -> None:
    key = RecapKey("user", 2025, hass_admin_user.id)
    await _recap(hass, setup_integration, key)
    jobs = setup_integration.runtime_data.jobs
    client = await hass_client()

    async def slow_body(*_: Any) -> bytes:
        await jobs.async_set_opt_out(hass_admin_user.id, True)
        return PNG

    with patch("custom_components.ha_wrapped.media_http._async_read_capped", slow_body):
        response = await _upload(client, scope="user")
    assert response.status == HTTPStatus.FORBIDDEN
    assert await jobs.media.async_items() == []


async def test_failed_purge_and_full_disk_are_reported_and_retryable(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_client: ClientSessionGenerator
) -> None:
    await _recap(hass, setup_integration, RecapKey("home", 2025))
    client = await hass_client()
    media = setup_integration.runtime_data.jobs.media
    assert (await _upload(client)).status == HTTPStatus.OK
    [item] = await media.async_items()
    with patch.object(media._store, "async_save", side_effect=OSError):
        assert (await _upload(client)).status == HTTPStatus.INSUFFICIENT_STORAGE
        with pytest.raises(OSError):  # noqa: PT011 -- the storage error itself
            await media.async_purge()
    assert await media.async_items() == [item]
    await media.async_purge()
    assert not media.path(item).exists()
