"""Registry, energy, user and system sources; optional inputs stay optional."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.backup import async_get_manager as async_get_backup_manager
from homeassistant.components.energy.data import async_get_manager as async_get_energy_manager
from homeassistant.config_entries import SOURCE_IGNORE
from homeassistant.const import __version__
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.loader import Integration, async_get_integrations
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import Capability, PeriodContext
from custom_components.ha_wrapped.permissions import PermissionDeniedError

from .access import SourcePolicy

PLACEHOLDER_YEAR = 1970


def _require_home(ctx: PeriodContext) -> None:
    if ctx.scope != "home":
        raise PermissionDeniedError("other_user")


class RegistryProvider:
    """S5: creation dates from devices and config entries, excluding placeholders."""

    id = "S5"

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy | None = None,
        *,
        indoor_temperatures: tuple[str, ...] = (),
        outdoor_temperatures: tuple[str, ...] = (),
    ) -> None:
        """Bind the provider."""
        self.hass = hass
        self.policy = policy or SourcePolicy()
        self.indoor, self.outdoor = set(indoor_temperatures), set(outdoor_temperatures)

    async def collect(self, ctx: PeriodContext) -> None:
        """Read the in-memory registries, never entity creation churn."""
        _require_home(ctx)
        devices = dr.async_get(self.hass).devices
        entries = devices.values() if isinstance(devices, Mapping) else devices
        ctx.inputs.devices = tuple(
            item.created_at
            for item in entries
            if item.created_at.year > PLACEHOLDER_YEAR
            and item.id not in self.policy.blocked_devices
        )
        config_entries = [
            item
            for item in self.hass.config_entries.async_entries()
            if item.domain != "ha_wrapped"
            and item.source != SOURCE_IGNORE
            and item.created_at.year > PLACEHOLDER_YEAR
            and item.entry_id not in self.policy.blocked_entries
        ]
        loaded = await async_get_integrations(self.hass, {item.domain for item in config_entries})
        # Helpers (template sensors, groups, min/max…) are config entries too, but nobody
        # thinks of a template sensor as "an integration added": a real home had 143.
        ctx.inputs.integrations = tuple(
            item.created_at
            for item in config_entries
            if not (
                isinstance(found := loaded.get(item.domain), Integration)
                and found.integration_type == "helper"
            )
        )
        areas = ar.async_get(self.hass).areas.values()
        ctx.inputs.areas = tuple(
            item.created_at
            for item in areas
            if item.created_at.year > PLACEHOLDER_YEAR and item.id not in self.policy.excluded_areas
        )
        ctx.inputs.area_temperatures = {
            item.temperature_entity_id: item.name
            for item in areas
            if item.temperature_entity_id
            and item.id not in self.policy.excluded_areas
            and self.policy.allows(item.temperature_entity_id)
        }
        ctx.inputs.capabilities.add(Capability.REGISTRIES)
        self._temperature_sources(ctx)

    def _temperature_sources(self, ctx: PeriodContext) -> None:
        overlap = self.indoor & self.outdoor
        if overlap:
            ctx.inputs.unavailable["S5.temperature"] = (
                "Conflicting indoor/outdoor selections are omitted."
            )
        registry, devices, areas = (
            er.async_get(self.hass),
            dr.async_get(self.hass),
            ar.async_get(self.hass),
        )
        for place, ids in (("indoor", self.indoor), ("outdoor", self.outdoor)):
            for sid in sorted(ids - overlap):
                if not self.policy.allows(sid):
                    continue
                ctx.inputs.temperature_places[sid] = place
                entity = registry.async_get(sid)
                device = (
                    devices.async_get(entity.device_id) if entity and entity.device_id else None
                )
                area_id = (entity.area_id if entity else None) or (
                    device.area_id if device else None
                )
                area = areas.async_get_area(area_id) if area_id else None
                if area:
                    ctx.inputs.rooms[sid] = area.name


class EnergyProvider:
    """S6: identify meters using the user's energy preferences, without guessing."""

    id = "S6"

    def __init__(self, hass: HomeAssistant, policy: SourcePolicy | None = None) -> None:
        """Bind the provider."""
        self.hass = hass
        self.policy = policy or SourcePolicy()

    async def collect(self, ctx: PeriodContext) -> None:
        """No setup means no household energy claims; individual meters still work."""
        _require_home(ctx)
        if "energy" not in self.hass.config.components:
            ctx.inputs.unavailable[self.id] = "Energy dashboard is not configured."
            return
        manager = await async_get_energy_manager(self.hass)
        if not (prefs := manager.data):
            ctx.inputs.unavailable[self.id] = "Energy preferences are empty."
            return
        groups: dict[str, list[str]] = {
            "import": [],
            "export": [],
            "solar": [],
            "device": [],
            "battery": [],
            "battery_charge": [],
            "battery_discharge": [],
            "gas": [],
            "water": [],
        }
        for typed_source in prefs["energy_sources"]:
            # HA 2026.10 migrated grid flow lists to one import/export pair per source.
            source: dict[str, Any] = dict(typed_source)
            if source["type"] == "grid":
                groups["import"].extend(
                    flow["stat_energy_from"] for flow in source.get("flow_from", [])
                )
                groups["export"].extend(
                    flow["stat_energy_to"] for flow in source.get("flow_to", [])
                )
                if imported := source.get("stat_energy_from"):
                    groups["import"].append(imported)
                if exported := source.get("stat_energy_to"):
                    groups["export"].append(exported)
            elif source["type"] == "solar":
                groups["solar"].append(source["stat_energy_from"])
            elif source["type"] == "battery":
                groups["battery"].append(source["stat_energy_from"])
                groups["battery_discharge"].append(source["stat_energy_from"])
                if charged := source.get("stat_energy_to"):
                    groups["battery_charge"].append(charged)
            elif source["type"] in {"gas", "water"} and (
                consumed := source.get("stat_energy_from")
            ):
                groups[source["type"]].append(consumed)
        groups["device"].extend(item["stat_consumption"] for item in prefs["device_consumption"])
        parents: dict[str, str] = {}
        for typed_item in prefs["device_consumption"]:
            device: dict[str, Any] = dict(typed_item)
            if parent := device.get("included_in_stat"):
                parents[device["stat_consumption"]] = parent
        ctx.inputs.energy_parents = parents
        ctx.inputs.incomplete_energy = {
            key for key, ids in groups.items() if any(not self.policy.allows(sid) for sid in ids)
        }
        ctx.inputs.energy = {
            key: () if key in ctx.inputs.incomplete_energy else tuple(sorted(set(ids)))
            for key, ids in groups.items()
        }
        ctx.inputs.capabilities.add(Capability.ENERGY)


class UserProvider:
    """S7: capability probe only; home facts never contain user identities."""

    id = "S7"

    def __init__(self, hass: HomeAssistant, policy: SourcePolicy | None = None) -> None:
        """Bind the provider."""
        self.hass = hass
        self.policy = policy or SourcePolicy()

    async def collect(self, ctx: PeriodContext) -> None:
        """Count eligible users without persisting IDs or names."""
        _require_home(ctx)
        users = await self.hass.auth.async_get_users()
        ctx.inputs.user_count = sum(
            not user.system_generated
            and user.is_active
            and user.id not in self.policy.excluded_users
            for user in users
        )
        ctx.inputs.capabilities.add(Capability.USERS)


class SystemProvider:
    """S8: system metadata and the retained backup inventory where available."""

    id = "S8"

    def __init__(self, hass: HomeAssistant) -> None:
        """Bind the provider."""
        self.hass = hass

    async def collect(self, ctx: PeriodContext) -> None:
        """Read backup dates only; absence never prevents a statistics recap."""
        _require_home(ctx)
        ctx.inputs.core_version = __version__
        ctx.inputs.capabilities.add(Capability.SYSTEM)
        if "backup" not in self.hass.config.components:
            ctx.inputs.unavailable[self.id] = "Backup inventory is unavailable."
            return
        backups, errors = await async_get_backup_manager(self.hass).async_get_backups()
        if errors:
            ctx.inputs.unavailable[self.id] = "Some backup agents could not be read."
        dates = [
            dt_util.as_utc(date)
            for backup in backups.values()
            if (date := dt_util.parse_datetime(backup.date)) is not None
        ]
        ctx.inputs.backups = tuple(sorted(dates))
        ctx.inputs.capabilities.add(Capability.BACKUPS)
