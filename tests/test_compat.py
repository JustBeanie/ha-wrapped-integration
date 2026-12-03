"""Device ownership remains intact across the supported HA registry APIs."""

from types import SimpleNamespace

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped._compat import device_config_entry_ids


@pytest.mark.parametrize(
    ("device", "expected"),
    [
        (SimpleNamespace(config_entry_id="owner"), {"owner"}),
        (SimpleNamespace(config_entry_id=None, config_entries={"stale"}), set()),
        (SimpleNamespace(config_entries={"first", "second"}), {"first", "second"}),
        (
            SimpleNamespace(
                is_composite_device=True,
                config_entry_id="first",
                config_entries={"first", "second"},
            ),
            {"first", "second"},
        ),
    ],
)
def test_current_and_legacy_device_ownership(device, expected) -> None:
    assert device_config_entry_ids(device) == expected


@pytest.mark.parametrize("child", [False, True])
async def test_native_service_device_ownership(
    hass: HomeAssistant, setup_integration: MockConfigEntry, child: bool
) -> None:
    entity = er.async_get(hass).async_get("sensor.ha_wrapped_status")
    assert entity is not None
    assert entity.device_id is not None
    device = dr.async_get(hass).async_get(entity.device_id)
    assert device is not None
    if child:
        child_type = getattr(dr, "ChildDeviceEntry", None)
        if child_type is None:
            pytest.skip("Child devices are unavailable on the minimum HA version")
        device = child_type(config_entry_id=setup_integration.entry_id, parent_device_id=device.id)
    assert device_config_entry_ids(device) == {setup_integration.entry_id}
