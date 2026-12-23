"""Durable daily evidence survives purge without double counting or stale privacy access."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
import json
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

from homeassistant.auth.models import User
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Events, States
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sqlalchemy import delete

from custom_components.ha_wrapped.const import CONF_ROLLUPS, DOMAIN
from custom_components.ha_wrapped.engine.types import (
    Coverage,
    Inputs,
    Period,
    PeriodContext,
    Presence,
)
from custom_components.ha_wrapped.insights.personal import my_away_time
from custom_components.ha_wrapped.models import Job, JobState, Recap, RecapKey
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.privacy import PrivacyPreferences
from custom_components.ha_wrapped.providers.access import SourcePolicy, async_source_policy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.personal import PhoneActivityProvider, PresenceProvider
from custom_components.ha_wrapped.providers.rollups import (
    SavedActivityProvider,
    SavedPersonalProvider,
    day_windows,
)
from custom_components.ha_wrapped.rollup import day_period
from custom_components.ha_wrapped.rollup_data import (
    encode,
    encode_presence,
    merge_presence,
    reduce_activity,
)
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from tests.test_activity import START, USER, activity_context, seed


def full_day(*, user_id: str | None = None) -> PeriodContext:
    return PeriodContext(
        Period(START, START + timedelta(days=1)), Inputs(), "user" if user_id else "home", user_id
    )


@pytest.fixture
async def captured(hass: HomeAssistant, recorder_mock: Recorder) -> dict:
    await seed(recorder_mock, hass)
    hass.states.async_set("person.owner", "home", {"user_id": USER, "latitude": 12.3456})
    hass.states.async_set("light.kitchen", "on")
    policy = SourcePolicy(owners={"person.owner": USER})
    ctx = full_day()
    await ActivityProvider(hass, policy, capture=True).collect(ctx)
    personal = full_day(user_id=USER)
    await PresenceProvider(hass, replace(policy, scope="user", user_id=USER)).collect(personal)
    data = encode(ctx, policy)
    data["presence"][USER] = encode_presence(personal.inputs.presence)
    return data


async def test_daily_storage_idempotence_reload_failure_and_removal(
    hass: HomeAssistant, captured: dict
) -> None:
    storage = RollupStorage(hass, "daily-storage-test")
    assert await storage.dates() == {}
    assert await storage.get("2025-01-01", "UTC") is None
    await storage.put("2025-01-01", captured)
    await storage.put("2025-01-01", captured)
    reloaded = RollupStorage(hass, "daily-storage-test")
    assert await reloaded.dates() == {"2025-01-01": "UTC"}
    assert await reloaded.get("2025-01-01", "UTC") == captured
    assert await reloaded.get("2025-01-01", "America/New_York") is None
    missing = storage._store("2025-01-02")
    with (
        patch.object(storage, "_store", return_value=missing),
        patch.object(missing, "async_save", side_effect=OSError("disk full")),
        pytest.raises(OSError, match="disk full"),
    ):
        await storage.put("2025-01-02", captured)
    assert "2025-01-02" in await storage.dates()  # Interrupted commits remain discoverable.
    assert await storage.get("2025-01-02", "UTC") is None
    assert await storage.committed("UTC") == {"2025-01-01"}  # ...and are captured again.
    await storage.put("2025-01-02", captured)
    assert await storage.get("2025-01-02", "UTC") == captured
    assert await storage.committed("UTC") == {"2025-01-01", "2025-01-02"}
    assert await storage.committed("America/New_York") == set()
    await storage.remove()
    assert await storage.dates() == {}
    assert await RollupStorage(hass, "daily-storage-test").get("2025-01-01", "UTC") is None


async def test_legacy_index_entries_are_confirmed_once(
    hass: HomeAssistant, hass_storage: dict, captured: dict
) -> None:
    key = f"{DOMAIN}/legacy-test/rollups/index"
    # Index 1.1 was written before each file, so an entry did not prove the file existed.
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"2025-01-01": "UTC", "2025-01-02": "UTC", "2025-01-03": "Europe/Paris"},
    }
    storage = RollupStorage(hass, "legacy-test")
    day_key = f"{DOMAIN}/legacy-test/rollups/2025/2025-01-01.day"
    hass_storage[day_key] = {"version": 1, "minor_version": 1, "key": day_key, "data": captured}
    assert await storage.dates() == {
        "2025-01-01": "UTC",
        "2025-01-02": "UTC",
        "2025-01-03": "Europe/Paris",
    }
    assert await storage.get("2025-01-01", "UTC") == captured
    assert await storage.committed("UTC") == {"2025-01-01"}
    loads = Mock()
    original = Store.async_load

    async def counted(self: Store) -> object:
        loads(self.key)
        return await original(self)

    with patch.object(Store, "async_load", counted):
        reloaded = RollupStorage(hass, "legacy-test")
        assert await reloaded.committed("UTC") == {"2025-01-01"}
    # Only the missing file is checked again, until catch-up captures that day.
    assert [call.args[0] for call in loads.call_args_list] == [
        key,
        f"{DOMAIN}/legacy-test/rollups/2025/2025-01-02.day",
    ]


async def test_saved_counts_and_presence_survive_real_recorder_purge(
    hass: HomeAssistant, recorder_mock: Recorder, captured: dict
) -> None:
    storage = RollupStorage(hass, "purged-recorder-test")
    await storage.put("2025-01-01", captured)
    assert recorder_mock.engine is not None

    def purge() -> None:
        with recorder_mock.engine.begin() as connection:
            connection.execute(delete(States))
            connection.execute(delete(Events))

    await recorder_mock.async_add_executor_job(purge)
    policy = SourcePolicy(owners={"person.owner": USER})
    ctx = full_day()
    with patch.object(
        ActivityProvider,
        "collect",
        side_effect=AssertionError("saved day must not query purged raw data"),
    ):
        await SavedActivityProvider(hass, policy, storage).collect(ctx)
    assert ctx.inputs.activity["light.kitchen"].changes == 7
    assert ctx.inputs.activity["light.kitchen"].causes == {
        "user": 3,
        "automation": 1,
        "device": 2,
        "unknown": 1,
    }
    assert ctx.inputs.activity_sources == ("S12",)
    assert ctx.inputs.events["homeassistant_start"] == {"homeassistant": 2}
    assert ctx.inputs.activity_coverage.fraction is None
    own_policy = replace(policy, scope="user", user_id=USER)
    personal = full_day(user_id=USER)
    with patch.object(
        PresenceProvider,
        "collect",
        side_effect=AssertionError("owned presence must use its saved day"),
    ):
        await SavedPersonalProvider(hass, own_policy, storage, "presence").collect(personal)
    # The fixture recorder stops after eight hours; no state is held through the remaining day.
    assert personal.inputs.presence.seconds == {"home": 14400, "not_home": 7200, "Work": 7200}
    assert personal.inputs.presence.longest_away == 14400
    assert personal.inputs.presence_sources == ("S12",)
    assert "latitude" not in json.dumps(captured)
    assert "context_id" not in json.dumps(captured)
    assert "12.3456" not in json.dumps(captured)


async def test_disjoint_saved_and_raw_days_and_partial_windows(
    hass: HomeAssistant, captured: dict
) -> None:
    storage = RollupStorage(hass, "disjoint-test")
    await storage.put("2025-01-01", captured)
    ctx = replace(full_day(), period=Period(START, START + timedelta(days=2)))
    original = ActivityProvider.collect
    periods: list[Period] = []

    async def observe(self: ActivityProvider, partial: PeriodContext) -> None:
        periods.append(partial.period)
        await original(self, partial)

    with patch.object(ActivityProvider, "collect", observe):
        await SavedActivityProvider(hass, SourcePolicy(), storage).collect(ctx)
    assert periods == [Period(START + timedelta(days=1), START + timedelta(days=2))]
    assert ctx.inputs.activity["light.kitchen"].changes == 7
    assert "S12" in ctx.inputs.activity_sources
    partial = activity_context()
    await SavedActivityProvider(hass, SourcePolicy(), storage).collect(partial)
    assert (
        partial.inputs.activity["light.kitchen"].changes == 6
    )  # End-at-08:00 transition excluded.
    assert "S12" not in partial.inputs.activity_sources
    with pytest.raises(PermissionDeniedError):
        await SavedActivityProvider(hass, SourcePolicy(), storage).collect(full_day(user_id=USER))


async def test_current_policies_filter_stored_actors_owners_and_entities(
    hass: HomeAssistant, captured: dict
) -> None:
    own = full_day(user_id=USER)
    own_policy = SourcePolicy(scope="user", user_id=USER, owners={"person.owner": USER})
    reduce_activity(own, captured, own_policy, {})
    assert own.inputs.activity["light.kitchen"].changes == 3
    assert own.inputs.user_action_counts == {USER: 3}
    assert not own.inputs.activity["light.kitchen"].seconds
    assert own.inputs.action_days["2025-01-01"] == (START.timestamp(), START.timestamp() + 7 * 3600)
    assert not own.inputs.events
    denied = full_day(user_id=USER)
    reduce_activity(
        denied, captured, replace(own_policy, unreadable=frozenset({"light.kitchen"})), {}
    )
    assert "light.kitchen" not in denied.inputs.activity
    excluded = full_day()
    reduce_activity(excluded, captured, SourcePolicy(excluded_users=frozenset({USER})), {})
    assert excluded.inputs.activity["light.kitchen"].changes == 3
    assert "person.owner" not in excluded.inputs.activity
    assert "S12.privacy" in excluded.inputs.unavailable
    manual = full_day()
    reduce_activity(manual, captured, SourcePolicy(), {}, manual_only=True)
    assert manual.inputs.user_action_counts == {USER: 3}
    assert not manual.inputs.activity["light.kitchen"].seconds
    assert "S4.attribution" in manual.inputs.unavailable
    storage = RollupStorage(hass, "policy-test")
    await storage.put("2025-01-01", captured)
    await SavedPersonalProvider(
        hass, replace(own_policy, scope="user", user_id="another"), storage, "presence"
    ).collect(full_day(user_id="another"))
    blocked = full_day(user_id=USER)
    await SavedPersonalProvider(
        hass, replace(own_policy, blocked=frozenset({"person.owner"})), storage, "presence"
    ).collect(blocked)
    assert blocked.inputs.presence is None


async def test_opt_out_physically_purges_its_actors_and_owned_sources(
    hass: HomeAssistant, captured: dict
) -> None:
    storage = RollupStorage(hass, "privacy-test")
    await storage.put("2025-01-01", captured)
    await storage.purge_user("unrelated")
    unrelated = await storage.get("2025-01-01", "UTC")
    assert USER in unrelated["presence"]
    await storage.purge_user(USER)
    clean = await storage.get("2025-01-01", "UTC")
    assert USER not in json.dumps(clean)
    assert "person.owner" not in clean["entities"]
    ctx = full_day()
    reduce_activity(ctx, clean, SourcePolicy(), {})
    assert (
        ctx.inputs.activity["light.kitchen"].changes == 3
    )  # Automation and device counts survive.
    assert not ctx.inputs.user_action_counts


@pytest.mark.parametrize(("day", "hours"), [(date(2025, 3, 9), 23), (date(2025, 11, 2), 25)])
def test_daily_boundaries_follow_dst(day: date, hours: int) -> None:
    period = day_period(day, ZoneInfo("America/New_York"))
    assert (period.end - period.start).total_seconds() == hours * 3600
    assert list(day_windows(period)) == [(day.isoformat(), period, True)]


def test_trip_boundaries_join_only_contiguous_known_away_observations() -> None:
    def away(day: int, *, prefix_open: bool = True, entity_id: str = "person.owner") -> Presence:
        return Presence(
            entity_id,
            {"not_home": 86400},
            away_days={f"2025-01-0{day}"},
            longest_away=86400,
            away_stretch=86400,
            away_prefix=86400,
            prefix_open=prefix_open,
            observed_until=START + timedelta(days=day),
        )

    combined = merge_presence(None, away(1), START)
    assert merge_presence(combined, away(2), START + timedelta(days=1)).longest_away == 172800
    assert combined.away_prefix == 172800
    assert combined.away_days == {"2025-01-01", "2025-01-02"}
    after_gap = merge_presence(combined, away(4), START + timedelta(days=3))
    assert after_gap.longest_away == 172800
    assert after_gap.away_stretch == 86400
    assert not after_gap.prefix_open
    another = merge_presence(away(1), away(2, entity_id="person.other"), START + timedelta(days=1))
    assert another.longest_away == 86400


async def test_real_startup_backfill_and_downtime_catchup(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    config_entry: MockConfigEntry,
    hass_admin_user: User,
    freezer: object,
) -> None:
    freezer.move_to("2025-01-04 12:00:00")
    await hass.config.async_set_time_zone("UTC")
    with patch("tests.test_activity.USER", hass_admin_user.id):
        await seed(recorder_mock, hass)
    hass.states.async_set("person.owner", "home", {"user_id": hass_admin_user.id})
    hass.states.async_set("light.kitchen", "on")
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_ROLLUPS: True}
    )
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = config_entry.runtime_data.rollups
    assert coordinator.error is None
    assert coordinator.last_day == "2025-01-03"
    assert coordinator.backfilled == 4
    assert set(await coordinator.storage.dates()) == {
        "2024-12-31",
        "2025-01-01",
        "2025-01-02",
        "2025-01-03",
    }
    original = await coordinator.storage.get("2025-01-01", "UTC")
    day_loads = Mock()
    load = Store.async_load

    async def counted(self: Store) -> object:
        if self.key.endswith(".day"):
            day_loads(self.key)
        return await load(self)

    coordinator.storage = RollupStorage(hass, config_entry.entry_id)  # Fresh index load.
    with patch.object(Store, "async_load", counted):
        await coordinator.async_run()
    assert coordinator.last_day == "2025-01-03"
    assert coordinator.backfilled == 1  # Yesterday refreshes, without appending counts.
    # Catch-up reads only the index; the one load verifies yesterday's rewritten file.
    assert [call.args[0] for call in day_loads.call_args_list] == [
        f"{DOMAIN}/{config_entry.entry_id}/rollups/2025/2025-01-03.day"
    ]
    assert await coordinator.storage.get("2025-01-01", "UTC") == original
    freezer.move_to("2025-01-06 12:00:00")
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = config_entry.runtime_data.rollups
    assert coordinator.last_day == "2025-01-05"
    assert coordinator.backfilled == 2
    assert "2025-01-06" not in await coordinator.storage.dates()
    jobs = config_entry.runtime_data.jobs
    key = RecapKey("user", 2025, hass_admin_user.id, start="2025-01-01", end="2025-01-04")
    job = jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.READY
    recap = await jobs.async_get_recap(key)
    assert "S12" in {
        source for card in recap.cards for source in card.get("fact", {}).get("sources", [])
    }
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    for saved_day in await coordinator.storage.dates():
        assert hass_admin_user.id not in json.dumps(await coordinator.storage.get(saved_day, "UTC"))
    await hass.config_entries.async_remove(config_entry.entry_id)
    assert await RollupStorage(hass, config_entry.entry_id).dates() == {}


async def test_schedule_option_coalescing_and_cancellation(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    coordinator = setup_integration.runtime_data.rollups
    started, release = asyncio.Event(), asyncio.Event()
    remove_timer = Mock()

    async def blocked() -> None:
        started.set()
        await release.wait()

    with (
        patch(
            "custom_components.ha_wrapped.rollup.async_track_time_change", return_value=remove_timer
        ) as timer,
        patch.object(coordinator, "async_run", side_effect=blocked) as run,
    ):
        hass.config_entries.async_update_entry(
            setup_integration, options={**setup_integration.options, CONF_ROLLUPS: True}
        )
        await started.wait()
        assert coordinator.status["running"]
        assert timer.call_args.kwargs == {"hour": 0, "minute": 5, "second": 0}
        coordinator._scheduled(START)
        coordinator.async_request()
        assert run.call_count == 1
        hass.config_entries.async_update_entry(
            setup_integration, options={**setup_integration.options, CONF_ROLLUPS: False}
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        assert not coordinator.running
        assert not coordinator.status["enabled"]
        remove_timer.assert_called_once()
        coordinator.async_request()
        assert run.call_count == 1


async def test_failure_retry_and_cancellation_have_safe_health_and_logs(
    hass: HomeAssistant, setup_integration: MockConfigEntry, caplog: object
) -> None:
    coordinator = setup_integration.runtime_data.rollups
    with patch.object(coordinator, "_run", side_effect=OSError("private_source_123")):
        await coordinator.async_run()
    assert "next run will retry" in coordinator.error
    assert "private_source_123" not in caplog.text
    with patch.object(coordinator, "_run", return_value=None):
        await coordinator.async_run()
    assert coordinator.error is None
    with patch.object(coordinator, "_run", side_effect=PermissionDeniedError("privacy_changed")):
        await coordinator.async_run()
    assert "Privacy settings changed" in coordinator.error
    with (
        patch.object(coordinator, "_run", side_effect=asyncio.CancelledError()),
        pytest.raises(asyncio.CancelledError),
    ):
        await coordinator.async_run()


async def test_opt_out_serializes_against_a_daily_publication(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
) -> None:
    await hass.config.async_set_time_zone("UTC")
    with patch("tests.test_activity.USER", hass_admin_user.id):
        await seed(recorder_mock, hass)
    hass.states.async_set("person.owner", "home", {"user_id": hass_admin_user.id})
    hass.states.async_set("light.kitchen", "on")
    coordinator = setup_integration.runtime_data.rollups
    jobs = setup_integration.runtime_data.jobs
    reached, release, consent_saved = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original_put, original_set = coordinator.storage.put, PrivacyPreferences.async_set

    async def blocked_put(day: str, data: dict) -> None:
        reached.set()
        await release.wait()
        await original_put(day, data)

    async def observe_consent(self: PrivacyPreferences, user_id: str, opted_out: bool) -> None:
        await original_set(self, user_id, opted_out)
        consent_saved.set()

    with (
        patch.object(coordinator.storage, "put", blocked_put),
        patch.object(PrivacyPreferences, "async_set", observe_consent),
    ):
        capture = hass.async_create_task(
            coordinator._capture(date(2025, 1, 1), dt_util.get_default_time_zone())
        )
        await reached.wait()
        opt_out = hass.async_create_task(jobs.async_set_opt_out(hass_admin_user.id, True))
        await consent_saved.wait()
        assert not opt_out.done()  # Cleanup waits for the shared publication lock.
        release.set()
        with pytest.raises(PermissionDeniedError):
            await capture
        await opt_out
    saved = await coordinator.storage.get("2025-01-01", "UTC")
    assert saved is not None
    assert hass_admin_user.id not in json.dumps(saved)
    with pytest.raises(PermissionDeniedError):
        coordinator._check_policy("", "a different timezone")


async def test_saved_phone_activity_and_mixed_presence_sources(
    hass: HomeAssistant, captured: dict
) -> None:
    storage = RollupStorage(hass, "phone-test")
    first = Presence(
        "sensor.activity",
        {"walking": 3600},
        coverage=None,
        observed_until=START + timedelta(days=1),
    )
    captured["phone"][USER] = {"sensor.activity": encode_presence(first)}
    await storage.put("2025-01-01", captured)
    hass.states.async_set("sensor.activity", "walking", {"friendly_name": "My phone"})
    policy = SourcePolicy(
        scope="user", user_id=USER, owners={"sensor.activity": USER, "person.owner": USER}
    )
    personal = full_day(user_id=USER)
    with patch.object(
        PhoneActivityProvider,
        "collect",
        side_effect=AssertionError("saved phone data must not query raw history"),
    ):
        await SavedPersonalProvider(hass, policy, storage, "phone").collect(personal)
    assert personal.inputs.phone_activity["sensor.activity"].seconds == {"walking": 3600}
    assert personal.inputs.source_names["sensor.activity"] == "My phone"
    assert personal.inputs.phone_sources == ("S12",)
    two_days = replace(full_day(user_id=USER), period=Period(START, START + timedelta(days=2)))
    with patch.object(PhoneActivityProvider, "collect", new_callable=AsyncMock) as raw:
        await SavedPersonalProvider(hass, policy, storage, "phone").collect(two_days)
    assert raw.call_count == 1
    assert raw.call_args.args[0].period.start == START + timedelta(days=1)
    denied = full_day(user_id=USER)
    await SavedPersonalProvider(
        hass, replace(policy, unreadable=frozenset({"sensor.activity"})), storage, "phone"
    ).collect(denied)
    assert not denied.inputs.phone_activity
    # A primary-source change cannot relabel old observations or bridge two trackers' trips.
    old = Presence(
        "person.old",
        {"not_home": 86400},
        longest_away=86400,
        away_stretch=86400,
        away_prefix=86400,
        prefix_open=True,
        observed_until=START + timedelta(days=1),
    )
    new = Presence(
        "person.new",
        {"not_home": 86400},
        longest_away=86400,
        away_stretch=86400,
        away_prefix=86400,
        prefix_open=True,
        observed_until=START + timedelta(days=2),
    )
    joined = merge_presence(old, new, START + timedelta(days=1))
    assert joined.longest_away == 86400
    assert joined.entity_ids == {"person.old", "person.new"}
    two_days.inputs.presence = joined
    # Supply typed coverage: it remains unknown rather than claiming continuous observation.
    joined.coverage = Coverage(START, two_days.period.end, None, "known intervals")
    fact = my_away_time(two_days)[0]
    assert fact.subject is None
    assert fact.details["source_entities"] == ["person.new", "person.old"]


async def test_deleted_owner_cannot_validate_a_saved_private_source(
    hass: HomeAssistant, captured: dict
) -> None:
    hass.states.async_set("person.owner", "home", {"user_id": "deleted-user"})
    orphan = MockConfigEntry(domain="mobile_app", data={"user_id": "deleted-user"})
    orphan.add_to_hass(hass)
    phone = er.async_get(hass).async_get_or_create(
        "sensor", "mobile_app", "orphan-steps", config_entry=orphan
    )
    policy = await async_source_policy(hass, "home", None)
    assert not policy.allows("person.owner")
    assert not policy.allows(phone.entity_id)
    assert orphan.entry_id in policy.blocked_entries
    ctx = full_day()
    reduce_activity(ctx, captured, policy, {})
    assert "person.owner" not in ctx.inputs.activity


async def test_timezone_changes_invalidate_saved_recaps_and_daily_buckets(
    hass: HomeAssistant, setup_integration: MockConfigEntry, captured: dict
) -> None:
    await hass.config.async_set_time_zone("UTC")
    jobs = setup_integration.runtime_data.jobs
    await jobs.rollup_storage.put("2025-01-01", captured)
    key = RecapKey("home", 2025, start="2025-01-01", end="2025-01-02")
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await jobs.async_get_recap(key) is not None
    await hass.config.async_set_time_zone("America/New_York")
    assert await jobs.async_get_recap(key) is None
    assert await jobs.rollup_storage.get("2025-01-01", "America/New_York") is None
    context = PeriodContext(day_period(date(2025, 1, 1), ZoneInfo("America/New_York")), Inputs())
    await SavedActivityProvider(hass, SourcePolicy(), jobs.rollup_storage).collect(context)
    assert "S12.timezone" in context.inputs.unavailable
    assert "S12" not in context.inputs.activity_sources
    coordinator = setup_integration.runtime_data.rollups
    with pytest.raises(PermissionDeniedError):
        coordinator._check_policy(jobs.settings.privacy_token(0), "UTC")


async def test_unknown_schema_saves_truthful_fallback_counts(
    hass: HomeAssistant, recorder_mock: Recorder, captured: dict
) -> None:
    ctx = full_day()
    policy = SourcePolicy(owners={"person.owner": USER})
    with patch.object(recorder_mock, "schema_version", 999):
        provider = ActivityProvider(hass, policy, capture=True)
        assert await provider.async_oldest() == START - timedelta(hours=1)
        await provider.collect(ctx)
    data = encode(ctx, policy)
    assert ctx.inputs.activity["light.kitchen"].changes == 7
    assert {row[0] for row in data["entities"]["light.kitchen"]["changes"]} == {"unknown"}
    cached = full_day()
    reduce_activity(cached, data, policy, {})
    assert cached.inputs.activity["light.kitchen"].causes == {"unknown": 7}
    assert "S4.attribution" in cached.inputs.unavailable
    excluded = full_day()
    reduce_activity(excluded, data, replace(policy, excluded_users=frozenset({USER})), {})
    assert excluded.inputs.activity["light.kitchen"].changes == 0


async def test_recap_waits_for_the_current_rollup_day(
    hass: HomeAssistant, setup_integration: MockConfigEntry, freezer: object
) -> None:
    freezer.move_to("2025-01-02 12:00:00")
    await hass.config.async_set_time_zone("UTC")
    jobs = setup_integration.runtime_data.jobs
    coordinator = setup_integration.runtime_data.rollups
    captured, release, building = asyncio.Event(), asyncio.Event(), asyncio.Event()
    original_build = jobs._async_build

    async def blocked_day(day: date, timezone: str) -> None:
        captured.set()
        await release.wait()

    async def observe_build(job: Job) -> Recap:
        building.set()
        return await original_build(job)

    with (
        patch.object(ActivityProvider, "async_oldest", return_value=START),
        patch.object(coordinator, "_capture", blocked_day),
        patch.object(jobs, "_async_build", observe_build),
    ):
        hass.config_entries.async_update_entry(
            setup_integration, options={**setup_integration.options, CONF_ROLLUPS: True}
        )
        await captured.wait()
        job = jobs.async_start(RecapKey("home", 2025, start="2025-01-01", end="2025-01-02"))
        await hass.async_block_till_done()
        assert not building.is_set()
        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)
    assert building.is_set()
    assert job.state is JobState.READY


async def test_failed_frontend_setup_cannot_leave_a_rollup_timer(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_ROLLUPS: True}
    )
    with patch(
        "custom_components.ha_wrapped.async_register_frontend",
        side_effect=RuntimeError("fixture setup failed"),
    ):
        assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    coordinator = config_entry.runtime_data.rollups
    assert coordinator._remove_timer is None
    assert not coordinator.running


async def test_backfill_waits_for_home_assistant_started(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Setup during boot schedules the recorder backfill for after startup (#107)."""
    hass.set_state(CoreState.not_running)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_ROLLUPS: True}
    )
    with patch(
        "custom_components.ha_wrapped.rollup.RollupCoordinator.async_run", autospec=True
    ) as run:
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done(wait_background_tasks=True)
        coordinator = config_entry.runtime_data.rollups
        assert config_entry.state is ConfigEntryState.LOADED
        assert coordinator._task is None
        run.assert_not_called()

        hass.set_state(CoreState.running)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert coordinator._task is not None
        run.assert_called_once_with(coordinator)


async def test_backfill_deferred_to_startup_is_dropped_when_disabled(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Disabling collection before HA finishes starting leaves nothing to run."""
    hass.set_state(CoreState.not_running)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={**config_entry.options, CONF_ROLLUPS: True}
    )
    with patch(
        "custom_components.ha_wrapped.rollup.RollupCoordinator.async_run", autospec=True
    ) as run:
        assert await async_setup_component(hass, DOMAIN, {})
        await hass.async_block_till_done(wait_background_tasks=True)
        config_entry.runtime_data.rollups.async_stop()
        hass.set_state(CoreState.running)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
        await hass.async_block_till_done(wait_background_tasks=True)
        run.assert_not_called()


async def test_partly_purged_yesterday_does_not_replace_the_complete_saved_day(
    hass: HomeAssistant, setup_integration: MockConfigEntry, freezer: object
) -> None:
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2025-01-04 12:00:00")
    coordinator = setup_integration.runtime_data.rollups
    hass.config_entries.async_update_entry(
        setup_integration, options={**setup_integration.options, CONF_ROLLUPS: True}
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    oldest = datetime(2025, 1, 3, 9, tzinfo=UTC)
    with (
        patch.object(ActivityProvider, "async_oldest", return_value=oldest),
        patch.object(coordinator, "_capture") as capture,
    ):
        await coordinator._run("UTC", {"2025-01-03"})
        capture.assert_not_called()
        await coordinator._run("UTC", set())
        capture.assert_called_once()
