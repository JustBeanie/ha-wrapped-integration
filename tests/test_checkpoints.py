"""Interrupted statistics resume without changing arithmetic, consent or recap versions."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
import json
from threading import Event
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.models import User
from homeassistant.components.recorder import Recorder
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.checkpoints import (
    MAX_ATTEMPTS,
    CheckpointSession,
    CheckpointStorage,
    digest,
)
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext, Statistic
from custom_components.ha_wrapped.models import JobState, RecapKey
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.providers.statistics_checkpoints import encode, months, restore
from custom_components.ha_wrapped.work import work_checkpoint
from tools.fixtures.generate import seed_database

START = datetime(2025, 1, 31, 23, tzinfo=UTC)
FEBRUARY = datetime(2025, 2, 1, tzinfo=UTC)


def session(storage: CheckpointStorage, *, version: int = 1, policy_revision: str = "policy"):
    return CheckpointSession(
        storage=storage,
        key=RecapKey("home", 2025).as_dict(),
        privacy_token=policy_revision,
        version=version,
        publication_lock=asyncio.Lock(),
        guard=AsyncMock(),
    )


def selected(name: str = "Current label") -> dict[str, Statistic]:
    return {
        "sensor.meter": Statistic("sensor.meter", name, "kWh", "energy"),
        "sensor.battery": Statistic("sensor.battery", name, "%", "battery"),
    }


async def test_sparse_month_restart_keeps_counter_baselines_and_adjacent_battery_hours(
    hass: HomeAssistant,
) -> None:
    storage = CheckpointStorage(hass, "sparse-months")
    period = Period(START, FEBRUARY + timedelta(hours=2))
    rows = {
        "sensor.meter": [
            {"start": (START - timedelta(hours=1)).timestamp(), "sum": 10},
            {"start": START.timestamp(), "sum": 12},
            {"start": (FEBRUARY + timedelta(hours=1)).timestamp(), "sum": 20},
        ],
        "sensor.battery": [
            {"start": START.timestamp(), "mean": 10},
            {"start": FEBRUARY.timestamp(), "mean": 60},
        ],
    }
    calls = []
    interrupt = True

    def read(_hass, start, end, ids, *_args):
        calls.append(start)
        if interrupt and start >= FEBRUARY:
            raise RuntimeError("Simulated process interruption")
        return {
            sid: [row for row in rows[sid] if start.timestamp() <= row["start"] < end.timestamp()]
            for sid in ids
        }

    fingerprints = {sid: [stat.kind, stat.unit] for sid, stat in selected().items()}
    with patch(
        "custom_components.ha_wrapped.providers.statistics.recorder_statistics.statistics_during_period",
        side_effect=read,
    ):
        provider = StatisticsProvider(hass, checkpoints=session(storage))
        with pytest.raises(RuntimeError, match="interruption"):
            await provider._collect(PeriodContext(period, Inputs()), selected(), fingerprints)
        saved = await storage.get(provider.checkpoints.attempt, "S1", "2025-01")
        assert "Current label" not in json.dumps(saved)
        assert saved["sensor.meter"]["data"]["previous_sum"] == 12
        interrupt = False
        calls.clear()
        # New store/session/provider instances model a process reload, not an in-memory hit.
        resumed = selected("Renamed after restart")
        new = StatisticsProvider(
            hass, checkpoints=session(CheckpointStorage(hass, "sparse-months"))
        )
        await new._collect(PeriodContext(period, Inputs()), resumed, fingerprints)
        assert calls == [FEBRUARY]
        assert resumed["sensor.meter"].total == 10
        assert resumed["sensor.meter"].months == {"2025-01": 2, "2025-02": 8}
        assert resumed["sensor.meter"].samples == 2
        assert resumed["sensor.meter"].name == "Renamed after restart"
        assert resumed["sensor.battery"].battery_rises == 1
        calls.clear()
        fresh = selected()
        await StatisticsProvider(hass, checkpoints=session(storage, version=2))._collect(
            PeriodContext(period, Inputs()), fresh, fingerprints
        )
        assert calls == [START - timedelta(hours=1), FEBRUARY]
        assert encode(fresh["sensor.meter"]) == encode(resumed["sensor.meter"])
        # An earlier corrected reduction invalidates dependent later-month prefixes.
        saved["sensor.meter"]["data"]["total"] = 888  # Valid JSON, invalid integrity digest.
        await storage.put(new.checkpoints.attempt, "S1", "2025-01", saved)
        rows["sensor.meter"][1]["sum"] = 15
        calls.clear()
        corrected = selected()
        await new._collect(PeriodContext(period, Inputs()), corrected, fingerprints)
        assert calls == [START - timedelta(hours=1), FEBRUARY]
        assert corrected["sensor.meter"].months == {"2025-01": 5, "2025-02": 5}


async def test_cancel_reload_and_resume_through_production_generation(
    hass: HomeAssistant, recorder_mock: Recorder, setup_integration: MockConfigEntry
) -> None:
    await hass.config.async_set_time_zone("UTC")
    await recorder_mock.async_add_executor_job(
        partial(seed_database, recorder_mock.engine, days=60)
    )
    jobs = setup_integration.runtime_data.jobs
    entered, release = Event(), Event()
    reduce = StatisticsProvider._reduce

    def hold(self, ctx, batch, start, end):
        if start >= FEBRUARY:
            entered.set()
            assert release.wait(8)
            work_checkpoint()
        reduce(self, ctx, batch, start, end)

    key = RecapKey("home", 2025)
    with patch.object(StatisticsProvider, "_reduce", hold):
        job = jobs.async_start(key)
        assert await hass.async_add_executor_job(entered.wait, 6)
        try:
            assert jobs.async_cancel(key, job.id)
        finally:
            release.set()
        await jobs.async_wait_stopped()
    assert job.state is JobState.CANCELLED
    assert await jobs.async_get_recap(key) is None
    assert await jobs.checkpoint_storage.index.async_load()
    await hass.config_entries.async_reload(setup_integration.entry_id)
    jobs = setup_integration.runtime_data.jobs
    calls = []

    def track(self, ctx, batch, start, end):
        calls.append(start)
        reduce(self, ctx, batch, start, end)

    with patch.object(StatisticsProvider, "_reduce", track):
        resumed = jobs.async_start(key)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert resumed.state is JobState.READY
        assert min(calls) == FEBRUARY
        recap = await jobs.async_get_recap(key)
        assert recap.version == 1
        grid = next(
            card["fact"]
            for card in recap.cards
            if card.get("fact", {}).get("subject") == "sensor.grid"
        )
        assert grid["value"] == 60 * 24
        calls.clear()
        regenerated = jobs.async_start(key)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert regenerated.state is JobState.READY
        assert min(calls) == datetime(2024, 12, 31, 23, tzinfo=UTC)
        assert (await jobs.async_get_recap(key)).version == 2


async def test_opt_out_waits_for_checkpoint_write_and_erases_all_attempts(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    token = await jobs._async_privacy_token(key)
    cache = CheckpointSession(
        storage=jobs.checkpoint_storage,
        key=key.as_dict(),
        privacy_token=token,
        version=1,
        publication_lock=jobs.publication_lock,
        guard=lambda: jobs._async_check_privacy(key, token),
    )
    entered, release = asyncio.Event(), asyncio.Event()
    original = jobs.checkpoint_storage.put

    async def write(*args):
        entered.set()
        await release.wait()
        await original(*args)

    with patch.object(jobs.checkpoint_storage, "put", side_effect=write):
        writer = asyncio.create_task(cache.put("S1", "2025-01", {"sensor.private": {}}))
        await entered.wait()
        writer.cancel()
        cleanup = asyncio.create_task(jobs.async_set_opt_out(hass_read_only_user.id, True))
        await hass.async_block_till_done()
        assert not cleanup.done()
        assert jobs.publication_lock.locked()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await writer
        await cleanup
    assert await jobs.checkpoint_storage.get(cache.attempt, "S1", "2025-01") == {}
    assert not await CheckpointStorage(hass, setup_integration.entry_id).index.async_load()
    with pytest.raises(PermissionDeniedError):
        await cache.put("S1", "2025-02", {})


async def test_checkpoint_bounds_eviction_index_first_failure_and_removal(
    hass: HomeAssistant,
) -> None:
    storage = CheckpointStorage(hass, "bounded")
    for version in range(MAX_ATTEMPTS + 1):
        await storage.put(digest(version), "S1", "2025-01", {"entity": {"version": version}})
    assert len(await storage.index.async_load()) == MAX_ATTEMPTS
    assert await storage.get(digest(0), "S1", "2025-01") == {}
    assert await CheckpointStorage(hass, "bounded").get(digest(MAX_ATTEMPTS), "S1", "2025-01")
    missing = storage._store(digest("failed"), "S1", "2025-02")
    with (
        patch.object(storage, "_store", return_value=missing),
        patch.object(missing, "async_save", side_effect=OSError("No space")),
        pytest.raises(OSError, match="No space"),
    ):
        await storage.put(digest("failed"), "S1", "2025-02", {})
    assert "S1/2025-02" in (await storage.index.async_load())[digest("failed")]
    await storage.remove()
    assert not await CheckpointStorage(hass, "bounded").index.async_load()
    assert await storage.get(digest(MAX_ATTEMPTS), "S1", "2025-01") == {}
    with pytest.raises(ValueError, match="key"):
        await storage.get("../../unrelated", "S1", "2025-01")
    with patch("custom_components.ha_wrapped.checkpoints.MAX_FILES", 1):
        await storage.put(digest("bound"), "S1", "2025-01", {})
        with pytest.raises(ValueError, match="file bound"):
            await storage.put(digest("bound"), "S1", "2025-02", {})
    with (
        patch("custom_components.ha_wrapped.checkpoints.MAX_ENTITIES", 1),
        pytest.raises(ValueError, match="entity bound"),
    ):
        await storage.put(digest("bound"), "S1", "2025-03", {"a": {}, "b": {}})


async def test_cache_io_errors_do_not_fail_generation_or_log_private_payloads(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    storage = CheckpointStorage(hass, "failure")
    cache = session(storage)
    with patch.object(storage, "get", side_effect=OSError("PRIVATE_PATH")):
        assert await cache.get("S1", "2025-01") == {}
    assert cache.failed
    assert await cache.get("S1", "2025-01") == {}
    await cache.put("S1", "2025-01", {})
    cache = session(storage)
    with patch.object(storage, "put", side_effect=OSError("PRIVATE_PATH")):
        await cache.put("S1", "2025-01", {})
    assert cache.failed
    assert "PRIVATE_PATH" not in caplog.text
    cache = session(storage)
    with patch.object(storage, "get", return_value=["corrupt"]):
        assert await cache.get("S1", "2025-01") == {}
    assert cache.failed
    assert session(storage, policy_revision="new-policy").attempt != session(storage).attempt
    assert session(storage, version=2).attempt != session(storage).attempt


async def test_unverified_index_write_never_publishes_an_unindexed_payload(
    hass: HomeAssistant,
) -> None:
    storage = CheckpointStorage(hass, "unverified")
    with (
        patch.object(storage.index, "_async_write_data"),
        pytest.raises(OSError, match="verified"),
    ):
        await storage.put(digest("attempt"), "S1", "2025-01", {"sensor.private": {}})
    assert await storage.get(digest("attempt"), "S1", "2025-01") == {}
    state = hass.state
    try:
        hass.state = CoreState.stopping
        with pytest.raises(OSError, match="shutdown"):
            await storage.put(digest("attempt"), "S1", "2025-01", {})
    finally:
        hass.state = state


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("samples", -1),
        ("first", "not-a-date"),
        ("first", "2025-01-01"),
        ("total", float("nan")),
        ("total", None),
        ("months", {"2025-01": -1}),
        ("months", {"bad-month": 1}),
        ("months", []),
        ("days", []),
        ("days", {"2025-13-01": [1.0, 1]}),
        ("days", {"2025-01-01": [1.0]}),
        ("days", {"2025-01-01": [float("inf"), 1]}),
        ("days", {"2025-01-01": [1.0, 0]}),
        ("days", {"2025-01-01": [1.0, 26]}),
        ("days", {"2025-01-01": [1.0, 1.5]}),
        ("days", {"2025-01-01": "20"}),
    ],
)
def test_corrupt_statistic_is_rejected_atomically(field: str, value) -> None:
    original = selected()["sensor.meter"]
    original.first = START
    raw = encode(original)
    raw[field] = value
    assert restore(original, raw) is None
    assert original.first == START
    assert original.samples == 0
    assert restore(original, {}) is None


def test_month_windows_preserve_local_dst_and_partial_periods() -> None:
    start = dt_util.parse_datetime("2025-02-14T07:00:00+00:00")
    end = dt_util.parse_datetime("2025-04-03T06:00:00+00:00")
    period = Period(start, end, ZoneInfo("America/Denver"))
    spans = list(months(period))
    assert [month for month, _, _ in spans] == ["2025-02", "2025-03", "2025-04"]
    assert spans[0][1] == start
    assert spans[-1][2] == end
    assert spans[1][2] - spans[1][1] == timedelta(days=31, hours=-1)
    assert list(months(replace(period, end=period.start))) == []


async def test_completed_entity_batch_is_reused_after_another_batch_interrupts(
    hass: HomeAssistant,
) -> None:
    storage = CheckpointStorage(hass, "entity-batches")
    period = Period(START, FEBRUARY)
    ids = [f"sensor.meter_{index:02}" for index in range(33)]
    calls = []
    interrupt = True

    def selected_batch():
        return {sid: Statistic(sid, sid, "kWh", "energy") for sid in ids}

    def read(_hass, start, end, batch, *_args):
        calls.append(set(batch))
        if interrupt and ids[-1] in batch:
            raise RuntimeError("Interrupted last batch")
        return {
            sid: [
                {"start": (START - timedelta(hours=1)).timestamp(), "sum": 10},
                {"start": START.timestamp(), "sum": 12},
            ]
            for sid in batch
        }

    fingerprints = dict.fromkeys(ids, "meter-definition")
    with patch(
        "custom_components.ha_wrapped.providers.statistics.recorder_statistics.statistics_during_period",
        side_effect=read,
    ):
        provider = StatisticsProvider(hass, checkpoints=session(storage))
        with pytest.raises(RuntimeError, match="last batch"):
            await provider._collect(PeriodContext(period, Inputs()), selected_batch(), fingerprints)
        interrupt = False
        calls.clear()
        resumed = selected_batch()
        await StatisticsProvider(hass, checkpoints=session(storage))._collect(
            PeriodContext(period, Inputs()), resumed, fingerprints
        )
    assert calls == [{ids[-1]}]
    assert all(stat.total == 2 and stat.samples == 1 for stat in resumed.values())


async def test_incomplete_month_is_read_again_when_new_hours_arrive(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(FEBRUARY + timedelta(hours=1))
    storage = CheckpointStorage(hass, "live-month")
    period = Period(START, FEBRUARY + timedelta(days=1))
    readings = [
        {"start": (START - timedelta(hours=1)).timestamp(), "sum": 10},
        {"start": START.timestamp(), "sum": 12},
        {"start": FEBRUARY.timestamp(), "sum": 14},
    ]
    calls = []

    def read(_hass, start, end, ids, *_args):
        calls.append(start)
        return {
            "sensor.meter": [
                r for r in readings if start.timestamp() <= r["start"] < end.timestamp()
            ]
        }

    def meter():
        return {"sensor.meter": selected()["sensor.meter"]}

    fingerprints = {"sensor.meter": "meter-definition"}
    with patch(
        "custom_components.ha_wrapped.providers.statistics.recorder_statistics.statistics_during_period",
        side_effect=read,
    ):
        cache = session(storage)
        await StatisticsProvider(hass, checkpoints=cache)._collect(
            PeriodContext(period, Inputs()), meter(), fingerprints
        )
        assert await storage.get(cache.attempt, "S1", "2025-02") == {}
        readings.append({"start": (FEBRUARY + timedelta(hours=1)).timestamp(), "sum": 17})
        freezer.move_to(FEBRUARY + timedelta(hours=2))
        calls.clear()
        resumed = meter()
        await StatisticsProvider(hass, checkpoints=session(storage))._collect(
            PeriodContext(period, Inputs()), resumed, fingerprints
        )
    assert calls == [FEBRUARY]
    assert resumed["sensor.meter"].total == 7


@pytest.mark.parametrize("changed", ["database", "source_metadata"])
async def test_changed_recorder_or_source_definition_does_not_reuse_old_reductions(
    changed: str, hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    storage = CheckpointStorage(hass, "source-changed")
    period = Period(START, FEBRUARY)
    definitions = dict.fromkeys(selected(), "definition")
    rows = {"sensor.meter": [{"start": START.timestamp(), "sum": 10}]}
    with patch(
        "custom_components.ha_wrapped.providers.statistics.recorder_statistics.statistics_during_period",
        return_value=rows,
    ) as read:
        provider = StatisticsProvider(hass, checkpoints=session(storage))
        await provider._collect(PeriodContext(period, Inputs()), selected(), definitions)
        read.reset_mock()
        if changed == "source_metadata":
            definitions = dict.fromkeys(definitions, "new-definition")
        recorder = SimpleNamespace(
            db_url="sqlite:///replacement" if changed == "database" else recorder_mock.db_url,
            schema_version=recorder_mock.schema_version,
        )
        with patch(
            "custom_components.ha_wrapped.providers.statistics.get_instance", return_value=recorder
        ):
            await provider._collect(PeriodContext(period, Inputs()), selected(), definitions)
        assert read.call_count == 1
