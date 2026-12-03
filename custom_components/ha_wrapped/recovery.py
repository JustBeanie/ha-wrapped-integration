"""One durable generation request; never a queue, trace or copy of source history."""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
import re
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .storage_helpers import VerifiedStore


@dataclass(frozen=True, slots=True)
class PendingGeneration:
    """Describe an authorized request whose target recap version is not yet committed."""

    request_id: str
    key: dict[str, Any]
    actor_id: str | None
    privacy_token: str
    source_token: str
    version: int

    @classmethod
    def decode(cls, raw: Any) -> PendingGeneration:
        """Reject malformed metadata before resolving targets or scheduling work."""
        fields = {"request_id", "key", "actor_id", "privacy_token", "source_token", "version"}
        if not isinstance(raw, dict) or set(raw) != fields:
            raise ValueError("Invalid generation recovery record")
        if not (
            isinstance(raw["request_id"], str)
            and re.fullmatch(r"[a-f0-9]{32}", raw["request_id"])
            and all(
                isinstance(raw[field], str) and re.fullmatch(r"[a-f0-9]{64}", raw[field])
                for field in ("privacy_token", "source_token")
            )
            and type(raw["version"]) is int
            and raw["version"] > 0
            and (raw["actor_id"] is None or isinstance(raw["actor_id"], str))
        ):
            raise ValueError("Invalid generation recovery identity")
        key = raw["key"]
        if not (
            isinstance(key, dict)
            and {"scope", "year", "user_id"} <= key.keys()
            and key.keys() <= {"scope", "year", "user_id", "month", "start", "end"}
            and isinstance(key["scope"], str)
            and key["scope"] in {"home", "user"}
            and type(key["year"]) is int
            and (key["user_id"] is None or isinstance(key["user_id"], str))
            and ("month" not in key or type(key["month"]) is int)
            and all(field not in key or isinstance(key[field], str) for field in ("start", "end"))
        ):
            raise ValueError("Invalid generation recovery period")
        return cls(**raw)


class RecoveryStorage:
    """Serialize request replacement and conditional clearing in one entry-owned file."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Create a small verified Store, without retaining names or source attributes."""
        self.store: VerifiedStore[dict[str, Any]] = VerifiedStore(
            hass, 1, f"{DOMAIN}/{entry_id}/generation"
        )
        self.lock = asyncio.Lock()

    async def load(self) -> PendingGeneration | None:
        """Load one pending request; an empty durable record means there is no work."""
        async with self.lock:
            raw = await self.store.async_load()
            return PendingGeneration.decode(raw) if raw else None

    async def save(self, request: PendingGeneration) -> None:
        """Persist recovery intent before starting source computation."""
        async with self.lock:
            await self.store.async_save(asdict(request))

    async def clear(self, request_id: str | None = None) -> None:
        """Commit an empty record without letting a stale stop erase a newer request."""
        async with self.lock:
            raw = await self.store.async_load()
            if raw and (
                request_id is None
                or (isinstance(raw, dict) and raw.get("request_id") == request_id)
            ):
                await self.store.async_save({})

    async def remove(self) -> None:
        """Delete this entry's recovery metadata when the integration is removed."""
        async with self.lock:
            await self.store.async_remove()
