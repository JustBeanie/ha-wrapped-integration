"""Saved recap images and videos in the Media panel, filtered per viewer like the recaps."""

from __future__ import annotations

from homeassistant.components.media_player import MediaClass
from homeassistant.components.media_source import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
    Unresolvable,
)
from homeassistant.core import HomeAssistant

from .const import DOMAIN, TITLE
from .helpers import loaded_entry
from .media_http import can_view, current_viewer, media_url, recap_title
from .media_library import MediaItem
from .models import RecapKey

SEPARATOR = "~"


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    """Set up the HA Wrapped media source."""
    return WrappedMediaSource(hass)


def _folder_id(key: RecapKey) -> str:
    parts = (key.scope, key.year, key.month, key.start, key.end, key.user_id)
    return SEPARATOR.join("" if part is None else str(part) for part in parts)


def _media_class(item: MediaItem) -> MediaClass:
    return MediaClass.VIDEO if item.mime.startswith("video/") else MediaClass.IMAGE


class WrappedMediaSource(MediaSource):
    """Folders per recap, holding the files people saved from the share dialog."""

    name = TITLE

    def __init__(self, hass: HomeAssistant) -> None:
        """Bind the source."""
        super().__init__(DOMAIN)
        self.hass = hass

    async def _visible(self) -> list[MediaItem]:
        """Return only what the current viewer may open; nobody behind the call sees nothing."""
        if (entry := loaded_entry(self.hass)) is None:
            return []
        viewer = current_viewer()
        return [
            item
            for item in await entry.runtime_data.jobs.media.async_items()
            if can_view(entry, viewer, item.key)
        ]

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        """Resolve a file the viewer may open to its authenticated URL."""
        item_id = item.identifier.rpartition("/")[2]
        for media in await self._visible():
            if media.id == item_id:
                return PlayMedia(media_url(media), media.mime)
        raise Unresolvable(f"Unknown or unavailable item: {item.identifier}")

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        """List recap folders, or the files inside one."""
        visible = await self._visible()
        folder = item.identifier.partition("/")[0] if item.identifier else ""
        if not folder:
            keys = sorted(
                {media.key for media in visible},
                key=lambda key: (key.scope, -key.year, key.month or 0, key.start or ""),
            )
            return self._folder(
                "",
                TITLE,
                [self._folder(_folder_id(key), await self._title(key), []) for key in keys],
            )
        inside = [media for media in visible if _folder_id(media.key) == folder]
        if not inside:
            raise Unresolvable(f"Unknown or unavailable folder: {folder}")
        return self._folder(
            folder,
            await self._title(inside[0].key),
            [self._file(folder, media) for media in inside],
        )

    async def _title(self, key: RecapKey) -> str:
        viewer = current_viewer()
        owner = None
        if key.user_id and (viewer is None or viewer.id != key.user_id):
            user = await self.hass.auth.async_get_user(key.user_id)
            owner = user.name if user else None
        return recap_title(key, owner)

    def _folder(
        self, identifier: str, title: str, children: list[BrowseMediaSource]
    ) -> BrowseMediaSource:
        return BrowseMediaSource(
            domain=DOMAIN,
            identifier=identifier or None,
            media_class=MediaClass.DIRECTORY,
            media_content_type="",
            title=title,
            can_play=False,
            can_expand=True,
            children=children,
            children_media_class=MediaClass.DIRECTORY if not identifier else MediaClass.IMAGE,
        )

    def _file(self, folder: str, media: MediaItem) -> BrowseMediaSource:
        return BrowseMediaSource(
            domain=DOMAIN,
            identifier=f"{folder}/{media.id}",
            media_class=_media_class(media),
            media_content_type=media.mime,
            title=media.title,
            can_play=True,
            can_expand=False,
            thumbnail=media_url(media) if media.mime.startswith("image/") else None,
        )
