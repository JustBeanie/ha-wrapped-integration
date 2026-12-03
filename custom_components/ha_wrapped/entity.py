"""Shared push-based entities on the HA Wrapped service device."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, TITLE
from .models import WrappedConfigEntry


class WrappedEntity(Entity):
    """Common identity for the integration's three native entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: WrappedConfigEntry, key: str) -> None:
        """Keep the loaded runtime and a stable registry identity."""
        self.jobs = entry.runtime_data.jobs
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=TITLE,
            entry_type=DeviceEntryType.SERVICE,
        )
