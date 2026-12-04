"""Activity cache resumes preserve real recorder counts, actors and held-state durations."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import RecorderRuns, States
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.ha_wrapped.checkpoints import CheckpointStorage, digest
from custom_components.ha_wrapped.engine.types import EntityActivity, Inputs
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.activity_checkpoints import (
    NOTES,
    encode,
    merge,
    restore,
)
from custom_components.ha_wrapped.providers.personal import ManualShareProvider, PresenceProvider
from custom_components.ha_wrapped.providers.rollups import SavedActivityProvider
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from custom_components.ha_wrapped.work import WorkCancelledError, async_recorder
from tests.test_activity import OTHER, USER
from tests.test_event_checkpoints import (
    END,
    FEBRUARY,
    START,
    checkpoints,
    context,
    timeline as timeline,  # noqa: PLC0414 -- explicit pytest fixture re-export
)


async def test_interrupted_entity_month_resume_matches_fresh_activity(
    hass: HomeAssistant,
    timeline: None,
) -> None:
    storage = CheckpointStorage(hass, "activity-resume")
    original = ActivityProvider._sql_changes
    calls = []
    interrupted = True

    def query(self, ctx, ids, start, end):
        calls.append((tuple(ids), start))
        if interrupted and start >= FEBRUARY:
            raise WorkCancelledError
        return original(self, ctx, ids, start, end)

    with (
        patch.object(ActivityProvider, "_sql_changes", query),
        patch("custom_components.ha_wrapped.providers.activity.ENTITY_BATCH", 1),
    ):
        with pytest.raises(WorkCancelledError):
            await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
        saved = await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
        assert len(saved) == 4
        interrupted = False
        calls.clear()
        resumed = context()
        await ActivityProvider(
            hass, checkpoints=checkpoints(CheckpointStorage(hass, "activity-resume"))
        ).collect(resumed)
        assert len(calls) == 4
        assert all(start == FEBRUARY for _, start in calls)
        assert resumed.inputs.activity["light.kitchen"].changes == 6
        assert resumed.inputs.activity["media_player.tv"].seconds["playing"] == 5 * 3600
        calls.clear()
        repeated = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(repeated)
        assert not calls
        assert repeated.inputs == resumed.inputs
        fresh = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage, version=2)).collect(fresh)
        assert len(calls) == 8
        assert fresh.inputs == resumed.inputs
    uncached = context()
    await ActivityProvider(hass).collect(uncached)
    assert uncached.inputs == resumed.inputs


@pytest.mark.parametrize("scope", ["home", "user"])
async def test_current_policy_names_and_personal_times(
    hass: HomeAssistant,
    timeline: None,
    scope: str,
) -> None:
    storage = CheckpointStorage(hass, f"activity-{scope}")
    policy = SourcePolicy(scope=scope, user_id=USER if scope == "user" else None)
    policy = replace(policy, owners={"person.owner": USER})

    def current():
        return replace(context(), scope=scope, user_id=policy.user_id)

    first = current()
    await ActivityProvider(hass, policy, checkpoints=checkpoints(storage)).collect(first)
    entity = er.async_get(hass).async_get_or_create(
        "light", "test", "kitchen", suggested_object_id="kitchen", original_name="Kitchen"
    )
    er.async_get(hass).async_update_entity(entity.entity_id, name="New name")
    with patch.object(ActivityProvider, "_sql_changes", side_effect=AssertionError("cache miss")):
        repeated = current()
        await ActivityProvider(hass, policy, checkpoints=checkpoints(storage)).collect(repeated)
    assert repeated.inputs.activity["light.kitchen"].name == "New name"
    assert repeated.inputs.action_days == first.inputs.action_days
    assert repeated.inputs.user_action_counts == first.inputs.user_action_counts
    if scope == "user":
        assert first.inputs.action_days
        assert set(first.inputs.user_action_counts) == {USER}
    excluded = replace(policy, blocked=frozenset({"light.kitchen"}))
    changed = current()
    await ActivityProvider(hass, excluded, checkpoints=checkpoints(storage)).collect(changed)
    assert "light.kitchen" not in changed.inputs.activity
    fresh = current()
    await ActivityProvider(hass, excluded).collect(fresh)
    assert changed.inputs == fresh.inputs


async def test_receipts_reprobe_database_and_recording_sessions(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    timeline: None,
) -> None:
    storage = CheckpointStorage(hass, "activity-proof")
    await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
    original = ActivityProvider._sql_changes
    calls = []

    def query(self, ctx, ids, start, end):
        calls.append(start)
        return original(self, ctx, ids, start, end)

    with patch.object(ActivityProvider, "_sql_changes", query):
        with patch.object(recorder_mock, "db_url", "sqlite:///different.db"):
            await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
        assert calls == [START, FEBRUARY]
        calls.clear()

        def change_session():
            with recorder_mock.engine.begin() as connection:
                connection.execute(
                    RecorderRuns.__table__.update()
                    .where(RecorderRuns.run_id == 9000)
                    .values(start=START + timedelta(hours=1))
                )

        await async_recorder(hass, change_session)
        changed = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(changed)
        assert calls == [START, FEBRUARY]
    fresh = context()
    await ActivityProvider(hass).collect(fresh)
    assert changed.inputs == fresh.inputs
    assert changed.inputs.activity["media_player.tv"].seconds == {"paused": 3 * 3600}


async def test_live_month_midnight_and_local_custom_boundaries(
    hass: HomeAssistant,
    timeline: None,
    freezer: FrozenDateTimeFactory,
) -> None:
    storage = CheckpointStorage(hass, "activity-boundary")
    session = checkpoints(storage)
    freezer.move_to(FEBRUARY - timedelta(hours=1))
    await ActivityProvider(hass, checkpoints=session).collect(context())
    assert not await session.get("S3", "2025-01")
    freezer.move_to(FEBRUARY)
    await ActivityProvider(hass, checkpoints=session).collect(context())
    assert await session.get("S3", "2025-01")
    assert not await session.get("S3", "2025-02")
    freezer.move_to(datetime(2026, 1, 1, tzinfo=UTC))
    local = context(timezone="America/Los_Angeles")
    await ActivityProvider(hass, checkpoints=session).collect(local)
    with patch.object(ActivityProvider, "_sql_changes", side_effect=AssertionError("cache miss")):
        repeated = context(timezone="America/Los_Angeles")
        await ActivityProvider(hass, checkpoints=session).collect(repeated)
    assert repeated.inputs == local.inputs
    assert set(repeated.inputs.activity["light.kitchen"].days) == {"2025-01-31"}


async def test_corruption_is_atomic_and_failed_storage_falls_back(
    hass: HomeAssistant,
    timeline: None,
) -> None:
    storage = CheckpointStorage(hass, "activity-corrupt")
    session = checkpoints(storage)
    baseline = context()
    await ActivityProvider(hass, checkpoints=session).collect(baseline)
    saved = await session.get("S3", "2025-01")
    item = next(iter(saved.values()))
    item["data"]["entities"]["light.kitchen"]["changes"] = 999
    item["output"] = digest(item["data"])
    await session.put("S3", "2025-01", saved)
    original = ActivityProvider._sql_changes
    calls = []

    def query(self, ctx, ids, start, end):
        calls.append(start)
        return original(self, ctx, ids, start, end)

    with patch.object(ActivityProvider, "_sql_changes", query):
        after = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(after)
        assert calls == [START]
    assert after.inputs == baseline.inputs
    session = checkpoints(storage, version=2)
    with patch.object(storage, "put", side_effect=OSError("fixture")):
        failed = context()
        await ActivityProvider(hass, checkpoints=session).collect(failed)
    assert session.failed
    assert "S3.checkpoints" in failed.inputs.unavailable
    assert failed.inputs.activity == baseline.inputs.activity
    assert failed.inputs.events == baseline.inputs.events


async def test_raw_rollup_gaps_and_manual_comparison_use_separate_keys(
    hass: HomeAssistant,
    timeline: None,
) -> None:
    storage = CheckpointStorage(hass, "activity-gaps")
    provider = SavedActivityProvider(
        hass, SourcePolicy(), RollupStorage(hass, "activity-gaps"), checkpoints=checkpoints(storage)
    )
    first = context()
    await provider._raw(first, START, FEBRUARY)
    await provider._raw(first, FEBRUARY, END)
    with patch.object(ActivityProvider, "_sql_changes", side_effect=AssertionError("cache miss")):
        repeated = context()
        await provider._raw(repeated, START, FEBRUARY)
        await provider._raw(repeated, FEBRUARY, END)
    assert first.inputs == repeated.inputs
    policy = SourcePolicy(scope="user", user_id=USER)
    personal = replace(context(), scope="user", user_id=USER)
    with patch(
        "custom_components.ha_wrapped.providers.personal.async_source_policy",
        return_value=SourcePolicy(),
    ):
        await ManualShareProvider(
            hass, policy, frozenset({USER}), checkpoints=checkpoints(storage)
        ).collect(personal)
        with patch.object(
            ActivityProvider, "_sql_changes", side_effect=AssertionError("cache miss")
        ):
            again = replace(context(), scope="user", user_id=USER)
            await ManualShareProvider(
                hass, policy, frozenset({USER}), checkpoints=checkpoints(storage)
            ).collect(again)
    assert again.inputs.manual_share == personal.inputs.manual_share
    # The fixture includes unresolved ancestry. Cached evidence must keep comparison off.
    assert personal.inputs.manual_share is None
    assert "S4.comparison" in personal.inputs.unavailable


async def test_manual_comparison_reuses_counts_after_every_actor_is_proven(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    timeline: None,
) -> None:
    def prove_actor():
        with recorder_mock.engine.begin() as connection:
            connection.execute(
                States.__table__.update()
                .where(States.context_parent_id_bin == (999).to_bytes(16, "big"))
                .values(context_user_id_bin=bytes.fromhex(USER), context_parent_id_bin=None)
            )

    await async_recorder(hass, prove_actor)
    storage = CheckpointStorage(hass, "activity-comparison")
    policy = SourcePolicy(scope="user", user_id=USER)
    first = replace(context(), scope="user", user_id=USER)
    with patch(
        "custom_components.ha_wrapped.providers.personal.async_source_policy",
        return_value=SourcePolicy(),
    ):
        await ManualShareProvider(
            hass, policy, frozenset({USER}), checkpoints=checkpoints(storage)
        ).collect(first)
        with patch.object(
            ActivityProvider, "_sql_changes", side_effect=AssertionError("cache miss")
        ):
            repeated = replace(context(), scope="user", user_id=USER)
            await ManualShareProvider(
                hass, policy, frozenset({USER}), checkpoints=checkpoints(storage)
            ).collect(repeated)
    assert first.inputs.manual_share
    assert first.inputs.manual_share[0] > 0
    assert repeated.inputs.manual_share == first.inputs.manual_share


async def test_guard_and_capture_do_not_reuse_saved_private_data(
    hass: HomeAssistant,
    timeline: None,
) -> None:
    storage = CheckpointStorage(hass, "activity-guard")
    session = checkpoints(storage)
    session.guard = AsyncMock(side_effect=PermissionDeniedError("user_excluded"))
    with pytest.raises(PermissionDeniedError):
        await ActivityProvider(hass, checkpoints=session).collect(context())
    assert not await storage.index.async_load()
    session = checkpoints(storage)
    with patch.object(session, "get", side_effect=AssertionError("capture cache")):
        captured = context()
        await ActivityProvider(hass, capture=True, checkpoints=session).collect(captured)
    assert captured.inputs.rollup_changes


async def test_presence_and_activity_share_the_month_file_without_overwriting(
    hass: HomeAssistant,
    timeline: None,
) -> None:
    storage = CheckpointStorage(hass, "activity-presence")
    policy = SourcePolicy(scope="user", user_id=USER, owners={"person.owner": USER})
    first = replace(context(), scope="user", user_id=USER)
    await ActivityProvider(hass, policy, checkpoints=checkpoints(storage)).collect(first)
    await PresenceProvider(hass, policy, checkpoints(storage)).collect(first)
    saved = await checkpoints(storage).get("S3", "2025-01")
    assert any(key.startswith("activity:") for key in saved)
    assert any(key.startswith("S3.presence:") for key in saved)
    with (
        patch.object(ActivityProvider, "_sql_changes", side_effect=AssertionError("activity miss")),
        patch.object(PresenceProvider, "_reduce", side_effect=AssertionError("presence miss")),
    ):
        repeated = replace(context(), scope="user", user_id=USER)
        await ActivityProvider(hass, policy, checkpoints=checkpoints(storage)).collect(repeated)
        await PresenceProvider(hass, policy, checkpoints(storage)).collect(repeated)
    assert first.inputs.presence is not None
    assert repeated.inputs == first.inputs


def sample() -> Inputs:
    item = EntityActivity("light.kitchen", "Private display name", device_class="door")
    item.add("user", 2, 20, "2025-01-31", 1)
    item.seconds = {"on": 7200}
    return Inputs(
        activity={item.entity_id: item},
        user_action_counts={USER: 2},
        action_days={"2025-01-31": (START.timestamp(), START.timestamp() + 10)},
        unavailable=dict([NOTES["manual"]]),
    )


def test_codec_does_not_restore_names_or_alias_mutable_data() -> None:
    original = sample()
    raw = encode(original)
    assert "Private display name" not in str(raw)
    assert "door" not in str(raw)
    policy = SourcePolicy(scope="user", user_id=USER)
    restored = restore(
        raw,
        context().period,
        policy,
        ["light.kitchen"],
        ({"light.kitchen": "Current name"}, {"light.kitchen": "window"}),
    )
    assert restored is not None
    assert restored.activity["light.kitchen"].name == "Current name"
    assert restored.activity["light.kitchen"].device_class == "window"
    restored.activity["light.kitchen"].seconds["on"] = 0
    assert raw["entities"]["light.kitchen"]["seconds"]["on"] == 7200


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("extra",), True),
        (("entities",), []),
        (("notes",), ["secret"]),
        (("actors",), {OTHER: 1}),
        (("actors",), {USER: True}),
        (("actors",), {USER: 3}),
        (("action_days",), {"2025-01-31": [END.timestamp(), START.timestamp()]}),
        (("action_days",), {"2025-02-30": [START.timestamp(), START.timestamp()]}),
        (("action_days",), {"2025-01-31": [START.timestamp()]}),
        (("entities", "light.kitchen", "changes"), 3),
        (("entities", "light.kitchen", "opened"), 3),
        (("entities", "light.kitchen", "causes"), {"invented": 2}),
        (("entities", "light.kitchen", "hours"), {"24": 2}),
        (("entities", "light.kitchen", "days"), {"2025-02-01": 2}),
        (("entities", "light.kitchen", "seconds"), {"on": float("nan")}),
        (("entities", "light.kitchen", "seconds"), {"on": -1}),
        (("entities", "light.kitchen", "seconds"), {"on": 100000}),
        (("entities", "light.kitchen", "seconds"), {"x" * 256: 1}),
        (("entities", "light.kitchen", "media_sources"), {"https://private?token=x": 1}),
        (("entities", "light.kitchen", "media_sources"), {" TV ": 1}),
        (("entities", "light.kitchen", "media_incomplete"), "yes"),
        (("entities", "light.kitchen", "cleaning_complete"), None),
    ],
)
def test_invalid_codec_records_are_cache_misses(path, value) -> None:
    raw = deepcopy(encode(sample()))
    target = raw
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    period = context(end=FEBRUARY).period
    assert (
        restore(raw, period, SourcePolicy(scope="user", user_id=USER), ["light.kitchen"], ({}, {}))
        is None
    )


def test_policy_and_bounded_media_merge() -> None:
    raw = encode(sample())
    period = context().period
    assert restore(raw, period, SourcePolicy(), ["light.kitchen"], ({}, {})) is None
    assert (
        restore(
            raw,
            period,
            SourcePolicy(scope="user", user_id=USER, blocked=frozenset({"light.kitchen"})),
            ["light.kitchen"],
            ({}, {}),
        )
        is None
    )
    assert (
        restore(
            raw,
            period,
            SourcePolicy(scope="user", user_id=USER, eligible_users=frozenset()),
            ["light.kitchen"],
            ({}, {}),
        )
        is None
    )
    target = Inputs(
        activity={
            "media_player.tv": EntityActivity(
                "media_player.tv", "TV", media_sources={f"source-{i}": 1 for i in range(128)}
            )
        }
    )
    source = Inputs(
        activity={
            "media_player.tv": EntityActivity("media_player.tv", "TV", media_sources={"another": 1})
        }
    )
    merge(target, source)
    assert target.activity["media_player.tv"].media_incomplete
    assert not target.activity["media_player.tv"].media_sources
    assert target.unavailable["S3.media"] == NOTES["media"][1]
    unsupported = sample()
    unsupported.unavailable["S3.new"] = "Future evidence restriction"
    assert encode(unsupported) == {}
