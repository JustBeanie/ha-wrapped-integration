"""Setup, unload and repair tests."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, DATA_PANELS
from homeassistant.components.recorder import Recorder
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import DOMAIN, ISSUE_UNSUPPORTED_SCHEMA, PANEL_URL_PATH


def _extra_urls(hass: HomeAssistant) -> set[str]:
    return set(hass.data[DATA_EXTRA_MODULE_URL].urls)


async def test_setup_and_unload(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    """Setup adds the panel and card loader; unload removes both."""
    entry = setup_integration
    assert entry.state is ConfigEntryState.LOADED
    url = entry.runtime_data.bundle_url
    assert url.startswith("/ha_wrapped_static/ha-wrapped.js?v=")
    panel = hass.data[DATA_PANELS][PANEL_URL_PATH]
    assert panel.config["_panel_custom"]["module_url"] == url
    assert url in _extra_urls(hass)
    assert entry.runtime_data.schema_supported
    assert entry.runtime_data.dialect == "sqlite"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert PANEL_URL_PATH not in hass.data[DATA_PANELS]
    assert url not in _extra_urls(hass)

    # A second setup in the same run reuses the static path.
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED


async def test_failed_setup_removes_panel_and_card_loader(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """A step failing after frontend registration leaves no panel or card loader behind."""
    config_entry.add_to_hass(hass)
    with patch.object(
        hass.config_entries, "async_forward_entry_setups", side_effect=RuntimeError("boom")
    ):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert PANEL_URL_PATH not in hass.data[DATA_PANELS]
    assert not any(url.startswith("/ha_wrapped_static/") for url in _extra_urls(hass))


async def test_setup_retries_until_recorder_ready(
    recorder_mock: Recorder, hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Setup raises ConfigEntryNotReady while the recorder isn't ready."""
    config_entry.add_to_hass(hass)
    pending = hass.loop.create_future()
    with patch.object(recorder_mock, "async_db_ready", pending):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unsupported_schema_raises_repair(
    recorder_mock: Recorder,
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    issue_registry: ir.IssueRegistry,
) -> None:
    """An untested schema still loads, turns detailed counting off and raises a repair."""
    config_entry.add_to_hass(hass)
    with patch.object(recorder_mock, "schema_version", 999):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED
    assert not config_entry.runtime_data.schema_supported
    issue = issue_registry.async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_SCHEMA)
    assert issue is not None
    assert issue.translation_placeholders == {"version": "999", "supported": "53"}

    # Back on a supported schema, the repair goes away on the next load.
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_SCHEMA) is None


async def test_remove_entry_clears_repair(
    hass: HomeAssistant, setup_integration: MockConfigEntry, issue_registry: ir.IssueRegistry
) -> None:
    """Removing the integration removes its repair issue."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_UNSUPPORTED_SCHEMA,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_UNSUPPORTED_SCHEMA,
    )
    await hass.config_entries.async_remove(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_UNSUPPORTED_SCHEMA) is None
