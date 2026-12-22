"""Resolve privacy exclusions before a provider reads entity history."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.ha_wrapped._compat import device_config_entry_ids
from custom_components.ha_wrapped.permissions import PermissionDeniedError, eligible_user


@dataclass(frozen=True, slots=True)
class SourcePolicy:
    """A generation's permitted entities, with no location or phone attributes."""

    scope: str = "home"
    user_id: str | None = None
    excluded_users: frozenset[str] = frozenset()
    blocked: frozenset[str] = frozenset()
    patterns: tuple[str, ...] = ()
    owners: dict[str, str | None] = field(default_factory=dict)
    unreadable: frozenset[str] = frozenset()
    known_entities: frozenset[str] | None = None
    blocked_devices: frozenset[str] = frozenset()
    blocked_entries: frozenset[str] = frozenset()
    excluded_areas: frozenset[str] = frozenset()
    explicit_exclusions: frozenset[str] | None = None
    eligible_users: frozenset[str] | None = None
    # Owner per person and per phone. Phones add and drop sensors all the time, so consent
    # checks compare these pairs, not `owners`, which has one item per phone entity.
    ownership: frozenset[tuple[str, str]] = frozenset()

    @property
    def has_user_exclusions(self) -> bool:
        """Only explicit consent exclusions require suppressing unidentified sources."""
        return bool(
            self.excluded_users if self.explicit_exclusions is None else self.explicit_exclusions
        )

    def allows(self, entity_id: str) -> bool:
        """Fail closed for private entities with unknown or excluded ownership."""
        if self.scope == "user" and not self.user_id:
            return False
        if (
            self.scope == "user"
            and self.known_entities is not None
            and entity_id not in self.known_entities
        ):
            return False
        if entity_id in self.blocked or entity_id in self.unreadable:
            return False
        if any(fnmatchcase(entity_id, pattern) for pattern in self.patterns):
            return False
        if entity_id not in self.owners:
            return not (self.known_entities is not None and entity_id.startswith("person."))
        owner = self.owners[entity_id]
        return (
            bool(owner)
            and owner not in self.excluded_users
            and (self.scope == "home" or owner == self.user_id)
        )

    def permits_cause(self, user_id: str | None) -> bool:
        """Exclude opted-out actors, and isolate personal actions at the source."""
        if user_id in self.excluded_users:
            return False
        return self.scope == "home" or (bool(self.user_id) and user_id == self.user_id)


async def async_source_policy(
    hass: HomeAssistant,
    scope: str,
    user_id: str | None,
    *,
    excluded_users: frozenset[str] = frozenset(),
    excluded_entities: tuple[str, ...] = (),
    excluded_areas: frozenset[str] = frozenset(),
) -> SourcePolicy:
    """Map person and mobile_app ownership, respecting HA's entity permissions."""
    user = await hass.auth.async_get_user(user_id) if user_id else None
    if scope == "user" and (user is None or not eligible_user(user) or user_id in excluded_users):
        raise PermissionDeniedError("user_excluded")
    explicit_exclusions = excluded_users
    users = await hass.auth.async_get_users()
    eligible_ids = {item.id for item in users if eligible_user(item)}
    excluded_users = excluded_users | frozenset(
        item.id for item in users if not eligible_user(item)
    )
    registry, devices = er.async_get(hass), dr.async_get(hass)
    owners: dict[str, str | None] = {
        state.entity_id: owner
        if isinstance(owner := state.attributes.get("user_id"), str) and owner in eligible_ids
        else None
        for state in hass.states.async_all("person")
    }
    ownership = {(entity_id, owner or "") for entity_id, owner in owners.items()}
    ownership.update(
        (entry.entry_id, owner if owner in eligible_ids else "")
        for entry in hass.config_entries.async_entries("mobile_app")
        if isinstance(owner := entry.data.get("user_id", ""), str)
    )
    blocked, unreadable = set(), set()
    known_entities = set(registry.entities) | set(hass.states.async_entity_ids())
    if user:
        unreadable = {
            entity_id
            for entity_id in known_entities
            if not user.permissions.check_entity(entity_id, POLICY_READ)
        }
    for entity in registry.entities.values():
        device = devices.async_get(entity.device_id) if entity.device_id else None
        if (entity.area_id or (device.area_id if device else None)) in excluded_areas:
            blocked.add(entity.entity_id)
        if entity.platform == "mobile_app":
            entry = (
                hass.config_entries.async_get_entry(entity.config_entry_id)
                if entity.config_entry_id
                else None
            )
            owner = entry.data.get("user_id") if entry else None
            owners[entity.entity_id] = (
                owner if isinstance(owner, str) and owner in eligible_ids else None
            )
        elif entity.domain == "person":
            owners.setdefault(entity.entity_id, None)
    policy = SourcePolicy(
        scope,
        user_id,
        excluded_users,
        frozenset(blocked),
        excluded_entities,
        owners,
        frozenset(unreadable),
        frozenset(known_entities),
        explicit_exclusions=explicit_exclusions,
    )
    hidden = {entity_id for entity_id in known_entities if not policy.allows(entity_id)}
    device_items = (
        devices.devices.values() if isinstance(devices.devices, Mapping) else devices.devices
    )
    blocked_devices = {device.id for device in device_items if device.area_id in excluded_areas}
    blocked_entries = set()
    for entry in hass.config_entries.async_entries("mobile_app"):
        owner = entry.data.get("user_id")
        if not isinstance(owner, str) or owner not in eligible_ids or owner in excluded_users:
            blocked_entries.add(entry.entry_id)
    device_items = (
        devices.devices.values() if isinstance(devices.devices, Mapping) else devices.devices
    )
    blocked_devices.update(
        device.id
        for device in device_items
        if device_config_entry_ids(device).intersection(blocked_entries)
    )
    for entity in registry.entities.values():
        if entity.entity_id in hidden:
            if entity.device_id:
                blocked_devices.add(entity.device_id)
            if entity.config_entry_id:
                blocked_entries.add(entity.config_entry_id)
    return replace(
        policy,
        blocked_devices=frozenset(blocked_devices),
        blocked_entries=frozenset(blocked_entries),
        excluded_areas=excluded_areas,
        eligible_users=frozenset(eligible_ids),
        ownership=frozenset(ownership),
    )
