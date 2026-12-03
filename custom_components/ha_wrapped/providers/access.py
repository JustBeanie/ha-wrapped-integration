"""Resolve privacy exclusions before a provider reads entity history."""

from __future__ import annotations

from dataclasses import dataclass, field
from fnmatch import fnmatchcase

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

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
            return True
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
    registry, devices = er.async_get(hass), dr.async_get(hass)
    owners: dict[str, str | None] = {
        state.entity_id: state.attributes.get("user_id")
        for state in hass.states.async_all("person")
    }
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
            owners[entity.entity_id] = owner if isinstance(owner, str) else None
        elif entity.domain == "person":
            owners.setdefault(entity.entity_id, None)
    return SourcePolicy(
        scope,
        user_id,
        excluded_users,
        frozenset(blocked),
        excluded_entities,
        owners,
        frozenset(unreadable),
        frozenset(known_entities),
    )
