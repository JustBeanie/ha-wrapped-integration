"""Cancellation retains ownership until real workers and atomic publications finish."""

from __future__ import annotations

import asyncio
from threading import Event
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped.models import AlreadyRunningError, JobManager, JobState, RecapKey
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.work import (
    WorkCancelledError,
    async_join,
    async_worker,
    cancel_signal,
    work_checkpoint,
)

from .test_websocket_api import _call


async def test_cancellation_before_task_starts_releases_slot_once(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    seen = []
    jobs.async_subscribe(lambda job: seen.append(job.as_dict()))
    job = jobs.async_start(RecapKey("home", 2025))
    assert jobs.async_cancel(job.key, job.id)
    assert jobs.async_cancel(job.key, job.id)  # Request retry is harmless while stopping.
    assert jobs.running is job
    await jobs.async_wait_stopped()
    assert job.state is JobState.CANCELLED
    assert jobs.running is None
    assert sum(snapshot["state"] == "cancelled" for snapshot in seen) == 1
    assert await jobs.async_get_recap(job.key) is None


async def test_started_worker_is_drained_before_cancel_releases_the_runner(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered, release, finished = Event(), Event(), Event()
    original = JobManager._async_build

    def work() -> None:
        entered.set()
        assert release.wait(5)
        finished.set()

    async def build(self, job):
        await async_worker(hass, work)
        return await original(self, job)

    with patch.object(JobManager, "_async_build", build):
        job = jobs.async_start(RecapKey("home", 2025))
        assert await hass.async_add_executor_job(entered.wait, 3)
        try:
            assert jobs.async_cancel(job.key, job.id)
            await asyncio.sleep(0)
            assert jobs.running is job
            assert job.cancel_requested
            assert job.finished is None
            assert not finished.is_set()
            with pytest.raises(AlreadyRunningError):
                jobs.async_start(RecapKey("home", 2024))
            jobs._task.cancel()  # A second lifecycle cancellation must not detach the worker.
        finally:
            release.set()
        await jobs.async_wait_stopped()
    assert finished.is_set()
    assert jobs.running is None
    assert job.state is JobState.CANCELLED
    assert await jobs.async_get_recap(job.key) is None


async def test_stale_stop_cannot_cancel_a_replacement_for_the_same_period(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    first = jobs.async_start(key)
    assert jobs.async_cancel(key, first.id)
    await jobs.async_wait_stopped()
    replacement = jobs.async_start(key)
    assert first.id != replacement.id
    assert not jobs.async_cancel(key, first.id)
    assert not jobs.async_cancel(RecapKey("home", 2024), replacement.id)
    assert jobs.running is replacement
    assert not replacement.cancel_requested
    jobs.async_cancel(key, replacement.id)
    await jobs.async_wait_stopped()


async def test_atomic_publication_finishes_even_if_entry_task_is_cancelled(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    before = await jobs.async_get_recap(key)
    assert before.version == 1
    entered, release = asyncio.Event(), asyncio.Event()
    original = jobs._storage.save

    async def save(recap):
        entered.set()
        await release.wait()
        await original(recap)

    with patch.object(jobs._storage, "save", side_effect=save):
        second = jobs.async_start(key)
        await asyncio.wait_for(entered.wait(), 3)
        assert second.publishing
        assert not second.as_dict()["can_cancel"]
        assert not jobs.async_cancel(key, second.id)
        assert (await jobs.async_get_recap(key)).version == 1
        jobs._task.cancel()
        await asyncio.sleep(0)
        assert jobs.running is second
        release.set()
        await jobs.async_wait_stopped()
    assert second.state is JobState.READY
    assert second.progress == 1
    assert (await jobs.async_get_recap(key)).version == 2
    assert before.version == 1


async def test_cancelled_regeneration_keeps_the_previous_immutable_recap(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    blocked_job.set()
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    previous = (await jobs.async_get_recap(key)).as_dict()
    blocked_job.clear()
    job = jobs.async_start(key)
    await hass.async_block_till_done()
    jobs.async_cancel(key, job.id)
    await jobs.async_wait_stopped()
    assert job.state is JobState.CANCELLED
    assert (await jobs.async_get_recap(key)).as_dict() == previous


async def test_unloading_rejects_new_jobs_even_after_current_work_stops(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    jobs.async_prepare_stop()
    await jobs.async_wait_stopped()
    with pytest.raises(AlreadyRunningError):
        jobs.async_start(RecapKey("home", 2025))


async def test_join_consumes_worker_failure_when_cancellation_wins(hass: HomeAssistant) -> None:
    future = hass.loop.create_future()
    task = asyncio.create_task(async_join(future))
    await asyncio.sleep(0)
    task.cancel()
    await asyncio.sleep(0)
    future.set_exception(RuntimeError("PRIVATE_WORKER_PAYLOAD"))
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not future.cancelled()


async def test_websocket_stop_authorization_attempt_identity_and_subscription(
    *,
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    hass_read_only_user: User,
    hass_admin_user: User,
    blocked_job: asyncio.Event,
) -> None:
    user = await hass_ws_client(hass, hass_read_only_access_token)
    admin = await hass_ws_client(hass)
    observer = await hass_ws_client(hass, hass_read_only_access_token)
    await _call(observer, type="ha_wrapped/subscribe")
    response = await _call(user, type="ha_wrapped/generate", scope="user", year=2025)
    job = response["result"]["job"]
    foreign = await _call(
        user,
        type="ha_wrapped/cancel",
        scope="user",
        year=2025,
        user_id=hass_admin_user.id,
        job_id=job["job_id"],
    )
    assert foreign["error"]["code"] == "unauthorized"
    home = await _call(
        user, type="ha_wrapped/cancel", scope="home", year=2025, job_id=job["job_id"]
    )
    assert home["error"]["code"] == "unauthorized"
    # An administrator still needs the explicit cross-user grant for personal jobs.
    other = await _call(
        admin,
        type="ha_wrapped/cancel",
        scope="user",
        year=2025,
        user_id=hass_read_only_user.id,
        job_id=job["job_id"],
    )
    assert other["error"]["code"] == "unauthorized"
    stale = await _call(
        user, type="ha_wrapped/cancel", scope="user", year=2025, job_id="old-attempt"
    )
    assert stale["success"]
    assert not stale["result"]["cancel_requested"]
    stopped = await _call(
        user, type="ha_wrapped/cancel", scope="user", year=2025, job_id=job["job_id"]
    )
    assert stopped["result"]["cancel_requested"]
    while True:
        message = await observer.receive_json()
        current = message["event"]["job"]
        if current["state"] == "cancelled":
            assert current["job_id"] == job["job_id"]
            assert current["cancel_requested"]
            break
    invalid = await _call(
        user, type="ha_wrapped/cancel", scope="user", year=1900, job_id=job["job_id"]
    )
    assert invalid["error"]["code"] == "invalid_format"


async def test_live_work_units_and_subscriber_failure_do_not_corrupt_jobs(
    hass: HomeAssistant, setup_integration: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    jobs = setup_integration.runtime_data.jobs
    seen = []
    jobs.async_subscribe(lambda job: seen.append(job.as_dict()))

    def broken(_job):
        raise ValueError("PRIVATE_SUBSCRIBER_PAYLOAD")

    stop = jobs.async_subscribe(broken)
    job = jobs.async_start(RecapKey("home", 2025))
    await hass.async_block_till_done(wait_background_tasks=True)
    stop()
    assert job.state is JobState.READY
    assert job.work_units > 0
    assert any(item["work_units"] > 0 and item["state"] == "generating" for item in seen)
    assert "PRIVATE_SUBSCRIBER_PAYLOAD" not in caplog.text


async def test_worker_context_observes_stop_before_starting_another_query(
    hass: HomeAssistant,
) -> None:
    signal = Event()
    reached, release = Event(), Event()
    queries = []

    def worker() -> None:
        queries.append("first")
        reached.set()
        assert release.wait(5)
        work_checkpoint()
        queries.append("second")

    token = cancel_signal.set(signal)
    try:
        task = asyncio.create_task(async_worker(hass, worker))
        assert await hass.async_add_executor_job(reached.wait, 3)
        signal.set()
        release.set()
        with pytest.raises(WorkCancelledError):
            await task
    finally:
        release.set()
        cancel_signal.reset(token)
    assert queries == ["first"]


async def test_unchanged_preferences_do_not_cancel_an_unrelated_running_job(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_read_only_user: User,
    blocked_job: asyncio.Event,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    job = jobs.async_start(RecapKey("home", 2025))
    await hass.async_block_till_done()
    await jobs.async_set_opt_out(hass_read_only_user.id, False)
    await jobs.async_set_sources(hass_read_only_user.id, PersonalSources())
    assert jobs.running is job
    assert not job.cancel_requested
    assert jobs.privacy.revision == 0
    jobs.async_cancel(job.key, job.id)
    await jobs.async_wait_stopped()


async def test_entry_unload_waits_for_a_real_worker_before_removing_runtime(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered, release, finished = Event(), Event(), Event()
    stopping = asyncio.Event()
    original = jobs.async_prepare_stop

    def work() -> None:
        entered.set()
        assert release.wait(5)
        finished.set()

    async def build(self, job):
        await async_worker(hass, work)
        raise AssertionError("Cancelled worker must not resume generation")

    def prepare_stop() -> None:
        original()
        stopping.set()

    with (
        patch.object(JobManager, "_async_build", build),
        patch.object(jobs, "async_prepare_stop", side_effect=prepare_stop),
    ):
        job = jobs.async_start(RecapKey("home", 2025))
        assert await hass.async_add_executor_job(entered.wait, 3)
        unload = asyncio.create_task(hass.config_entries.async_unload(setup_integration.entry_id))
        try:
            await asyncio.wait_for(stopping.wait(), 3)
            assert not unload.done()
            assert not finished.is_set()
            assert jobs.running is job
            with pytest.raises(AlreadyRunningError):
                jobs.async_start(RecapKey("home", 2024))
        finally:
            release.set()
        assert await unload
    assert finished.is_set()
    assert job.state is JobState.CANCELLED
    assert jobs.running is None
