"""Images and videos people chose to save to the Media panel, filed under their recap.

Nothing is rendered on the server: the browser draws the image exactly as the share preview
shows it (names hidden unless the person ticked Show names) and uploads only that file. Every
read checks the recap's own permissions again, so a saved item is never visible to anyone who
couldn't open the recap itself.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import shutil
from typing import Any
from uuid import uuid4

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .models import RecapKey
from .storage_helpers import VerifiedStore

MiB = 1024 * 1024
# mime type -> (signature, offset, extension, size cap). HA's HTTP server accepts 16 MiB.
MEDIA_TYPES: dict[str, tuple[bytes, int, str, int]] = {
    "image/png": (b"\x89PNG\r\n\x1a\n", 0, ".png", 8 * MiB),
    "video/webm": (b"\x1aE\xdf\xa3", 0, ".webm", 15 * MiB),
    "video/mp4": (b"ftyp", 4, ".mp4", 15 * MiB),
}
MAX_PER_RECAP = 30
MAX_TITLE = 120


class MediaRejectedError(ValueError):
    """The upload is not a supported, well-formed file within the limits."""

    def __init__(self, reason: str) -> None:
        """Keep a stable reason for the HTTP response."""
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class MediaItem:
    """One saved file. The index never holds the bytes."""

    id: str
    key: RecapKey
    title: str
    mime: str
    created: datetime
    names: bool
    size: int

    @property
    def filename(self) -> str:
        """Return the file name on disk; ids are generated here, never taken from callers."""
        return self.id + MEDIA_TYPES[self.mime][2]

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dict."""
        return {
            "id": self.id,
            **self.key.as_dict(),
            "title": self.title,
            "mime": self.mime,
            "created": self.created.isoformat(),
            "names": self.names,
            "size": self.size,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> MediaItem | None:
        """Restore an index entry; anything malformed is dropped rather than trusted."""
        try:
            created = dt_util.parse_datetime(raw["created"])
            if created is None or raw["mime"] not in MEDIA_TYPES or not raw["id"].isalnum():
                return None
            return cls(
                raw["id"],
                RecapKey(
                    raw["scope"],
                    int(raw["year"]),
                    raw.get("user_id"),
                    raw.get("month"),
                    raw.get("start"),
                    raw.get("end"),
                ),
                str(raw["title"])[:MAX_TITLE],
                raw["mime"],
                created,
                bool(raw["names"]),
                int(raw["size"]),
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            return None


def check_media(mime: str, data: bytes) -> None:
    """Accept only the declared type, proven by its signature, within its size cap."""
    if mime not in MEDIA_TYPES:
        raise MediaRejectedError("unsupported_type")
    signature, offset, _, cap = MEDIA_TYPES[mime]
    if len(data) > cap:
        raise MediaRejectedError("too_large")
    if data[offset : offset + len(signature)] != signature:
        raise MediaRejectedError("not_that_type")


class MediaLibrary:
    """The per-entry index plus a private folder under .storage (never /local or www)."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Bind storage to one config entry."""
        self.hass = hass
        self._store: VerifiedStore[list[dict[str, Any]]] = VerifiedStore(
            hass, 1, f"{DOMAIN}/{entry_id}/media"
        )
        self.folder = Path(hass.config.path(".storage", DOMAIN, entry_id, "media_files"))
        self._items: list[MediaItem] | None = None
        self._lock = asyncio.Lock()

    async def _load(self) -> list[MediaItem]:
        if self._items is None:
            raw = await self._store.async_load() or []
            self._items = [item for entry in raw if (item := MediaItem.from_dict(entry))]
        return self._items

    async def async_items(self) -> list[MediaItem]:
        """Return every saved item, newest first."""
        async with self._lock:
            return sorted(await self._load(), key=lambda item: item.created, reverse=True)

    async def async_get(self, item_id: str) -> MediaItem | None:
        """Return one item by id."""
        async with self._lock:
            return next((item for item in await self._load() if item.id == item_id), None)

    def path(self, item: MediaItem) -> Path:
        """Return where the item's bytes live."""
        return self.folder / item.filename

    async def async_add(
        self, key: RecapKey, title: str, mime: str, data: bytes, *, names: bool
    ) -> MediaItem:
        """Write the file, then commit the index; the oldest beyond the cap are removed."""
        check_media(mime, data)
        item = MediaItem(
            uuid4().hex,
            key,
            title.strip()[:MAX_TITLE] or "HA Wrapped",
            mime,
            dt_util.utcnow(),
            names,
            len(data),
        )
        async with self._lock:
            items = await self._load()
            await self.hass.async_add_executor_job(self._write, item, data)
            same = sorted(
                (other for other in items if other.key == key), key=lambda other: other.created
            )
            dropped = same[: max(0, len(same) + 1 - MAX_PER_RECAP)]
            kept = [other for other in items if other not in dropped] + [item]
            try:
                await self._store.async_save([other.as_dict() for other in kept])
            except OSError:
                await self.hass.async_add_executor_job(self._delete, [item])
                raise
            self._items = kept
            await self.hass.async_add_executor_job(self._delete, dropped)
        return item

    async def async_purge(self, *, user_id: str | None = None) -> None:
        """Erase a user's personal items, or (no user) every item and the folder."""
        async with self._lock:
            items = await self._load()
            gone = [item for item in items if user_id is None or item.key.user_id == user_id]
            if not gone:
                return
            kept = [item for item in items if item not in gone]
            await self._store.async_save([item.as_dict() for item in kept])
            self._items = kept
            await self.hass.async_add_executor_job(self._delete, gone)

    async def async_remove(self) -> None:
        """Remove the index and the folder when the integration is deleted."""
        async with self._lock:
            await self._store.async_remove()
            self._items = []
            await self.hass.async_add_executor_job(
                lambda: shutil.rmtree(self.folder, ignore_errors=True)
            )

    def _write(self, item: MediaItem, data: bytes) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        partial = self.path(item).with_suffix(".partial")
        partial.write_bytes(data)
        partial.replace(self.path(item))

    def _delete(self, items: list[MediaItem]) -> None:
        for item in items:
            self.path(item).unlink(missing_ok=True)
