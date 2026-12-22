"""Seasonal generation uses real job publication, durable receipts and local calendar dates."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.models import User
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.ha_wrapped.const import CONF_AUTO_GENERATE, CONF_AUTO_GENERATE_MONTHLY
from custom_components.ha_wrapped.models import JobManager, JobState, Recap, RecapKey
from custom_components.ha_wrapped.permissions import eligible_user
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.schedule import (
    PRIVACY_SETTLE_SECONDS,
    ScheduleStorage,
    due_month,
    due_phase,
)


@pytest.mark.parametrize(
    ("instant", "timezone", "expected"),
    [
        ("2025-12-01T00:09:59+00:00", "UTC", None),
        ("2025-12-01T00:10:00+00:00", "UTC", (date(2025, 12, 1), 2025)),
        ("2026-01-01T00:09:59+00:00", "UTC", None),
        ("2026-01-01T00:10:00+00:00", "UTC", (date(2026, 1, 1), 2025)),
        ("2026-06-03T12:00:00+00:00", "UTC", (date(2026, 1, 1), 2025)),
        ("2025-12-01T06:59:00+00:00", "America/Denver", (date(2025, 1, 1), 2024)),
        ("2025-12-01T07:10:00+00:00", "America/Denver", (date(2025, 12, 1), 2025)),
        ("2025-12-31T10:10:00+00:00", "Pacific/Kiritimati", (date(2026, 1, 1), 2025)),
    ],
)
def test_due_phase_uses_home_timezone_and_exact_boundary(instant, timezone, expected) -> None:
    phase = due_phase(datetime.fromisoformat(instant), ZoneInfo(timezone))
    assert (phase[:2] if phase else None) == expected


@pytest.mark.parametrize(
    ("instant", "timezone", "expected"),
    [
        ("2026-03-01T00:09:59+00:00", "UTC", None),
        ("2026-03-01T00:10:00+00:00", "UTC", (date(2026, 3, 1), 2026, 2)),
        ("2026-03-17T12:00:00+00:00", "UTC", (date(2026, 3, 1), 2026, 2)),
        ("2026-01-01T00:10:00+00:00", "UTC", (date(2026, 1, 1), 2025, 12)),
        ("2026-03-01T06:59:00+00:00", "America/Denver", (date(2026, 2, 1), 2026, 1)),
        ("2026-02-28T10:10:00+00:00", "Pacific/Kiritimati", (date(2026, 3, 1), 2026, 2)),
    ],
)
def test_due_month_targets_the_previous_local_month(instant, timezone, expected) -> None:
    phase = due_month(datetime.fromisoformat(instant), ZoneInfo(timezone))
    if expected is None:
        assert phase is None
        return
    day, key, boundary = phase
    assert (day, key.year, key.month) == expected
    assert key == RecapKey("home", expected[1], month=expected[2])
    assert boundary.date() == day


def build(calls):
    async def generate(_self, job):
        calls.append(job.key)
        return Recap(job.key, dt_util.utcnow(), job.target_version)

    return generate


async def enable(hass, entry) -> None:
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_AUTO_GENERATE: True}
    )
    await hass.async_block_till_done()
    await entry.runtime_data.schedule.async_wait_stopped()


async def test_preview_final_and_restart_catchup_preserve_versions_without_duplicates(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    entry = setup_integration
    jobs, schedule = entry.runtime_data.jobs, entry.runtime_data.schedule
    calls = []
    freezer.move_to("2025-12-01T12:00:00Z")
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, entry)
        expected = {RecapKey("home", 2025)} | {
            RecapKey("user", 2025, user.id)
            for user in await hass.auth.async_get_users()
            if eligible_user(user)
        }
        assert set(calls) == expected
        assert len(calls) == len(expected)
        key = RecapKey("user", 2025, hass_admin_user.id)
        preview = await jobs.async_get_recap(key)
        assert preview.version == 1
        calls.clear()
        schedule.async_request()
        await schedule.async_wait_stopped()
        assert not calls
        # New storage/manager instances must honor the same verified receipts after reload.
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        await entry.runtime_data.schedule.async_wait_stopped()
        assert not calls
        freezer.move_to("2026-01-04T12:00:00Z")
        entry.runtime_data.schedule.async_request()
        await entry.runtime_data.schedule.async_wait_stopped()
        assert set(calls) == expected
        final = await entry.runtime_data.jobs.async_get_recap(key)
        assert final.version == 2
        assert final.generated > preview.generated
        saved = await entry.runtime_data.jobs._storage._load_year(2025)
        assert any(
            item["scope"] == "user"
            and item["user_id"] == key.user_id
            and item["version"] == 1
            and item["generated"] == preview.generated.isoformat()
            for item in saved
        )


async def test_excluded_inactive_and_system_users_are_not_scheduled(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    jobs = setup_integration.runtime_data.jobs
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    await hass.auth.async_update_user(hass_read_only_user, is_active=False)
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, setup_integration)
    assert RecapKey("home", 2025) in calls
    assert all(key.user_id not in (hass_admin_user.id, hass_read_only_user.id) for key in calls)


async def test_local_timer_and_timezone_changes_catch_up_the_correct_season(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    await hass.config.async_update(time_zone="UTC")
    freezer.move_to("2025-11-30T12:00:00Z")
    calls = []
    schedule = setup_integration.runtime_data.schedule
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, setup_integration)
        assert RecapKey("home", 2024) in calls
        calls.clear()
        freezer.move_to("2025-12-01T00:10:00Z")
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
        assert RecapKey("home", 2025) in calls
        calls.clear()
        # A new home timezone changes the annual period and its receipt namespace.
        await hass.config.async_update(time_zone="Pacific/Kiritimati")
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
        assert RecapKey("home", 2025) in calls


async def test_unload_drains_the_accepted_job_and_removes_future_schedule_triggers(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    begun, release = asyncio.Event(), asyncio.Event()

    async def held(_self, job):
        begun.set()
        await release.wait()
        return Recap(job.key, dt_util.utcnow(), job.target_version)

    entry = setup_integration
    schedule = entry.runtime_data.schedule
    stopping = asyncio.Event()
    original = schedule.async_stop

    def stop():
        original()
        stopping.set()

    with patch.object(JobManager, "_async_build", held):
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_AUTO_GENERATE: True}
        )
        await begun.wait()
        with patch.object(schedule, "async_stop", stop):
            stopped = asyncio.create_task(hass.config_entries.async_unload(entry.entry_id))
            await stopping.wait()
            assert not stopped.done()
            release.set()
            assert await stopped
    assert schedule._remove_timer is None
    assert schedule._remove_config is None
    assert not schedule.status["running"]


async def test_manual_job_is_not_replaced_and_disable_stops_the_rest_of_the_queue(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    entry, release, begun = setup_integration, asyncio.Event(), asyncio.Event()
    jobs = entry.runtime_data.jobs
    calls = []

    async def held(_self, job):
        calls.append(job.key)
        begun.set()
        await release.wait()
        return Recap(job.key, dt_util.utcnow(), job.target_version)

    with patch.object(JobManager, "_async_build", held):
        manual = jobs.async_start(RecapKey("home", 2024))
        await begun.wait()
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_AUTO_GENERATE: True}
        )
        await hass.async_block_till_done()
        assert jobs.running is manual
        entry.runtime_data.schedule.async_request()
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_AUTO_GENERATE: False}
        )
        await hass.async_block_till_done()
        release.set()
        await entry.runtime_data.schedule.async_wait_stopped()
        await jobs.async_wait_stopped()
    assert calls == [manual.key]
    assert manual.state is JobState.READY
    assert not entry.runtime_data.schedule.status["enabled"]


async def test_published_completion_survives_a_failed_receipt_write(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    schedule = setup_integration.runtime_data.schedule
    calls = []
    with (
        patch.object(JobManager, "_async_build", build(calls)),
        patch.object(schedule.storage, "mark", side_effect=OSError),
    ):
        await enable(hass, setup_integration)
    assert schedule.error
    assert calls == [RecapKey("home", 2025)]
    calls.clear()
    with patch.object(JobManager, "_async_build", build(calls)):
        schedule.async_request()
        await schedule.async_wait_stopped()
    assert RecapKey("home", 2025) not in calls
    assert schedule.error is None


async def test_failed_generation_is_not_recorded_as_a_success(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    with patch.object(JobManager, "_async_build", side_effect=ValueError):
        await enable(hass, setup_integration)
    assert setup_integration.runtime_data.jobs.jobs[RecapKey("home", 2025)].state is JobState.ERROR
    assert await setup_integration.runtime_data.schedule.storage._store.async_load() is None


async def test_schedule_storage_is_bounded_and_corrupt_receipts_fail_closed(
    hass: HomeAssistant,
) -> None:
    storage = ScheduleStorage(hass, "receipt-bounds")
    for year in range(2020, 2026):
        await storage.mark(f"{year}-12-01", "a" * 64)
    for month in range(1, 12):
        await storage.mark(f"2026-{month:02d}-01", "a" * 64)
    assert len(await storage._store.async_load()) == 12
    assert not await storage.contains("2024-12-01", "a" * 64)
    assert await storage.contains("2025-12-01", "a" * 64)
    assert await storage.contains("2026-11-01", "a" * 64)
    await storage._store.async_save({"2026-03-02": ["a" * 64]})
    with pytest.raises(ValueError, match="Invalid schedule receipt date"):
        await storage.contains("2026-03-01", "a" * 64)
    await storage._store.async_save({"2025-12-01": ["not a receipt"]})
    with pytest.raises(ValueError, match="Invalid schedule"):
        await storage.contains("2025-12-01", "a" * 64)
    await storage.remove()
    assert await ScheduleStorage(hass, "receipt-bounds")._store.async_load() is None


async def enable_monthly(hass, entry, seasonal: bool = False) -> None:
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_AUTO_GENERATE: seasonal, CONF_AUTO_GENERATE_MONTHLY: True},
    )
    await hass.async_block_till_done()
    await entry.runtime_data.schedule.async_wait_stopped()


async def test_monthly_generation_is_off_by_default(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2026-03-05T12:00:00Z")
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, setup_integration)
    assert not setup_integration.runtime_data.settings.auto_generate_monthly
    assert RecapKey("home", 2025) in calls
    assert all(key.month is None for key in calls)


async def test_monthly_home_wrapped_catches_up_once_and_follows_the_timer(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    await hass.config.async_update(time_zone="UTC")
    entry = setup_integration
    freezer.move_to("2026-03-05T12:00:00Z")
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable_monthly(hass, entry)
        schedule = entry.runtime_data.schedule
        assert schedule.status["enabled"]
        # Only last month's Home Wrapped: no seasonal or personal recaps while that is off.
        assert calls == [RecapKey("home", 2026, month=2)]
        calls.clear()
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        await entry.runtime_data.schedule.async_wait_stopped()
        assert not calls
        schedule = entry.runtime_data.schedule
        freezer.move_to("2026-03-31T23:59:00Z")
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
        assert not calls
        freezer.move_to("2026-04-01T00:10:00Z")
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
        assert calls == [RecapKey("home", 2026, month=3)]
    receipts = await schedule.storage._store.async_load()
    assert set(receipts) == {"2026-03-01", "2026-04-01"}


async def test_monthly_runs_after_the_season_on_new_year(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2026-01-02T12:00:00Z")
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable_monthly(hass, setup_integration, seasonal=True)
    assert calls[0] == RecapKey("home", 2025)
    assert calls[-1] == RecapKey("home", 2025, month=12)
    assert all(key.month is None for key in calls[:-1])


async def test_thin_monthly_recap_publishes_with_cards_skipped(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An empty month still publishes; cards without data are skipped, never invented."""
    freezer.move_to("2026-03-05T12:00:00Z")
    await enable_monthly(hass, setup_integration)
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2026, month=2)
    assert jobs.jobs[key].state is JobState.READY
    recap = await jobs.async_get_recap(key)
    assert recap is not None
    assert recap.skipped
    assert not setup_integration.runtime_data.schedule.error


@pytest.mark.parametrize(
    ("day", "keys", "match"),
    [
        ("not-a-date", ["a" * 64], "receipt date"),
        ("2025-12-02", ["a" * 64], "receipt date"),
        ("2025-6-01", ["a" * 64], "receipt date"),
        # Other first days belong to the monthly schedule, which queues one Home Wrapped.
        ("2025-06-01", ["a" * 64, "b" * 64], "Invalid schedule receipts"),
    ],
)
async def test_schedule_receipts_only_accept_first_days_within_their_schedule(
    hass: HomeAssistant, day: str, keys: list[str], match: str
) -> None:
    storage = ScheduleStorage(hass, "receipt-dates")
    await storage._store.async_save({day: keys})
    with pytest.raises(ValueError, match=match):
        await storage.contains(day, "a" * 64)
    with pytest.raises(ValueError, match="receipt date"):
        await ScheduleStorage(hass, "receipt-marks").mark("2025-06-02", "a" * 64)


async def test_monthly_only_days_keep_just_the_newest_receipt(hass: HomeAssistant) -> None:
    storage = ScheduleStorage(hass, "receipt-monthly")
    await storage._store.async_save({"2025-06-01": ["a" * 64]})
    assert await storage.contains("2025-06-01", "a" * 64)
    # A time zone change writes a new receipt for the same month and replaces the old one.
    await storage.mark("2025-06-01", "b" * 64)
    await storage.mark("2025-12-01", "a" * 64)
    await storage.mark("2025-12-01", "b" * 64)
    assert await storage._store.async_load() == {
        "2025-06-01": ["b" * 64],
        "2025-12-01": ["a" * 64, "b" * 64],
    }


async def test_schedule_receipt_count_per_phase_is_bounded(hass: HomeAssistant) -> None:
    storage = ScheduleStorage(hass, "receipt-count")
    with patch("custom_components.ha_wrapped.schedule.MAX_TARGETS", 1):
        await storage.mark("2025-12-01", "a" * 64)
        await storage.mark("2025-12-01", "a" * 64)
        with pytest.raises(ValueError, match="bound exceeded"):
            await storage.mark("2025-12-01", "b" * 64)
    assert await storage.contains("2025-12-01", "a" * 64)
    assert not await storage.contains("2025-12-01", "b" * 64)


async def test_schedule_waits_for_startup_and_stop_cancels_the_pending_start(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    schedule = setup_integration.runtime_data.schedule
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        hass.set_state(CoreState.not_running)
        await enable(hass, setup_integration)
        assert not calls
        assert schedule._remove_start is not None
        schedule.async_configure()  # A repeated option update keeps the same triggers.
        schedule.async_stop()
        assert schedule._remove_start is None
        schedule.async_configure()
        assert schedule._remove_start is not None
        hass.set_state(CoreState.running)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
    assert RecapKey("home", 2025) in calls
    assert schedule._remove_start is None


async def test_nothing_runs_before_the_first_boundary_or_while_stopped(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    assert hass.config.time_zone == "US/Pacific"
    freezer.move_to("2025-12-01T08:05:00Z")
    schedule = setup_integration.runtime_data.schedule
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, setup_integration)
        # An unrelated core configuration change does not restart the queue.
        await hass.config.async_update(location_name="Fixture home")
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
        assert not calls
        hass.config_entries.async_update_entry(
            setup_integration, options={**setup_integration.options, CONF_AUTO_GENERATE: False}
        )
        await hass.async_block_till_done()
        freezer.move_to("2025-12-02T12:00:00Z")
        schedule.async_request()
        assert not schedule.status["running"]
        await schedule.async_wait_stopped()
    assert not calls


async def test_a_request_during_a_run_is_coalesced_into_one_follow_up(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    begun, release = asyncio.Event(), asyncio.Event()

    async def held(_self, job):
        begun.set()
        await release.wait()
        return Recap(job.key, dt_util.utcnow(), job.target_version)

    schedule = setup_integration.runtime_data.schedule
    with (
        patch.object(JobManager, "_async_build", held),
        patch("custom_components.ha_wrapped.schedule.due_phase", wraps=due_phase) as phases,
    ):
        hass.config_entries.async_update_entry(
            setup_integration, options={**setup_integration.options, CONF_AUTO_GENERATE: True}
        )
        await begun.wait()
        schedule.async_request()
        schedule.async_request()
        release.set()
        await hass.async_block_till_done()
        await schedule.async_wait_stopped()
    assert phases.call_count == 2
    assert not schedule.status["running"]


@pytest.mark.parametrize("disable", [False, True])
async def test_a_manual_job_started_mid_queue_is_awaited_not_replaced(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    freezer: FrozenDateTimeFactory,
    disable: bool,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    entry = setup_integration
    jobs = entry.runtime_data.jobs
    original = jobs.async_get_recap
    manual = RecapKey("home", 2024)
    started = []
    calls = []

    async def interleave(key):
        if not started and key == RecapKey("home", 2025):
            if disable:
                hass.config_entries.async_update_entry(
                    entry, options={**entry.options, CONF_AUTO_GENERATE: False}
                )
            else:
                started.append(jobs.async_start(manual))
        return await original(key)

    with (
        patch.object(JobManager, "_async_build", build(calls)),
        patch.object(jobs, "async_get_recap", interleave),
    ):
        await enable(hass, entry)
        await jobs.async_wait_stopped()
    if disable:
        # The rest of the queue, including the user's recap, is not generated.
        assert not calls
        assert not entry.runtime_data.schedule.status["running"]
    else:
        assert calls[:2] == [manual, RecapKey("home", 2025)]
        assert started[0].state is JobState.READY


async def test_opt_out_during_the_queue_skips_that_user_without_an_error(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    jobs = setup_integration.runtime_data.jobs
    original = jobs.async_get_recap
    target = RecapKey("user", 2025, hass_admin_user.id)

    async def opt_out_first(key):
        if key == target and hass_admin_user.id not in jobs.privacy.opted_out:
            await jobs.async_set_opt_out(hass_admin_user.id, True)
        return await original(key)

    calls = []
    with (
        patch.object(JobManager, "_async_build", build(calls)),
        patch.object(jobs, "async_get_recap", opt_out_first),
    ):
        await enable(hass, setup_integration)
    schedule = setup_integration.runtime_data.schedule
    assert RecapKey("home", 2025) in calls
    assert target not in calls
    assert schedule.error is None


async def tick(hass, schedule, freezer, instant) -> None:
    freezer.move_to(instant)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()
    await schedule.async_wait_stopped()


async def test_failed_final_is_retried_the_next_night(
    hass: HomeAssistant, setup_integration: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    await hass.config.async_update(time_zone="UTC")
    schedule = setup_integration.runtime_data.schedule
    key = RecapKey("home", 2025)
    freezer.move_to("2026-01-01T00:10:00Z")
    with patch.object(JobManager, "_async_build", side_effect=ValueError):
        await enable(hass, setup_integration)
    assert "tried again every night" in schedule.error
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await tick(hass, schedule, freezer, "2026-01-02T00:10:00Z")
        assert key in calls
        assert schedule.error is None
        calls.clear()
        await tick(hass, schedule, freezer, "2026-01-03T00:10:00Z")
        assert not calls


async def test_source_change_remakes_only_that_users_recap_after_it_settles(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    jobs, schedule = setup_integration.runtime_data.jobs, setup_integration.runtime_data.schedule
    mine = RecapKey("user", 2025, hass_admin_user.id)
    others = [RecapKey("home", 2025), RecapKey("user", 2025, hass_read_only_user.id)]
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, setup_integration)
        calls.clear()
        await jobs.async_set_sources(hass_admin_user.id, PersonalSources(("calendar.a",)))
        await tick(hass, schedule, freezer, dt_util.utcnow() + timedelta(seconds=30))
        # A second checkbox restarts the wait, so both are covered by one run.
        await jobs.async_set_sources(hass_admin_user.id, PersonalSources(("calendar.b",)))
        await tick(hass, schedule, freezer, dt_util.utcnow() + timedelta(seconds=40))
        assert not calls
        assert await jobs.async_get_recap(mine) is None
        for key in others:
            assert await jobs.async_get_recap(key) is not None
        await tick(
            hass, schedule, freezer, dt_util.utcnow() + timedelta(seconds=PRIVACY_SETTLE_SECONDS)
        )
        assert calls == [mine]
        assert await jobs.async_get_recap(mine) is not None


async def test_shared_consent_change_remakes_every_recap(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    freezer: FrozenDateTimeFactory,
) -> None:
    freezer.move_to("2025-12-02T12:00:00Z")
    jobs, schedule = setup_integration.runtime_data.jobs, setup_integration.runtime_data.schedule
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await enable(hass, setup_integration)
        expected = set(calls)
        calls.clear()
        await jobs.async_set_sources(hass_admin_user.id, PersonalSources(share_manual_actions=True))
        await tick(
            hass, schedule, freezer, dt_util.utcnow() + timedelta(seconds=PRIVACY_SETTLE_SECONDS)
        )
        assert set(calls) == expected


async def test_stopped_automatic_recap_is_not_restarted_every_night(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    blocked_job: asyncio.Event,
    freezer: FrozenDateTimeFactory,
) -> None:
    await hass.config.async_update(time_zone="UTC")
    freezer.move_to("2026-01-02T12:00:00Z")
    jobs, schedule = setup_integration.runtime_data.jobs, setup_integration.runtime_data.schedule
    hass.config_entries.async_update_entry(
        setup_integration, options={**setup_integration.options, CONF_AUTO_GENERATE: True}
    )
    await hass.async_block_till_done()
    home = RecapKey("home", 2025)
    assert jobs.running.key == home
    assert await jobs.async_request_cancel(home, jobs.running.id)
    blocked_job.set()
    await schedule.async_wait_stopped()
    assert schedule.error is None
    calls = []
    with patch.object(JobManager, "_async_build", build(calls)):
        await tick(hass, schedule, freezer, "2026-01-03T00:10:00Z")
    assert home not in calls
