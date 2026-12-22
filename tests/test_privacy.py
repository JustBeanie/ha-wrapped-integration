"""Consent persistence, provider exclusions, cache revocation and publication races."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from functools import partial
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from homeassistant.auth.models import User
from homeassistant.components.recorder import Recorder
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped.const import CONF_EXCLUDED_ENTITIES
from custom_components.ha_wrapped.engine.runner import year_period
from custom_components.ha_wrapped.engine.types import Inputs, PeriodContext
from custom_components.ha_wrapped.insights.home import self_sufficiency
from custom_components.ha_wrapped.models import JobManager, JobState, Recap, RecapKey, Settings
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.privacy import PersonalSources, PrivacyPreferences
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.home import (
    EnergyProvider,
    RegistryProvider,
    SystemProvider,
    UserProvider,
)
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.storage import RecapStorage
from tools.fixtures.generate import seed_database


async def call(client: Any, **message: Any) -> dict[str, Any]:
    """Consume asynchronous invalidation events while waiting for this request's result."""
    await client.send_json_auto_id(message)
    while True:
        result = await client.receive_json()
        if result["type"] == "result":
            return result  # type: ignore[no-any-return]


async def test_own_opt_out_persists_and_revokes_recaps(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    client = await hass_ws_client(hass)
    started = await call(client, type="ha_wrapped/generate", scope="user", year=2025)
    user_id = started["result"]["job"]["user_id"]
    await hass.async_block_till_done(wait_background_tasks=True)
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, user_id)
    assert await jobs.async_get_recap(key) is not None
    assert (await call(client, type="ha_wrapped/privacy/set", opted_out=True))["success"]
    info = (await call(client, type="ha_wrapped/info"))["result"]
    assert info["user_opted_out"]
    assert not info["has_user_wrapped"]
    assert not info["user_excluded_by_admin"]  # A personal opt-out is not the admin's list.
    assert info["privacy_revision"] == 1
    for command in ("ha_wrapped/recap/get", "ha_wrapped/generate"):
        assert not (await call(client, type=command, scope="user", year=2025))["success"]
    assert await jobs._storage.get(key) is None
    reloaded = JobManager(hass, setup_integration)
    await reloaded.privacy.async_load()
    assert user_id in reloaded.settings.excluded_users
    with pytest.raises(PermissionDeniedError):
        await reloaded.async_get_recap(key)
    await call(client, type="ha_wrapped/privacy/set", opted_out=False)
    assert not (await call(client, type="ha_wrapped/info"))["result"]["user_opted_out"]
    assert await jobs.async_get_recap(key) is None  # Opting back in cannot restore deleted copies.
    assert not (
        await call(client, type="ha_wrapped/privacy/set", opted_out=True, user_id="another")
    )["success"]


async def test_home_cache_invalidation_preserves_versions(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (await jobs.async_get_recap(key)).version == 1
    hass.config_entries.async_update_entry(
        setup_integration,
        options={**setup_integration.options, CONF_EXCLUDED_ENTITIES: ["light.private"]},
    )
    await hass.async_block_till_done()
    assert await jobs.async_get_recap(key) is None
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (await jobs.async_get_recap(key)).version == 2


async def test_opt_out_during_generation_cancels_publication(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    blocked_job: asyncio.Event,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_admin_user.id)
    job = jobs.async_start(key)
    await hass.async_block_till_done()
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    blocked_job.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.CANCELLED
    assert await jobs._storage.get(key) is None


async def test_opt_out_serializes_with_storage_publication(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_admin_user.id)
    saving, release, committed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    save, set_preference = RecapStorage.save, PrivacyPreferences.async_set

    async def blocked_save(self: RecapStorage, recap: Recap) -> None:
        saving.set()
        await release.wait()
        await save(self, recap)

    async def observe_commit(self: PrivacyPreferences, user_id: str, opted_out: bool) -> None:
        await set_preference(self, user_id, opted_out)
        committed.set()

    with (
        patch.object(RecapStorage, "save", blocked_save),
        patch.object(PrivacyPreferences, "async_set", observe_commit),
    ):
        job = jobs.async_start(key)
        await saving.wait()
        opt_out = hass.async_create_task(jobs.async_set_opt_out(hass_admin_user.id, True))
        await committed.wait()
        with pytest.raises(PermissionDeniedError):
            await jobs.async_get_recap(key)
        release.set()
        await opt_out
        await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.CANCELLED
    assert await jobs._storage.get(key) is None


async def test_failed_preference_write_and_cleanup_remain_safe(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    client = await hass_ws_client(hass)
    jobs = setup_integration.runtime_data.jobs
    with patch.object(jobs.privacy._store, "async_save", AsyncMock(side_effect=OSError)):
        assert not (await call(client, type="ha_wrapped/privacy/set", opted_out=True))["success"]
    assert not (await call(client, type="ha_wrapped/info"))["result"]["user_opted_out"]
    with patch.object(RecapStorage, "purge_user", side_effect=OSError):
        assert not (await call(client, type="ha_wrapped/privacy/set", opted_out=True))["success"]
    assert (await call(client, type="ha_wrapped/info"))["result"]["user_opted_out"]
    revision = jobs.privacy.revision
    assert (await call(client, type="ha_wrapped/privacy/set", opted_out=True))["success"]
    assert jobs.privacy.revision == revision  # A cleanup retry is not another consent change.


async def test_purge_all_personal_periods_only(hass: HomeAssistant) -> None:
    storage = RecapStorage(hass, "privacy-fixture")
    keys = [
        RecapKey("user", 2025, "a"),
        RecapKey("user", 2025, "a", month=2),
        RecapKey("user", 2024, "a"),
        RecapKey("user", 2025, "b"),
        RecapKey("home", 2025),
    ]
    for key in keys:
        await storage.save(Recap(key, datetime(2026, 1, 1, tzinfo=UTC), 1))
    await storage.purge_user("a")
    assert all([await storage.get(key) is None for key in keys[:3]])
    assert await storage.get(keys[3]) is not None
    assert await storage.get(keys[4]) is not None


async def test_statistics_excluded_before_query(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_database, recorder_mock.engine, days=1))
    ctx = PeriodContext(year_period(2025, ZoneInfo("UTC")), Inputs())
    await StatisticsProvider(hass, SourcePolicy(patterns=("sensor.grid",))).collect(ctx)
    assert ctx.inputs.statistics
    assert "sensor.grid" not in ctx.inputs.statistics
    personal = PeriodContext(ctx.period, Inputs(), "user", "someone")
    for provider in (
        RegistryProvider(hass),
        EnergyProvider(hass),
        UserProvider(hass),
        SystemProvider(hass),
        StatisticsProvider(hass),
    ):
        with pytest.raises(PermissionDeniedError):
            await provider.collect(personal)


async def test_historical_statistics_with_opt_out_keep_only_proven_energy(
    hass: HomeAssistant,
    recorder_mock: Recorder,
) -> None:
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_database, recorder_mock.engine, days=1))
    ctx = PeriodContext(year_period(2025, ZoneInfo("UTC")), Inputs())
    ctx.inputs.energy = {"import": ("sensor.grid",)}
    await StatisticsProvider(
        hass, SourcePolicy(excluded_users=frozenset({"private-owner"}))
    ).collect(ctx)
    assert set(ctx.inputs.statistics) == {"sensor.grid"}
    assert "ownership metadata" in ctx.inputs.unavailable["S1.privacy"]


async def test_excluded_energy_group_cannot_become_partial_total(hass: HomeAssistant) -> None:
    prefs = {
        "energy_sources": [
            {
                "type": "grid",
                "flow_from": [{"stat_energy_from": "grid"}],
                "flow_to": [{"stat_energy_to": "export"}],
            },
            {"type": "solar", "stat_energy_from": "solar"},
            {"type": "battery", "stat_energy_from": "discharge", "stat_energy_to": "charge"},
        ],
        "device_consumption": [],
    }
    hass.config.components.add("energy")
    with patch(
        "custom_components.ha_wrapped.providers.home.async_get_energy_manager",
        return_value=SimpleNamespace(data=prefs),
    ):
        ctx = PeriodContext(year_period(2025, ZoneInfo("UTC")), Inputs())
        await EnergyProvider(hass, SourcePolicy(patterns=("discharge",))).collect(ctx)
    assert ctx.inputs.energy["battery"] == ()
    assert "battery" in ctx.inputs.incomplete_energy
    assert all("discharge" not in ids for ids in ctx.inputs.energy.values())
    assert self_sufficiency(ctx) == []


async def test_ownership_change_invalidates_saved_home_recap(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
) -> None:
    phone = MockConfigEntry(domain="mobile_app", data={"user_id": hass_admin_user.id})
    phone.add_to_hass(hass)
    er.async_get(hass).async_get_or_create("sensor", "mobile_app", "owned", config_entry=phone)
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await jobs.async_get_recap(key) is not None
    hass.config_entries.async_update_entry(phone, data={"user_id": hass_read_only_user.id})
    assert await jobs.async_get_recap(key) is None


async def test_visibility_is_rechecked_after_storage_await(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    jobs.async_start(RecapKey("home", 2025))
    await hass.async_block_till_done(wait_background_tasks=True)
    jobs.recaps.clear()
    original_options = dict(setup_integration.options)
    hass.config_entries.async_update_entry(
        setup_integration, options={**original_options, "home_wrapped_visibility": "everyone"}
    )
    await hass.async_block_till_done()
    client = await hass_ws_client(hass, hass_read_only_access_token)
    loading, release = asyncio.Event(), asyncio.Event()
    get = RecapStorage.get

    async def blocked(self: RecapStorage, key: RecapKey) -> Recap | None:
        loading.set()
        await release.wait()
        return await get(self, key)

    with patch.object(RecapStorage, "get", blocked):
        await client.send_json_auto_id(
            {"type": "ha_wrapped/recap/get", "scope": "home", "year": 2025}
        )
        await loading.wait()
        hass.config_entries.async_update_entry(setup_integration, options=original_options)
        release.set()
        result = await client.receive_json()
    assert not result["success"]
    assert result["error"]["code"] == "unauthorized"


async def test_preferences_require_loaded_integration_and_eligible_user(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: User,
) -> None:
    client = await hass_ws_client(hass)
    hass_admin_user.is_active = False
    assert not (await call(client, type="ha_wrapped/privacy/set", opted_out=True))["success"]
    hass_admin_user.is_active = True
    await hass.config_entries.async_unload(setup_integration.entry_id)
    result = await call(client, type="ha_wrapped/privacy/set", opted_out=True)
    assert result["error"]["code"] == "not_loaded"


def test_source_exclusions_carry_every_exclusion() -> None:
    settings = Settings(
        home_visible_to_everyone=True,
        admins_can_view_user_wrapped=False,
        excluded_users=frozenset({"user"}),
        excluded_entities=("light.private",),
        excluded_areas=frozenset({"bedroom"}),
    )
    assert settings.source_exclusions == {
        "excluded_users": frozenset({"user"}),
        "excluded_entities": ("light.private",),
        "excluded_areas": frozenset({"bedroom"}),
    }


async def test_new_phone_sensor_keeps_every_saved_recap(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    phone = MockConfigEntry(domain="mobile_app", data={"user_id": hass_admin_user.id})
    phone.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", "mobile_app", "battery", config_entry=phone)
    jobs = setup_integration.runtime_data.jobs
    keys = [RecapKey("home", 2025), RecapKey("user", 2025, hass_admin_user.id)]
    for key in keys:
        jobs.async_start(key)
        await hass.async_block_till_done(wait_background_tasks=True)
    registry.async_get_or_create("sensor", "mobile_app", "steps", config_entry=phone)
    for key in keys:
        assert await jobs.async_get_recap(key) is not None
    # Losing the owner is a consent change, not sensor churn.
    hass.config_entries.async_update_entry(phone, data={})
    for key in keys:
        assert await jobs.async_get_recap(key) is None


async def test_recaps_saved_by_older_versions_stay_readable_until_sources_change(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_admin_user.id)
    _, legacy = await jobs._async_privacy_tokens(key)
    assert legacy is not None
    await jobs._storage.save(Recap(key, datetime.now(UTC), 1, privacy_token=legacy))
    assert await jobs.async_get_recap(key) is not None
    await jobs.async_set_sources(hass_admin_user.id, PersonalSources(("calendar.mine",)))
    assert await jobs.async_get_recap(key) is None
    # Going back to the same selection still doesn't bring the old recap back.
    await jobs.async_set_sources(hass_admin_user.id, PersonalSources())
    assert await jobs.async_get_recap(key) is None
    reloaded = PrivacyPreferences(hass, setup_integration.entry_id)
    await reloaded.async_load()
    assert reloaded.source_revisions == {hass_admin_user.id: 2}


async def test_another_users_source_change_does_not_stop_a_running_job(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    hass_read_only_user: User,
    blocked_job: asyncio.Event,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    job = jobs.async_start(RecapKey("user", 2025, hass_admin_user.id))
    await hass.async_block_till_done()
    await jobs.async_set_sources(hass_read_only_user.id, PersonalSources(("calendar.theirs",)))
    blocked_job.set()
    await jobs.async_wait_stopped()
    assert job.state is JobState.READY


async def test_opt_out_erases_the_rest_when_one_store_fails(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_admin_user: User
) -> None:
    jobs = setup_integration.runtime_data.jobs
    with (
        patch.object(jobs.observation_storage, "purge_user", side_effect=KeyError("years")),
        patch.object(jobs.media, "async_purge", AsyncMock()) as media,
        patch.object(jobs.checkpoint_storage, "remove", AsyncMock()) as checkpoints,
        pytest.raises(OSError, match="retry"),
    ):
        await jobs.async_set_opt_out(hass_admin_user.id, True)
    media.assert_awaited_once_with(user_id=hass_admin_user.id)
    checkpoints.assert_awaited_once()
    assert hass_admin_user.id in jobs.privacy.opted_out
