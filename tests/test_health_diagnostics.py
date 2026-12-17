"""Diagnostics summarize evidence without private payloads; repairs follow verified collection."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import (
    CONF_AUTO_GENERATE,
    CONF_EXCLUDED_ENTITIES,
    CONF_ROLLUPS,
    DEFAULT_OPTIONS,
    DOMAIN,
    ISSUE_STALE_ROLLUPS,
)
from custom_components.ha_wrapped.diagnostics import async_get_config_entry_diagnostics
from custom_components.ha_wrapped.models import Job, JobState, Recap, RecapKey
from custom_components.ha_wrapped.rollup import RollupCoordinator

NOW = datetime(2025, 1, 10, 12, tzinfo=UTC)


async def test_diagnostics_allowlists_evidence_and_reports_elapsed_time(
    hass: HomeAssistant, setup_integration: MockConfigEntry, freezer: object
) -> None:
    freezer.move_to(NOW)
    entry = setup_integration
    private = "private_user_sensor_name_coordinates"
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_EXCLUDED_ENTITIES: [private], "unknown_option": private},
    )
    await hass.async_block_till_done()
    jobs = entry.runtime_data.jobs
    key = RecapKey("user", 2024, private)
    jobs.recaps[key] = Recap(
        key,
        NOW,
        1,
        capabilities=("statistics", private),
        cards=(
            *(
                {
                    "title": private,
                    "fact": {
                        "subject": private,
                        "label": private,
                        "sources": [private],
                        "coverage": {"fraction": fraction, "note": private},
                        "details": {"latitude": 42.12345, "text": private},
                    },
                }
                for fraction in (0, 0.75, 1, None, True, -1, 2, float("nan"), float("inf"), private)
            ),
            {"title": private},
        ),
    )
    jobs.jobs[key] = Job(
        key,
        state=JobState.READY,
        started=NOW - timedelta(seconds=10),
        finished=NOW - timedelta(seconds=2),
    )
    running_key = RecapKey("home", 2024)
    jobs.jobs[running_key] = Job(running_key, started=NOW - timedelta(seconds=4))
    with patch(
        "custom_components.ha_wrapped.providers.statistics.StatisticsProvider.collect",
        side_effect=AssertionError("Diagnostics must not collect recorder data"),
    ):
        report = await async_get_config_entry_diagnostics(hass, entry)
    serialized = json.dumps(report, allow_nan=False)
    assert private not in serialized
    assert "42.12345" not in serialized
    assert "unknown_option" not in report["options"]
    assert report["options"][CONF_EXCLUDED_ENTITIES] == "**REDACTED**"
    assert report["generation"] == {
        "basis": "completed_recaps_cached_this_run",
        "recaps": 1,
        "latest_generated": NOW.isoformat(),
        "capabilities": ["statistics"],
        "coverage": {
            "facts": 10,
            "reported": 3,
            "unknown": 7,
            "minimum_fraction": 0,
            "maximum_fraction": 1,
        },
    }
    assert [job["elapsed_seconds"] for job in report["jobs"]] == [8, 4]
    assert report["jobs"][0]["user_id"] == "**REDACTED**"
    jobs.recaps.clear()
    jobs.jobs[key].started = NOW + timedelta(seconds=3)
    empty = await async_get_config_entry_diagnostics(hass, entry)
    assert empty["generation"]["capabilities"] == []
    assert empty["generation"]["coverage"]["minimum_fraction"] is None
    assert empty["jobs"][0]["elapsed_seconds"] == 0


@pytest.fixture
async def health_entry(hass: HomeAssistant, freezer: object) -> MockConfigEntry:
    freezer.move_to("2025-01-01 12:00:00")
    await hass.config.async_set_time_zone("UTC")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="HA Wrapped",
        data={},
        options={**DEFAULT_OPTIONS, CONF_ROLLUPS: True, CONF_AUTO_GENERATE: False},
    )
    freezer.move_to(NOW)
    entry.add_to_hass(hass)
    with patch.object(RollupCoordinator, "async_request"):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
    return entry


@pytest.mark.parametrize(("saved_day", "stale"), [("2025-01-01", True), ("2025-01-02", False)])
async def test_rollup_repair_uses_completed_days_and_restored_progress(
    hass: HomeAssistant, health_entry: MockConfigEntry, saved_day: str, stale: bool
) -> None:
    coordinator = health_entry.runtime_data.rollups
    await coordinator.storage.put(saved_day, {"timezone": "UTC"})
    # Neither future files nor aggregates from another timezone prove current progress.
    await coordinator.storage.put("2025-01-10", {"timezone": "UTC"})
    await coordinator.storage.put("2025-01-09", {"timezone": "Pacific/Auckland"})
    with patch.object(coordinator, "_run", new=AsyncMock()):
        await coordinator.async_run()
    assert coordinator.last_day == saved_day
    assert coordinator.status["days_behind"] == (8 if stale else 7)
    assert coordinator.status["stale"] is stale
    assert (ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is not None) is stale
    # A later verified day clears the issue after a successful run.
    await coordinator.storage.put("2025-01-09", {"timezone": "UTC"})
    with patch.object(coordinator, "_run", new=AsyncMock()):
        await coordinator.async_run()
    assert coordinator.last_day == "2025-01-09"
    assert not coordinator.status["stale"]
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is None


async def test_missing_rollups_have_grace_then_repair_and_disable_cleanup(
    hass: HomeAssistant, health_entry: MockConfigEntry, freezer: object
) -> None:
    coordinator = health_entry.runtime_data.rollups
    freezer.move_to("2025-01-09 12:00:00")
    with patch.object(coordinator, "_run", new=AsyncMock()):
        await coordinator.async_run()
        assert not coordinator.status["stale"]
        freezer.move_to(NOW)
        await coordinator.async_run()
    assert coordinator.status["days_behind"] is None
    assert coordinator.status["stale"]
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is not None
    hass.config_entries.async_update_entry(
        health_entry, options={**health_entry.options, CONF_ROLLUPS: False}
    )
    await hass.async_block_till_done()
    assert not coordinator.status["stale"]
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is None


async def test_failed_rollup_and_unload_preserve_stale_repair_until_removal(
    hass: HomeAssistant, health_entry: MockConfigEntry, caplog: object
) -> None:
    coordinator = health_entry.runtime_data.rollups
    with patch.object(coordinator, "_run", side_effect=OSError("private_source")):
        await coordinator.async_run()
    assert "private_source" not in caplog.text
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is not None
    entered = asyncio.Event()

    async def waiting(*_args: object) -> None:
        entered.set()
        await asyncio.Event().wait()

    with patch.object(coordinator, "_run", side_effect=waiting):
        coordinator.async_request()
        await entered.wait()
        assert await hass.config_entries.async_unload(health_entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is not None
    await hass.config_entries.async_remove(health_entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is None


async def test_uncommitted_index_does_not_prove_rollup_progress(
    hass: HomeAssistant, health_entry: MockConfigEntry
) -> None:
    coordinator = health_entry.runtime_data.rollups
    with (
        patch.object(
            coordinator.storage,
            "_store",
            return_value=SimpleNamespace(async_save=AsyncMock(side_effect=OSError("disk full"))),
        ),
        pytest.raises(OSError, match="disk full"),
    ):
        await coordinator.storage.put("2025-01-09", {"timezone": "UTC"})
    assert await coordinator.storage.dates() == {"2025-01-09": "UTC"}
    with patch.object(coordinator, "_run", new=AsyncMock()):
        await coordinator.async_run()
    assert coordinator.last_day is None
    assert coordinator.status["stale"]
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is not None


async def test_health_threshold_uses_home_calendar_date(
    hass: HomeAssistant, health_entry: MockConfigEntry, freezer: object
) -> None:
    freezer.move_to("2025-01-10 00:30:00+00:00")
    await hass.config.async_set_time_zone("America/Los_Angeles")
    coordinator = health_entry.runtime_data.rollups
    await coordinator.storage.put("2025-01-01", {"timezone": "America/Los_Angeles"})
    with patch.object(coordinator, "_run", new=AsyncMock()):
        await coordinator.async_run()
    assert coordinator.status["days_behind"] == 7
    assert not coordinator.status["stale"]


async def test_failed_older_backfill_keeps_newest_verified_day(
    hass: HomeAssistant, health_entry: MockConfigEntry
) -> None:
    coordinator = health_entry.runtime_data.rollups
    for day in ("2025-01-01", "2025-01-09"):
        await coordinator.storage.put(day, {"timezone": "UTC"})
    with (
        patch(
            "custom_components.ha_wrapped.rollup.ActivityProvider.async_oldest",
            new=AsyncMock(return_value=datetime(2025, 1, 1, tzinfo=UTC)),
        ),
        patch.object(coordinator, "_capture", new=AsyncMock(side_effect=OSError("disk full"))),
    ):
        await coordinator.async_run()
    assert coordinator.error is not None
    assert coordinator.last_day == "2025-01-09"
    assert not coordinator.status["stale"]
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_STALE_ROLLUPS) is None
