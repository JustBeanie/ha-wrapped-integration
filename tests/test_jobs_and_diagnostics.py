"""Job lifecycle edge cases and diagnostics."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.ha_wrapped.const import (
    CONF_AUTO_GENERATE,
    CONF_EXCLUDED_USERS,
    DEFAULT_OPTIONS,
)
from custom_components.ha_wrapped.models import Job, JobManager, JobState, RecapKey


async def test_failed_job_reports_error(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """A job whose build fails ends in `error` and frees the runner."""
    jobs = setup_integration.runtime_data.jobs
    seen: list[str] = []
    unsub = jobs.async_subscribe(lambda job: seen.append(job.state.value))

    async def _boom(self: JobManager, job: Job) -> None:
        raise RuntimeError("boom")

    with patch.object(JobManager, "_async_build", _boom):
        job = jobs.async_start(RecapKey(scope="home", year=2025))
        await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.ERROR
    assert job.finished is not None
    assert jobs.running is None
    assert seen == ["generating", "error"]
    unsub()


async def test_unload_cancels_running_job(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    """Unloading marks the running job cancelled."""
    jobs = setup_integration.runtime_data.jobs
    job = jobs.async_start(RecapKey(scope="home", year=2025))
    await hass.config_entries.async_unload(setup_integration.entry_id)
    await hass.async_block_till_done()
    assert job.state is JobState.CANCELLED
    assert jobs.running is None


async def test_cancel_with_nothing_running(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Cancelling with no job is a no-op."""
    setup_integration.runtime_data.jobs.async_cancel()


@pytest.mark.parametrize(
    "options", [{**DEFAULT_OPTIONS, CONF_AUTO_GENERATE: False, CONF_EXCLUDED_USERS: ["secret-id"]}]
)
async def test_diagnostics_redacts_users(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    """Diagnostics show the recorder check and jobs with user ids redacted."""
    jobs = setup_integration.runtime_data.jobs
    jobs.async_start(RecapKey(scope="user", year=2025, user_id=hass_admin_user.id))
    await hass.async_block_till_done(wait_background_tasks=True)

    diag = await get_diagnostics_for_config_entry(hass, hass_client, setup_integration)
    assert "secret-id" not in str(diag)
    assert diag["recorder"]["schema_supported"] is True
    assert diag["recap_count"] == 1
    assert diag["jobs"][0]["user_id"] == "**REDACTED**"
    assert diag["options"][CONF_EXCLUDED_USERS] == "**REDACTED**"


async def test_unrelated_entities_appearing_do_not_cancel_or_hide_a_personal_recap(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    blocked_job: asyncio.Event,
    hass_admin_user: User,
) -> None:
    """A busy home adds and drops entities all the time; that is not a privacy change."""
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey(scope="user", year=2025, user_id=hass_admin_user.id)
    job = jobs.async_start(key)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.new_ble_tracker", "12")
    er.async_get(hass).async_get_or_create("sensor", "test", "churn-1")
    blocked_job.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.READY

    hass.states.async_set("sensor.another_new_thing", "on")
    hass.states.async_remove("sensor.new_ble_tracker")
    jobs.recaps.clear()
    assert await jobs.async_get_recap(key) is not None
