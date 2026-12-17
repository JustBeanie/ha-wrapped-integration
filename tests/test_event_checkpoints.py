"""Real recorder event checkpoints preserve daily attribution across month boundaries."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Events, RecorderRuns, States
from homeassistant.core import HomeAssistant
import pytest

from custom_components.ha_wrapped.checkpoints import CheckpointSession, CheckpointStorage, digest
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext
from custom_components.ha_wrapped.models import RecapKey
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.event_checkpoints import encode, merge, restore
from custom_components.ha_wrapped.providers.rollups import SavedActivityProvider
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from custom_components.ha_wrapped.work import WorkCancelledError, async_recorder
from tests.test_activity import START as ORIGINAL_START, USER, seed

FEBRUARY = datetime(2025, 2, 1, tzinfo=UTC)
START, END = FEBRUARY - timedelta(hours=4), FEBRUARY + timedelta(hours=4)


def context(start=START, end=END, timezone="UTC") -> PeriodContext:
    return PeriodContext(Period(start, end, ZoneInfo(timezone)), Inputs())


def checkpoints(storage: CheckpointStorage, *, version=1, revision="policy") -> CheckpointSession:
    return CheckpointSession(
        storage=storage,
        key=RecapKey("home", 2025).as_dict(),
        privacy_token=revision,
        version=version,
        publication_lock=asyncio.Lock(),
        guard=AsyncMock(),
    )


@pytest.fixture
async def timeline(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    await seed(recorder_mock, hass)

    def shift() -> None:
        delta = (START - ORIGINAL_START).total_seconds()
        with recorder_mock.engine.begin() as connection:
            connection.execute(
                States.__table__.update()
                .where(States.metadata_id.between(9000, 9003))
                .values(last_updated_ts=States.last_updated_ts + delta)
            )
            connection.execute(
                Events.__table__.update()
                .where(Events.event_id.between(9000, 9004))
                .values(time_fired_ts=Events.time_fired_ts + delta)
            )
            connection.execute(
                RecorderRuns.__table__.update()
                .where(RecorderRuns.run_id == 9000)
                .values(start=START - timedelta(hours=1), end=END)
            )

    await async_recorder(hass, shift)


async def test_interrupted_month_resume_matches_fresh_counts_days_and_attribution(
    hass: HomeAssistant, timeline: None
) -> None:
    storage = CheckpointStorage(hass, "events-resume")
    original = ActivityProvider._sql_events
    calls = []
    interrupt = True

    def query(self, ctx, start, end):
        calls.append(start)
        if interrupt and start >= FEBRUARY:
            raise WorkCancelledError
        return original(self, ctx, start, end)

    with patch.object(ActivityProvider, "_sql_events", query):
        with pytest.raises(WorkCancelledError):
            await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
        assert await storage.get(checkpoints(storage).attempt, "S4", "2025-01")
        interrupt = False
        calls.clear()
        resumed = context()
        await ActivityProvider(
            hass, checkpoints=checkpoints(CheckpointStorage(hass, "events-resume"))
        ).collect(resumed)
        assert calls == [FEBRUARY]
        assert resumed.inputs.events == {
            "automation_triggered": {"automation.motion": 1},
            "script_started": {"script.nested": 1},
            "homeassistant_start": {"homeassistant": 2},
        }
        assert resumed.inputs.event_days["homeassistant_start"]["homeassistant"] == {
            "2025-01-31": 1,
            "2025-02-01": 1,
        }
        calls.clear()
        repeated = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(repeated)
        assert not calls
        assert repeated.inputs == resumed.inputs
        fresh = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage, version=2)).collect(fresh)
        assert calls == [START, FEBRUARY]
        assert fresh.inputs == resumed.inputs


async def test_current_policy_invalidates_even_an_accidentally_reused_attempt(
    hass: HomeAssistant, timeline: None
) -> None:
    storage = CheckpointStorage(hass, "events-policy")
    before = context()
    await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(before)
    after = context()
    policy = SourcePolicy(excluded_users=frozenset({USER}))
    await ActivityProvider(hass, policy, checkpoints=checkpoints(storage)).collect(after)
    assert after.inputs.events == {"homeassistant_start": {"homeassistant": 2}}
    fresh_policy = context()
    await ActivityProvider(hass, policy).collect(fresh_policy)
    assert after.inputs == fresh_policy.inputs
    assert "script_started" in before.inputs.events
    # Entity-only exclusions must also invalidate the retained event counts.
    after = context()
    await ActivityProvider(
        hass,
        SourcePolicy(blocked=frozenset({"automation.motion"})),
        checkpoints=checkpoints(storage),
    ).collect(after)
    assert "automation_triggered" not in after.inputs.events
    assert after.inputs.events["script_started"] == {"script.nested": 1}


async def test_rehashed_corruption_is_not_partially_merged(
    hass: HomeAssistant, timeline: None
) -> None:
    storage = CheckpointStorage(hass, "events-corrupt")
    session = checkpoints(storage)
    baseline = context()
    await ActivityProvider(hass, checkpoints=session).collect(baseline)
    saved = await session.get("S4", "2025-01")
    item = next(iter(saved.values()))
    item["data"]["days"]["script_started"] = {"script.fabricated": {"2025-02-01": 999}}
    item["output"] = digest(item["data"])
    await session.put("S4", "2025-01", saved)
    original = ActivityProvider._sql_events
    calls = []

    def query(self, ctx, start, end):
        calls.append(start)
        return original(self, ctx, start, end)

    with patch.object(ActivityProvider, "_sql_events", query):
        after = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(after)
    assert calls == [START]
    assert after.inputs == baseline.inputs


async def test_live_month_is_not_saved_and_midnight_finishes_the_previous_month(
    hass: HomeAssistant, timeline: None, freezer: FrozenDateTimeFactory
) -> None:
    storage = CheckpointStorage(hass, "events-clock")
    session = checkpoints(storage)
    freezer.move_to(FEBRUARY - timedelta(hours=1))
    await ActivityProvider(hass, checkpoints=session).collect(context())
    assert not await session.get("S4", "2025-01")
    freezer.move_to(FEBRUARY)
    await ActivityProvider(hass, checkpoints=session).collect(context())
    assert await session.get("S4", "2025-01")
    assert not await session.get("S4", "2025-02")


async def test_current_database_and_local_timezone_are_reprobed(
    hass: HomeAssistant, recorder_mock: Recorder, timeline: None
) -> None:
    storage = CheckpointStorage(hass, "events-metadata")
    await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
    original = ActivityProvider._sql_events
    calls = []

    def query(self, ctx, start, end):
        calls.append(start)
        return original(self, ctx, start, end)

    with patch.object(ActivityProvider, "_sql_events", query):
        with patch.object(recorder_mock, "db_url", "sqlite:///other-fixture.db"):
            await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
        assert calls == [START, FEBRUARY]
        calls.clear()
        local = context(timezone="America/Los_Angeles")
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(local)
        assert calls == [START]
        assert local.inputs.event_days["homeassistant_start"]["homeassistant"] == {"2025-01-31": 2}
        calls.clear()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(
            context(timezone="America/Los_Angeles")
        )
        assert not calls


async def test_saved_raw_gaps_keep_independent_bounds_and_merge_disjoint_days(
    hass: HomeAssistant, timeline: None
) -> None:
    storage = CheckpointStorage(hass, "events-gaps")
    provider = SavedActivityProvider(
        hass, SourcePolicy(), RollupStorage(hass, "events-gaps"), checkpoints=checkpoints(storage)
    )
    first = context()
    await provider._raw(first, START, FEBRUARY)
    await provider._raw(first, FEBRUARY, END)
    original = ActivityProvider._sql_events
    with patch.object(ActivityProvider, "_sql_events", side_effect=AssertionError("cache miss")):
        repeated = context()
        await provider._raw(repeated, START, FEBRUARY)
        await provider._raw(repeated, FEBRUARY, END)
    fresh = context()
    with patch.object(ActivityProvider, "_sql_events", original):
        await ActivityProvider(hass).collect(fresh)
    assert repeated.inputs == first.inputs
    assert repeated.inputs.events == fresh.inputs.events
    assert repeated.inputs.event_days == fresh.inputs.event_days


async def test_capture_and_helper_paths_do_not_use_sql_event_checkpoints(
    hass: HomeAssistant, recorder_mock: Recorder, timeline: None
) -> None:
    session = checkpoints(CheckpointStorage(hass, "events-bypass"))
    session.guard = AsyncMock(side_effect=AssertionError("checkpoint path used"))
    capture = context()
    await ActivityProvider(hass, capture=True, checkpoints=session).collect(capture)
    assert capture.inputs.rollup_events
    with patch.object(recorder_mock, "schema_version", -1):
        fallback = context()
        await ActivityProvider(hass, checkpoints=session).collect(fallback)
    assert fallback.inputs.event_sources == ("S4.logbook",)


async def test_privacy_guard_and_unreadable_cache_do_not_publish_stale_counts(
    hass: HomeAssistant, timeline: None
) -> None:
    storage = CheckpointStorage(hass, "events-guard")
    await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(context())
    session = checkpoints(storage)
    session.guard = AsyncMock(side_effect=PermissionDeniedError("user_excluded"))
    target = context()
    with pytest.raises(PermissionDeniedError):
        await ActivityProvider(hass, checkpoints=session).collect(target)
    assert not target.inputs.events
    with patch.object(storage, "get", side_effect=OSError):
        fallback = context()
        await ActivityProvider(hass, checkpoints=checkpoints(storage)).collect(fallback)
    assert fallback.inputs.events["homeassistant_start"] == {"homeassistant": 2}
    assert "S4.checkpoints" in fallback.inputs.unavailable


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        {"days": {}, "privacy": "private"},
        {"days": [], "privacy": False},
        {"days": {"arbitrary_payload": {}}, "privacy": False},
        {"days": {"script_started": []}, "privacy": False},
        {"days": {"script_started": {"": {"2025-01-31": 1}}}, "privacy": False},
        {"days": {"script_started": {"script.x": {}}}, "privacy": False},
        {"days": {"homeassistant_start": {"script.x": {"2025-01-31": 1}}}, "privacy": False},
    ],
)
def test_invalid_event_shapes_are_cache_misses(bad) -> None:
    assert restore(bad, context().period, SourcePolicy()) is None


@pytest.mark.parametrize("day", ["2025-02-01", "2025-01-32", "2025-1-31", "20250131", 1])
@pytest.mark.parametrize("count", [0, -1, True, 1.5, "1", 10**1000, 1])
def test_event_dates_and_counts_are_strictly_bounded(day, count) -> None:
    raw = {"days": {"script_started": {"script.x": {day: count}}}, "privacy": False}
    period = Period(START, FEBRUARY)
    assert restore(raw, period, SourcePolicy()) is None


def test_codec_adds_disjoint_counts_without_replacing_state_provenance() -> None:
    raw = {
        "days": {"script_started": {"script.x": {"2025-01-31": 1, "2025-02-01": 2}}},
        "privacy": True,
    }
    restored = restore(raw, context().period, SourcePolicy())
    assert restored is not None
    assert restored.events == {"script_started": {"script.x": 3}}
    assert encode(restored) == raw
    target = Inputs(unavailable={"S3.privacy": "state provenance"})
    merge(target, restored)
    merge(target, restored)
    assert target.events["script_started"]["script.x"] == 6
    assert target.unavailable["S3.privacy"] == "state provenance"
    assert "S4.privacy" in target.unavailable
    assert (
        restore(raw, context().period, replace(SourcePolicy(), blocked=frozenset({"script.x"})))
        is None
    )
    overflow = deepcopy(raw)
    overflow["days"]["script_started"]["script.x"] = {
        "2025-01-31": 2**63 - 1,
        "2025-02-01": 1,
    }
    assert restore(overflow, context().period, SourcePolicy()) is None
