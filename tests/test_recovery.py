"""Recover interrupted work without replaying stopped, committed or unauthorized requests."""

from __future__ import annotations

import asyncio
from dataclasses import asdict, replace
from datetime import UTC, datetime
from functools import partial
from threading import Event
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from homeassistant.auth.models import User
from homeassistant.components.recorder import Recorder
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.file import WriteError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components import ha_wrapped
from custom_components.ha_wrapped.const import CONF_EXCLUDED_ENTITIES, DOMAIN
from custom_components.ha_wrapped.diagnostics import async_get_config_entry_diagnostics
from custom_components.ha_wrapped.models import (
    AlreadyRunningError,
    JobManager,
    JobState,
    Recap,
    RecapKey,
)
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.recovery import PendingGeneration, RecoveryStorage
from custom_components.ha_wrapped.work import work_checkpoint
from tools.fixtures.generate import seed_database

from .test_websocket_api import _call


async def request(jobs, *, key: RecapKey | None = None, actor_id: str | None = None):
    key = key or RecapKey("home", 2025)
    return PendingGeneration(
        uuid4().hex,
        key.as_dict(),
        actor_id,
        await jobs._async_privacy_token(key),
        jobs._source_token(),
        1,
    )


# One integration unload/reload and real HA startup prove the durable checkpoint chain together.
async def test_shutdown_resume_preserves_statistics(  # noqa: PLR0915
    hass: HomeAssistant, recorder_mock: Recorder, setup_integration: MockConfigEntry
) -> None:
    await hass.config.async_set_time_zone("UTC")
    await recorder_mock.async_add_executor_job(
        partial(seed_database, recorder_mock.engine, days=60)
    )
    jobs = setup_integration.runtime_data.jobs
    entered, release = Event(), Event()
    stopping = asyncio.Event()
    original_reduce = StatisticsProvider._reduce
    original_stop = jobs.async_prepare_stop
    february = datetime(2025, 2, 1, tzinfo=UTC)

    def hold(self, ctx, batch, start, end):
        if start >= february:
            entered.set()
            assert release.wait(8)
            work_checkpoint()
        original_reduce(self, ctx, batch, start, end)

    def prepare():
        original_stop()
        stopping.set()

    with (
        patch.object(StatisticsProvider, "_reduce", hold),
        patch.object(jobs, "async_prepare_stop", side_effect=prepare),
    ):
        old = jobs.async_start(RecapKey("home", 2025))
        assert await hass.async_add_executor_job(entered.wait, 6)
        saved = await jobs.recovery_storage.load()
        assert saved.request_id == old.request_id
        assert saved.version == 1
        unload = asyncio.create_task(hass.config_entries.async_unload(setup_integration.entry_id))
        try:
            await asyncio.wait_for(stopping.wait(), 3)
            original_stop()  # A repeated lifecycle stop must retain recovery intent.
            assert old.preserve_request
        finally:
            release.set()
        assert await unload
        await hass.async_block_till_done(wait_background_tasks=True)
    assert old.state is JobState.CANCELLED
    assert await jobs.recovery_storage.load() == saved
    calls = []

    def track(self, ctx, batch, start, end):
        calls.append(start)
        original_reduce(self, ctx, batch, start, end)

    with patch.object(StatisticsProvider, "_reduce", track):
        assert await hass.config_entries.async_setup(setup_integration.entry_id)
        new = setup_integration.runtime_data.jobs
        assert new.recovery_status["pending"]
        assert not new.jobs  # Wait for HA startup, not just integration setup.
        await hass.async_start()
        await hass.async_block_till_done(wait_background_tasks=True)
        recovered = new.jobs[old.key]
        assert recovered.resumed
        assert recovered.id != old.id
        assert recovered.request_id == old.request_id
        assert recovered.state is JobState.READY
        assert min(calls) == february
        recap = await new.async_get_recap(old.key)
        assert recap.version == 1
        grid = next(
            c["fact"] for c in recap.cards if c.get("fact", {}).get("subject") == "sensor.grid"
        )
        assert grid["value"] == 60 * 24
        assert await new.recovery_storage.load() is None
        calls.clear()
        assert await hass.config_entries.async_reload(setup_integration.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert not calls
        assert not setup_integration.runtime_data.jobs.jobs
        assert (await setup_integration.runtime_data.jobs.async_get_recap(old.key)).version == 1


async def test_explicit_stop_is_durable_and_does_not_restart_after_reload(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered = asyncio.Event()
    original = JobManager._async_build

    async def hold(self, job):
        entered.set()
        return await original(self, job)

    with patch.object(JobManager, "_async_build", hold):
        job = jobs.async_start(RecapKey("home", 2025))
        await asyncio.wait_for(entered.wait(), 3)
    assert await jobs.recovery_storage.load()
    assert await jobs.async_request_cancel(job.key, job.id)
    await jobs.async_wait_stopped()
    assert await jobs.recovery_storage.load() is None
    assert await hass.config_entries.async_reload(setup_integration.entry_id)
    await hass.async_start()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not setup_integration.runtime_data.jobs.jobs


async def test_core_stop_event_preserves_pending_request_without_entry_unload(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered = asyncio.Event()
    original = JobManager._async_build

    async def hold(self, job):
        entered.set()
        return await original(self, job)

    with patch.object(JobManager, "_async_build", hold):
        job = jobs.async_start(RecapKey("home", 2025))
        await entered.wait()
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert setup_integration.state is ConfigEntryState.LOADED
    assert job.state is JobState.CANCELLED
    assert job.preserve_request
    assert await jobs.recovery_storage.load()
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    assert await jobs.recovery_storage.load()


@pytest.mark.parametrize("preference", ["opt_out", "sources"])
async def test_reload_joins_privacy_commit_before_new_runtime_reads_consent(
    preference: str,
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_read_only_user: User,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered, release, stopping = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original_save, original_stop = jobs.privacy._store.async_save, jobs.async_prepare_stop

    async def hold(data):
        entered.set()
        await release.wait()
        await original_save(data)

    def prepare():
        original_stop()
        stopping.set()

    with (
        patch.object(jobs.privacy._store, "async_save", side_effect=hold),
        patch.object(jobs, "async_prepare_stop", side_effect=prepare),
    ):
        operation = (
            jobs.async_set_opt_out(hass_read_only_user.id, True)
            if preference == "opt_out"
            else jobs.async_set_sources(hass_read_only_user.id, PersonalSources(("calendar.mine",)))
        )
        change = asyncio.create_task(operation)
        await entered.wait()
        reload = asyncio.create_task(hass.config_entries.async_reload(setup_integration.entry_id))
        try:
            await stopping.wait()
            assert not reload.done()
        finally:
            release.set()
        await change
        assert await reload
    new = setup_integration.runtime_data.jobs
    if preference == "opt_out":
        assert hass_read_only_user.id in new.settings.excluded_users
    else:
        assert new.privacy.sources[hass_read_only_user.id].calendars == ("calendar.mine",)
    assert await new.recovery_storage.load() is None


async def test_delayed_shutdown_cannot_stop_the_replacement_runtime(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    entered, release = asyncio.Event(), asyncio.Event()
    original = ha_wrapped._async_stop_runtime
    first = True

    async def delayed(runtime):
        nonlocal first
        if first:
            first = False
            entered.set()
            await release.wait()
        await original(runtime)

    with patch.object(ha_wrapped, "_async_stop_runtime", side_effect=delayed):
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
        await entered.wait()
        try:
            assert await hass.config_entries.async_reload(setup_integration.entry_id)
            new = setup_integration.runtime_data.jobs
        finally:
            release.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    job = new.async_start(RecapKey("home", 2025))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.READY


async def test_retired_manager_cannot_clear_a_resumed_request_in_the_new_runtime(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    old = setup_integration.runtime_data.jobs
    entered = asyncio.Event()
    original = JobManager._async_build

    async def hold(self, job):
        entered.set()
        return await original(self, job)

    with patch.object(JobManager, "_async_build", hold):
        previous = old.async_start(RecapKey("home", 2025))
        await entered.wait()
        assert await hass.config_entries.async_unload(setup_integration.entry_id)
        entered.clear()
        assert await hass.config_entries.async_setup(setup_integration.entry_id)
        new = setup_integration.runtime_data.jobs
        new.async_restore(hass)
        await asyncio.wait_for(entered.wait(), 3)
        replacement = new.running
        saved = await new.recovery_storage.load()
        assert replacement.request_id == previous.request_id
        assert replacement.id != previous.id
        assert not await old.async_request_cancel(previous.key, previous.id)
        assert await new.recovery_storage.load() == saved
        assert await new.async_request_cancel(replacement.key, replacement.id)
        await new.async_wait_stopped()


async def test_active_system_administrator_keeps_existing_home_generation_permission(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    hass_admin_user.system_generated = True
    pending = await request(jobs, actor_id=hass_admin_user.id)
    await jobs.recovery_storage.save(pending)
    await jobs.async_load_recovery()
    jobs.async_restore(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    job = jobs.jobs[RecapKey("home", 2025)]
    assert job.state is JobState.READY
    assert job.resumed


@pytest.mark.parametrize("period", ["month", "custom"])
async def test_personal_recovery_keeps_the_exact_requested_period(
    period: str, hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = (
        RecapKey("user", 2025, hass_read_only_user.id, month=3)
        if period == "month"
        else RecapKey("user", 2025, hass_read_only_user.id, start="2025-03-01", end="2025-03-04")
    )
    await jobs.recovery_storage.save(await request(jobs, key=key, actor_id=hass_read_only_user.id))
    await jobs.async_load_recovery()
    jobs.async_restore(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert set(jobs.jobs) == {key}
    assert jobs.jobs[key].state is JobState.READY
    assert jobs.jobs[key].resumed
    recap = await jobs.async_get_recap(key)
    assert recap.key == key
    assert recap.version == 1


async def test_opt_out_erases_loaded_pending_metadata_before_ha_startup(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_read_only_user.id)
    await jobs.recovery_storage.save(await request(jobs, key=key, actor_id=hass_read_only_user.id))
    await jobs.async_load_recovery()
    assert jobs.recovery_status["pending"]
    await jobs.async_set_opt_out(hass_read_only_user.id, True)
    assert not jobs.recovery_status["pending"]
    assert await jobs.recovery_storage.load() is None
    await hass.async_start()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not jobs.jobs


async def test_recovery_status_never_exports_the_stored_request_identity(
    *,
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_read_only_user: User,
    hass_read_only_access_token: str,
    hass_ws_client: WebSocketGenerator,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_read_only_user.id)
    pending = await request(jobs, key=key, actor_id=hass_read_only_user.id)
    await jobs.recovery_storage.save(pending)
    await jobs.async_load_recovery()
    diagnostics = await async_get_config_entry_diagnostics(hass, setup_integration)
    assert diagnostics["recovery"]["pending"]
    assert hass_read_only_user.id not in str(diagnostics)
    assert pending.request_id not in str(diagnostics)
    assert pending.privacy_token not in str(diagnostics)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    response = await _call(client, type="ha_wrapped/status")
    assert "recovery" not in response["result"]


@pytest.mark.parametrize("raw_cancel", [False, True])
async def test_stop_before_task_start_clears_superseded_pending_request(
    raw_cancel: bool, hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    pending = await request(jobs)
    await jobs.recovery_storage.save(pending)
    await jobs.async_load_recovery()
    job = jobs.async_start(RecapKey("home", 2024))
    assert job.request_id == pending.request_id
    if raw_cancel:
        jobs._task.cancel()
    else:
        assert jobs.async_cancel(job.key, job.id)
    await jobs.async_wait_stopped()
    assert job.state is JobState.CANCELLED
    assert jobs.running is None
    assert await jobs.recovery_storage.load() is None


@pytest.mark.parametrize(
    "changed",
    ["demoted", "deleted", "inactive_target", "opt_out", "timezone", "database", "exclusion"],
)
async def test_recovery_rechecks_current_caller_target_consent_and_sources(
    *,
    changed: str,
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    personal = changed in {"inactive_target", "opt_out"}
    key = RecapKey("user", 2025, hass_read_only_user.id) if personal else RecapKey("home", 2025)
    pending = await request(jobs, key=key, actor_id=hass_admin_user.id)
    await jobs.recovery_storage.save(pending)
    if changed == "demoted":
        hass_admin_user.groups = []
        hass_admin_user.invalidate_cache()
        assert await jobs._async_privacy_token(key) == pending.privacy_token
    elif changed == "deleted":
        await hass.auth.async_remove_user(hass_admin_user)
    elif changed == "inactive_target":
        hass_read_only_user.is_active = False
    elif changed == "opt_out":
        await jobs.privacy.async_set(hass_read_only_user.id, True)
    elif changed == "timezone":
        await hass.config.async_set_time_zone("Europe/Paris")
    elif changed == "exclusion":
        hass.config_entries.async_update_entry(
            setup_integration,
            options={**setup_integration.options, CONF_EXCLUDED_ENTITIES: ["sensor.private"]},
        )
    await jobs.async_load_recovery()
    source = "a" * 64 if changed == "database" else jobs._source_token()
    with (
        patch.object(jobs, "_source_token", return_value=source),
        patch.object(JobManager, "_async_build", new_callable=AsyncMock) as build,
    ):
        jobs.async_restore(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        build.assert_not_called()
    assert not jobs.jobs
    assert jobs.recovery_error
    assert await jobs.recovery_storage.load() is None


@pytest.mark.parametrize("committed", [True, False])
async def test_recovery_does_not_increment_an_already_saved_or_inconsistent_version(
    committed: bool, hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    pending = await request(jobs)
    key = RecapKey(**pending.key)
    if committed:
        await jobs._storage.save(
            Recap(key, dt_util.utcnow(), 1, privacy_token=pending.privacy_token)
        )
    else:
        pending = replace(pending, version=3)
    await jobs.recovery_storage.save(pending)
    await jobs.async_load_recovery()
    jobs.async_restore(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not jobs.jobs
    assert await jobs.recovery_storage.load() is None
    if committed:
        assert (await jobs._storage.get(key)).version == 1
    else:
        assert jobs.recovery_error


async def test_request_is_persisted_before_source_work_and_save_failure_stops_build(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    original = Store._async_write_data

    async def fail(store, data):
        if store.key.endswith("/generation"):
            raise WriteError("simulated disk failure")
        await original(store, data)

    with (
        patch.object(Store, "_async_write_data", fail),
        patch.object(JobManager, "_async_build", new_callable=AsyncMock) as build,
    ):
        job = jobs.async_start(RecapKey("home", 2025))
        await hass.async_block_till_done(wait_background_tasks=True)
        build.assert_not_called()
    assert job.state is JobState.ERROR
    assert await jobs.recovery_storage.load() is None


@pytest.mark.parametrize("error_type", [OSError, HomeAssistantError])
async def test_stop_storage_failure_is_not_acknowledged_and_can_be_retried(
    *,
    error_type: type[Exception],
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    blocked_job: asyncio.Event,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = await hass_ws_client(hass)
    started = await _call(client, type="ha_wrapped/generate", scope="home", year=2025)
    jobs = setup_integration.runtime_data.jobs
    job = jobs.running
    await hass.async_block_till_done()
    with patch.object(jobs.recovery_storage, "clear", side_effect=error_type("PRIVATE_PAYLOAD")):
        failed = await _call(
            client,
            type="ha_wrapped/cancel",
            scope="home",
            year=2025,
            job_id=started["result"]["job"]["job_id"],
        )
        assert failed["error"]["code"] == "storage_error"
        await jobs.async_wait_stopped()
    assert jobs.recovery_error
    assert await jobs.recovery_storage.load()
    assert "PRIVATE_PAYLOAD" not in caplog.text
    stopped = await _call(client, type="ha_wrapped/cancel", scope="home", year=2025, job_id=job.id)
    assert stopped["result"]["cancel_requested"]
    assert await jobs.recovery_storage.load() is None
    assert jobs.recovery_error is None


async def test_recovery_read_failure_retains_request_without_exposing_source_error(
    hass: HomeAssistant, setup_integration: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    jobs = setup_integration.runtime_data.jobs
    pending = await request(jobs)
    await jobs.recovery_storage.save(pending)
    await jobs.async_load_recovery()
    with patch.object(jobs._storage, "get", side_effect=HomeAssistantError("PRIVATE_PAYLOAD")):
        jobs.async_restore(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert not jobs.jobs
    assert jobs.recovery_error
    assert await jobs.recovery_storage.load() == pending
    assert "PRIVATE_PAYLOAD" not in caplog.text


async def test_recovery_blocks_competing_requests_only_while_validating(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    await jobs.recovery_storage.save(await request(jobs))
    await jobs.async_load_recovery()
    jobs.async_restore(hass)
    with pytest.raises(AlreadyRunningError):
        jobs.async_start(RecapKey("home", 2024))
    jobs.async_prepare_stop()
    await jobs.async_wait_stopped()
    assert await jobs.recovery_storage.load()


async def test_journal_conditional_clear_and_entry_removal(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    first, second = await request(jobs), await request(jobs)
    await jobs.recovery_storage.save(second)
    await jobs.recovery_storage.clear(first.request_id)
    assert await jobs.recovery_storage.load() == second
    await hass.config_entries.async_remove(setup_integration.entry_id)
    assert await RecoveryStorage(hass, setup_integration.entry_id).load() is None


async def test_corrupt_recovery_metadata_is_discarded_without_exposing_payload(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    await jobs.recovery_storage.store.async_save({"private-name": "PRIVATE_PAYLOAD"})
    await hass.config_entries.async_reload(setup_integration.entry_id)
    new = setup_integration.runtime_data.jobs
    assert new.recovery_error
    assert "PRIVATE_PAYLOAD" not in str(new.recovery_status)
    assert await new.recovery_storage.load() is None


async def test_setup_retries_instead_of_losing_unreadable_recovery_metadata(
    hass: HomeAssistant, config_entry: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    config_entry.add_to_hass(hass)
    with patch.object(RecoveryStorage, "load", side_effect=OSError("PRIVATE_PAYLOAD")):
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert "PRIVATE_PAYLOAD" not in caplog.text


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("request_id", "bad"),
        ("version", 0),
        ("version", True),
        ("actor_id", []),
        ("key", {"scope": [], "year": 2025, "user_id": None}),
        ("key", {}),
        ("privacy_token", "bad"),
        ("source_token", "bad"),
    ],
)
async def test_malformed_pending_request_is_rejected(
    field: str, value, hass: HomeAssistant
) -> None:
    jobs = JobManager(hass, MockConfigEntry(domain=DOMAIN))
    raw = asdict(await request(jobs))
    raw[field] = value
    with pytest.raises(ValueError, match="recovery"):
        PendingGeneration.decode(raw)
