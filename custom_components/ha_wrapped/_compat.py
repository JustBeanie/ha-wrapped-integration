"""Compatibility with the range of Home Assistant versions we support.

Home Assistant 2026.10 replaced voluptuous with probatio, an API-compatible
fork. Schemas handed to Home Assistant must be built with the library it
uses, so import whichever is installed. Newer Core versions also associate a
device with one config entry; older versions expose a collection of entries.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from homeassistant.helpers import device_registry as dr

if TYPE_CHECKING:
    from homeassistant.helpers.device_registry import AnyDeviceEntry as _SupportedDeviceEntry
else:
    _SupportedDeviceEntry = getattr(dr, "AnyDeviceEntry", dr.DeviceEntry)

try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.10
    import voluptuous as vol  # type: ignore[no-redef,unused-ignore]

__all__ = ["device_config_entry_ids", "vol"]


def device_config_entry_ids(device: _SupportedDeviceEntry) -> frozenset[str]:
    """Preserve canonical, child and restored composite ownership across Core versions."""
    # Restored pre-migration composites still legitimately represent several entries.
    if getattr(device, "is_composite_device", False):
        return frozenset(cast(dr.DeviceEntry, device).config_entries)
    if hasattr(device, "config_entry_id"):
        entry_id = device.config_entry_id
        return frozenset({entry_id}) if entry_id is not None else frozenset()
    return frozenset(cast(dr.DeviceEntry, device).config_entries)
