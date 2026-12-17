"""Sparse yearly live observations, with a recoverable Core-version baseline commit."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .providers.access import SourcePolicy
from .storage_helpers import VerifiedStore as Store

MAX_YEAR_EVENTS = 2048


def allows_snapshot(snapshot: dict[str, Any], policy: SourcePolicy) -> bool:
    """Apply current exclusions to retained source identifiers, including deleted devices."""
    owners = set(snapshot["owners"])
    return (
        snapshot["bounded"]
        and not snapshot["unresolved"]
        and snapshot["device"] not in policy.blocked_devices
        and not set(snapshot["areas"]).intersection(policy.excluded_areas)
        and not set(snapshot["entries"]).intersection(policy.blocked_entries)
        and not owners.intersection(policy.excluded_users)
        and (policy.eligible_users is None or owners <= policy.eligible_users)
        and all(policy.allows(entity_id) for entity_id in snapshot["entities"])
    )


def _is_event_list(value: object) -> bool:
    return isinstance(value, list) and all(
        isinstance(item, dict) and isinstance(item.get("id"), str) for item in value
    )


def _checked_root(root: object) -> dict[str, Any] | None:
    """Reject a corrupt index instead of letting a KeyError or TypeError escape setup."""
    if root is None:
        return None
    pending = root.get("pending") if isinstance(root, dict) else None
    if (
        not isinstance(root, dict)
        or not isinstance(root.get("started"), str)
        or not isinstance(root.get("version"), str)
        or not isinstance(root.get("years"), list)
        or not all(type(year) is int for year in root["years"])
        or "pending" not in root
        or not (
            pending is None
            or (
                isinstance(pending, dict)
                and all(isinstance(pending.get(key), str) for key in ("id", "when", "from", "to"))
            )
        )
    ):
        raise ValueError("Corrupt live observation index")
    return root


def _checked_year(data: object) -> dict[str, Any] | None:
    """Reject a corrupt year file; its events can't be appended to or read safely."""
    if data is None:
        return None
    if (
        not isinstance(data, dict)
        or not _is_event_list(data.get("versions"))
        or not _is_event_list(data.get("removals"))
        or not isinstance(data.get("limited"), bool)
    ):
        raise ValueError("Corrupt live observation year file")
    return data


class ObservationStorage:
    """Load only requested years; never infer past changes from a present-day registry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Keep the year index and one pending baseline transition in a small root file."""
        self.hass, self.entry_id = hass, entry_id
        self._lock = asyncio.Lock()
        self._index: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}/{entry_id}/observations/index"
        )

    def _year(self, year: int) -> Store[dict[str, Any]]:
        return Store(self.hass, 1, f"{DOMAIN}/{self.entry_id}/observations/{year}")

    async def _load_root(self) -> dict[str, Any] | None:
        return _checked_root(await self._index.async_load())

    async def _load_year(self, store: Store[dict[str, Any]]) -> dict[str, Any] | None:
        return _checked_year(await store.async_load())

    async def start(self, version: str, now: datetime) -> None:
        """Establish a baseline, or durably record an observed version transition once."""
        async with self._lock:
            root = await self._load_root()
            if root is None:
                await self._index.async_save(
                    {"started": now.isoformat(), "version": version, "years": [], "pending": None}
                )
                return
            await self._flush_version(root)
            if root["version"] != version:
                pending = {"when": now.isoformat(), "from": root["version"], "to": version}
                pending["id"] = f"{pending['when']}:{pending['from']}:{version}"
                root = {
                    **root,
                    "version": version,
                    "years": sorted(set(root["years"]) | {now.year}),
                    "pending": pending,
                }
                # Write-ahead baseline: recovery replays this exact transition, not a new date.
                await self._index.async_save(root)
                await self._flush_version(root)

    async def _flush_version(self, root: dict[str, Any]) -> None:
        pending = root["pending"]
        if pending is None:
            return
        year = datetime.fromisoformat(pending["when"]).year
        data = await self._load_year(self._year(year)) or {
            "versions": [],
            "removals": [],
            "limited": False,
        }
        if not any(item["id"] == pending["id"] for item in data["versions"]):
            self._append(data, "versions", pending)
        await self._year(year).async_save(data)
        await self._index.async_save({**root, "pending": None})
        root["pending"] = None

    @staticmethod
    def _append(data: dict[str, Any], kind: str, item: dict[str, Any]) -> None:
        if len(data["versions"]) + len(data["removals"]) < MAX_YEAR_EVENTS:
            data[kind].append(item)
        else:
            data["limited"] = True

    async def record_removal(self, when: datetime, snapshot: dict[str, Any]) -> None:
        """Persist an observed removal; discover the year before committing its data."""
        async with self._lock:
            root = await self._load_root()
            if root is None:
                return
            if when.year not in root["years"]:
                root = {**root, "years": sorted([*root["years"], when.year])}
                await self._index.async_save(root)
            store = self._year(when.year)
            data = await self._load_year(store) or {
                "versions": [],
                "removals": [],
                "limited": False,
            }
            identity = f"{when.isoformat()}:{snapshot['device']}"
            if not any(item["id"] == identity for item in data["removals"]):
                self._append(
                    data, "removals", {"id": identity, "when": when.isoformat(), "source": snapshot}
                )
            await store.async_save(data)

    async def read(self, start: datetime, end: datetime) -> tuple[str | None, list[dict[str, Any]]]:
        """Stream only years intersecting the half-open UTC request, including local-year edges."""
        async with self._lock:
            root = await self._index.async_load()
            if root is None:
                return None, []
            result = []
            for year in root["years"]:
                if start.year <= year <= end.year:
                    data = await self._year(year).async_load()
                    if data is not None:
                        result.append(data)
            return root["started"], result

    async def purge_user(self, user_id: str) -> None:
        """Delete observed removals containing an opted-out person's ownership metadata."""
        async with self._lock:
            root = await self._index.async_load() or {"years": []}
            for year in root["years"]:
                store = self._year(year)
                data = await store.async_load()
                if data is not None:
                    kept = [
                        item for item in data["removals"] if user_id not in item["source"]["owners"]
                    ]
                    if len(kept) != len(data["removals"]):
                        await store.async_save({**data, "removals": kept})

    async def remove(self) -> None:
        """Delete only this entry's indexed yearly observations and baseline."""
        async with self._lock:
            root = await self._index.async_load() or {"years": []}
            for year in root["years"]:
                await self._year(year).async_remove()
            await self._index.async_remove()
