"""Setup, unload and repair tests."""

from __future__ import annotations

import ast
import inspect
import re
from unittest.mock import patch

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, DATA_PANELS
from homeassistant.components.recorder import Recorder
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components import ha_wrapped as integration
from custom_components.ha_wrapped import panel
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


async def test_bundle_chunks_are_served(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_client: ClientSessionGenerator
) -> None:
    """Every chunk the bundle imports, eagerly or on first use, is served next to it."""
    client = await hass_client()
    base = "/ha_wrapped_static/"
    pending = [setup_integration.runtime_data.bundle_url.removeprefix(base)]
    seen: set[str] = set()
    while pending:
        name = pending.pop()
        response = await client.get(base + name)
        assert response.status == 200, name
        seen.add(name.partition("?")[0])
        body = await response.text()
        pending += set(re.findall(r'(?:from|import)\s*\(?"\./([\w.-]+\.js)"', body)) - seen
    assert any(n.startswith("share-dialog-") for n in seen)
    assert any(n.startswith("video-dialog-") for n in seen)
    assert any(n.startswith("card-editor-") for n in seen)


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


async def test_bundle_is_hashed_once_per_run(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Reloads reuse the bundle URL instead of reading the 138 KB bundle again (#108)."""
    config_entry.add_to_hass(hass)
    with patch(
        "custom_components.ha_wrapped.panel._bundle_hash", wraps=panel._bundle_hash
    ) as digest:
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done(wait_background_tasks=True)
        url = config_entry.runtime_data.bundle_url
        assert await hass.config_entries.async_reload(config_entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert digest.call_count == 1
    assert config_entry.runtime_data.bundle_url == url


async def test_failed_bundle_hash_retries_without_registering_twice(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """A bundle read error fails setup; the next attempt hashes again on the same static path."""
    config_entry.add_to_hass(hass)
    with patch("custom_components.ha_wrapped.panel._bundle_hash", side_effect=OSError("fixture")):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.LOADED


async def test_setup_retries_when_recovery_metadata_cannot_load(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Recovery-load failures still raise ConfigEntryNotReady after the concurrent loads."""
    config_entry.add_to_hass(hass)
    with patch(
        "custom_components.ha_wrapped.models.JobManager.async_load_recovery",
        side_effect=OSError("fixture"),
    ):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


def test_setup_awaits_are_pinned() -> None:
    """Setup awaits one concurrent load, the panel and platforms; nothing else (#108).

    Observation start runs in a background task and rollup backfill waits for HA start.
    Adding an await here makes every boot slower: start it in the background instead.
    """
    setup = ast.parse(inspect.getsource(integration.async_setup_entry)).body[0]
    assert isinstance(setup, ast.AsyncFunctionDef)
    nested = {
        id(node)
        for inner in ast.walk(setup)
        if inner is not setup and isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef))
        for node in ast.walk(inner)
    }
    awaits = [n for n in ast.walk(setup) if isinstance(n, ast.Await) and id(n) not in nested]
    awaited = [ast.unparse(n.value).split("(")[0] for n in sorted(awaits, key=lambda n: n.lineno)]
    assert awaited == [
        "asyncio.gather",
        "async_register_frontend",
        "hass.config_entries.async_forward_entry_setups",
    ]
