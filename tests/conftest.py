"""Fixtures for HA Wrapped tests."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Generator
from typing import Any
from unittest.mock import patch

from homeassistant.components.recorder import Recorder
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import (
    CONF_AUTO_GENERATE,
    CONF_ROLLUPS,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from custom_components.ha_wrapped.models import Job, JobManager, Recap


@pytest.fixture(autouse=True)
async def auto_enable_custom_integrations(
    recorder_mock: Recorder, enable_custom_integrations: None, hass: HomeAssistant
) -> AsyncGenerator[None]:
    """Start an in-memory recorder (before hass) and load custom integrations in every test.

    On teardown, unload HA Wrapped before the recorder closes (#78). The harness tears
    `recorder_mock` down before `hass`, so the recorder used to close its one shared
    in-memory SQLite connection while a loaded entry still had a read in flight, which
    can segfault. In Home Assistant the recorder stops at FINAL_WRITE, after the STOP
    listener has joined every worker; unloading here restores that order.
    """
    yield
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(entry.entry_id)


@pytest.fixture(autouse=True)
def no_chunk_pause() -> Generator[None]:
    """Keep the recorder pacing pause a pure yield so fixtures stay fast."""
    with patch("custom_components.ha_wrapped.work.CHUNK_PAUSE", 0):
        yield


@pytest.fixture
def options() -> dict[str, Any]:
    """Options for the config entry; override per test."""
    # Collection and seasonal generation have dedicated tests; other fixtures own their timeline.
    return {**DEFAULT_OPTIONS, CONF_ROLLUPS: False, CONF_AUTO_GENERATE: False}


@pytest.fixture
def config_entry(options: dict[str, Any]) -> MockConfigEntry:
    """Return an unadded config entry."""
    return MockConfigEntry(
        domain=DOMAIN, title="HA Wrapped", data={}, options={CONF_AUTO_GENERATE: False, **options}
    )


@pytest.fixture
async def setup_integration(hass: HomeAssistant, config_entry: MockConfigEntry) -> MockConfigEntry:
    """Set up the integration with a running recorder."""
    config_entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    # Live observations start in a background task after setup returns (#108).
    await hass.async_block_till_done(wait_background_tasks=True)
    return config_entry


@pytest.fixture
def blocked_job() -> Generator[asyncio.Event]:
    """Make jobs wait until the returned event is set."""
    release = asyncio.Event()
    original = JobManager._async_build

    async def _wait(self: JobManager, job: Job) -> Recap:
        await release.wait()
        return await original(self, job)

    with patch.object(JobManager, "_async_build", _wait):
        yield release
