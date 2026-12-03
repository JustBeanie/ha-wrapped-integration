"""Config and options flow tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from homeassistant.auth.models import User
from homeassistant.components.recorder import Recorder
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import (
    CONF_ADMINS_VIEW_USERS,
    CONF_EXCLUDED_USERS,
    CONF_HOME_VISIBILITY,
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    DEFAULT_OPTIONS,
    DOMAIN,
)


async def test_user_flow_creates_entry(recorder_mock: Recorder, hass: HomeAssistant) -> None:
    """The flow shows a confirm form, then creates the entry with default options."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "HA Wrapped"
    assert result["data"] == {}
    assert result["options"] == DEFAULT_OPTIONS


async def test_user_flow_recorder_not_ready(recorder_mock: Recorder, hass: HomeAssistant) -> None:
    """The flow aborts while the recorder is still starting."""
    instance = MagicMock()
    instance.async_db_ready = hass.loop.create_future()
    with patch("custom_components.ha_wrapped.config_flow.get_instance", return_value=instance):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "recorder_not_ready"


async def test_single_instance(
    recorder_mock: Recorder, hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Only one entry is allowed."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
) -> None:
    """Options are saved and apply at once; unknown users are dropped from the defaults."""
    entry = setup_integration
    hass.config_entries.async_update_entry(
        entry, options={**DEFAULT_OPTIONS, CONF_EXCLUDED_USERS: ["gone-user"]}
    )
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    excluded_default = next(
        key.default() for key in result["data_schema"].schema if key == CONF_EXCLUDED_USERS
    )
    assert excluded_default == []

    new = {
        **DEFAULT_OPTIONS,
        CONF_HOME_VISIBILITY: "everyone",
        CONF_ADMINS_VIEW_USERS: True,
        CONF_EXCLUDED_USERS: [hass_read_only_user.id],
    }
    result = await hass.config_entries.options.async_configure(result["flow_id"], new)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == new
    settings = entry.runtime_data.settings
    assert settings.home_visible_to_everyone
    assert settings.admins_can_view_user_wrapped
    assert settings.excluded_users == {hass_read_only_user.id}


async def test_temperature_options_reject_overlap_and_preserve_submitted_choices(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    entry = setup_integration
    result = await hass.config_entries.options.async_init(entry.entry_id)
    choices = {
        **DEFAULT_OPTIONS,
        CONF_INDOOR_TEMPERATURES: ["sensor.kitchen"],
        CONF_OUTDOOR_TEMPERATURES: ["sensor.kitchen", "sensor.patio"],
    }
    invalid = await hass.config_entries.options.async_configure(result["flow_id"], choices)
    assert invalid["type"] is FlowResultType.FORM
    assert invalid["errors"] == {CONF_OUTDOOR_TEMPERATURES: "temperature_overlap"}
    indoor_default = next(
        key.default() for key in invalid["data_schema"].schema if key == CONF_INDOOR_TEMPERATURES
    )
    assert indoor_default == ["sensor.kitchen"]
    fixed = {**choices, CONF_OUTDOOR_TEMPERATURES: ["sensor.patio"]}
    saved = await hass.config_entries.options.async_configure(result["flow_id"], fixed)
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.runtime_data.settings.indoor_temperatures == ("sensor.kitchen",)
    assert entry.runtime_data.settings.outdoor_temperatures == ("sensor.patio",)
