"""Real Store write failures must not become successful recap or consent commits."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from homeassistant.auth.models import User
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util.file import WriteError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped import storage_helpers
from custom_components.ha_wrapped.const import ENGINE_REVISION
from custom_components.ha_wrapped.models import JobState, RecapKey
from custom_components.ha_wrapped.observation_storage import ObservationStorage
from custom_components.ha_wrapped.privacy import PrivacyPreferences
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from custom_components.ha_wrapped.storage import MAX_RECAP_VERSIONS, RecapStorage
from custom_components.ha_wrapped.storage_helpers import VerifiedStore


async def test_recap_does_not_report_ready_after_a_real_suppressed_write_failure(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    before = (await jobs.async_get_recap(key)).as_dict()
    original = Store._async_write_data

    async def fail_payload(store, data):
        if store.key.endswith("2025.recaps"):
            raise WriteError("simulated disk failure")
        await original(store, data)

    with patch.object(Store, "_async_write_data", fail_payload):
        job = jobs.async_start(key)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.ERROR
    assert (await jobs.async_get_recap(key)).as_dict() == before
    assert (await RecapStorage(hass, setup_integration.entry_id).get(key)).as_dict() == before


async def test_opt_out_does_not_acknowledge_a_real_suppressed_write_failure(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    original = Store._async_write_data

    async def fail_privacy(store, data):
        if store.key.endswith("/privacy"):
            raise WriteError("simulated disk failure")
        await original(store, data)

    with (
        patch.object(Store, "_async_write_data", fail_privacy),
        pytest.raises(OSError, match="verified"),
    ):
        await setup_integration.runtime_data.jobs.async_set_opt_out(hass_read_only_user.id, True)
    assert hass_read_only_user.id not in setup_integration.runtime_data.jobs.privacy.opted_out
    reloaded = PrivacyPreferences(hass, setup_integration.entry_id)
    await reloaded.async_load()
    assert hass_read_only_user.id not in reloaded.opted_out
    assert reloaded.revision == 0


@pytest.mark.parametrize("stage", ["index", "payload"])
async def test_daily_failed_writes_stay_retryable_without_false_saved_data(
    stage: str, hass: HomeAssistant
) -> None:
    storage = RollupStorage(hass, "verified-daily")
    original = Store._async_write_data
    failed_key = storage._index.key if stage == "index" else storage._store("2025-01-01").key

    async def fail(store, data):
        if store.key == failed_key:
            raise WriteError("simulated disk failure")
        await original(store, data)

    data = {"timezone": "UTC", "entities": {}}
    with (
        patch.object(Store, "_async_write_data", fail),
        pytest.raises(OSError, match="verified"),
    ):
        await storage.put("2025-01-01", data)
    reloaded = RollupStorage(hass, "verified-daily")
    assert await reloaded.get("2025-01-01", "UTC") is None
    assert bool(await reloaded.dates()) == (stage == "payload")
    await reloaded.put("2025-01-01", data)
    assert await RollupStorage(hass, "verified-daily").get("2025-01-01", "UTC") == data


@pytest.mark.parametrize("stage", ["year", "ack"])
async def test_observation_write_ahead_recovers_real_suppressed_commit_failures(
    stage: str, hass: HomeAssistant
) -> None:
    storage = ObservationStorage(hass, "verified-observations")
    when = datetime(2025, 1, 1, tzinfo=UTC)
    await storage.start("2026.1.0", when)
    original = Store._async_write_data

    async def fail(store, data):
        if (stage == "year" and store.key.endswith("/observations/2025")) or (
            stage == "ack" and store.key.endswith("/index") and data["data"].get("pending") is None
        ):
            raise WriteError("simulated disk failure")
        await original(store, data)

    with (
        patch.object(Store, "_async_write_data", fail),
        pytest.raises(OSError, match="verified"),
    ):
        await storage.start("2026.2.0", when + timedelta(days=1))
    reloaded = ObservationStorage(hass, "verified-observations")
    await reloaded.start("2026.2.0", when + timedelta(days=2))
    baseline, events = await reloaded.read(when, when + timedelta(days=3))
    assert baseline == when.isoformat()
    assert len(events) == 1
    assert len(events[0]["versions"]) == 1
    assert events[0]["versions"][0]["when"] == (when + timedelta(days=1)).isoformat()


async def test_cancelled_opt_out_request_finishes_persistent_cleanup(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    entered, release, removed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original = jobs.checkpoint_storage.remove

    async def hold(_user_id):
        entered.set()
        await release.wait()

    async def remove():
        await original()
        removed.set()

    with (
        patch.object(jobs.rollup_storage, "purge_user", side_effect=hold),
        patch.object(jobs.checkpoint_storage, "remove", side_effect=remove),
    ):
        request = asyncio.create_task(jobs.async_set_opt_out(hass_read_only_user.id, True))
        await entered.wait()
        request.cancel()
        await asyncio.sleep(0)
        assert not request.done()
        assert hass_read_only_user.id in jobs.privacy.opted_out
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await request
    assert removed.is_set()
    reloaded = PrivacyPreferences(hass, setup_integration.entry_id)
    await reloaded.async_load()
    assert hass_read_only_user.id in reloaded.opted_out


async def test_verified_store_compares_json_values_after_normalizing_tuples(
    hass: HomeAssistant,
) -> None:
    store = VerifiedStore(hass, 1, "ha_wrapped/json-normalization")
    await store.async_save({"values": (1, 2, 3)})
    assert await Store(hass, 1, store.key).async_load() == {"values": [1, 2, 3]}


async def test_verified_store_refuses_a_write_when_shutdown_starts_during_normalization(
    hass: HomeAssistant,
) -> None:
    store = VerifiedStore(hass, 1, "ha_wrapped/shutdown-race")
    normalized = storage_helpers._normalized

    async def stop() -> None:
        hass.set_state(CoreState.stopping)

    def shutdown_meanwhile(data: object) -> object:
        # Shutdown begins on the event loop while the executor normalizes the payload.
        asyncio.run_coroutine_threadsafe(stop(), hass.loop).result(5)
        return normalized(data)

    try:
        with (
            patch.object(storage_helpers, "_normalized", shutdown_meanwhile),
            pytest.raises(OSError, match="stopped during shutdown"),
        ):
            await store.async_save({"value": 1})
    finally:
        hass.set_state(CoreState.running)
    assert await Store(hass, 1, store.key).async_load() is None


async def test_recaps_carry_the_engine_revision(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """New recaps store the revision; recaps saved before it existed read as revision 0."""
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    storage = RecapStorage(hass, setup_integration.entry_id)
    recap = await storage.get(key)
    assert recap.as_dict()["engine"] == ENGINE_REVISION
    for item in await storage._load_year(2025):
        item.pop("engine", None)
    assert (await storage._get(key)).engine == 0


async def test_regenerating_keeps_only_the_newest_versions(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """Each regeneration appends a version; older ones beyond the limit are pruned."""
    jobs = setup_integration.runtime_data.jobs
    key, other = RecapKey("home", 2025), RecapKey("home", 2025, month=3)
    jobs.async_start(other)
    await hass.async_block_till_done(wait_background_tasks=True)
    for _ in range(MAX_RECAP_VERSIONS + 2):
        jobs.async_start(key)
        await hass.async_block_till_done(wait_background_tasks=True)
    storage = RecapStorage(hass, setup_integration.entry_id)
    items = await storage._load_year(2025)
    kept = sorted(item["version"] for item in items if "month" not in item)
    assert kept == list(range(3, MAX_RECAP_VERSIONS + 3))
    assert [item["version"] for item in items if item.get("month") == 3] == [1]
    assert (await storage.get(key)).version == MAX_RECAP_VERSIONS + 2
