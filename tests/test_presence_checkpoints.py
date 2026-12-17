"""Actual history resumes from completed presence chunks without persisting phone payloads."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import json
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import RecorderRuns, States, StatesMeta
from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.ha_wrapped.checkpoints import CheckpointSession, CheckpointStorage, digest
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext, Presence
from custom_components.ha_wrapped.models import RecapKey
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.personal import (
    ACTIVITIES,
    PhoneActivityProvider,
    PresenceProvider,
)
from custom_components.ha_wrapped.providers.presence_checkpoints import encode, restore
from custom_components.ha_wrapped.providers.rollups import SavedPersonalProvider
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from custom_components.ha_wrapped.work import WorkCancelledError, async_recorder
from tests.test_activity import USER

FEBRUARY = datetime(2025, 2, 1, tzinfo=UTC)
START, END = FEBRUARY - timedelta(hours=1), FEBRUARY + timedelta(hours=1)


def context(start=START, end=END) -> PeriodContext:
    return PeriodContext(Period(start, end), Inputs(), "user", USER)


def checkpoints(storage: CheckpointStorage, *, version=1, revision="policy") -> CheckpointSession:
    return CheckpointSession(
        storage=storage,
        key=RecapKey("user", 2025, USER).as_dict(),
        privacy_token=revision,
        version=version,
        publication_lock=asyncio.Lock(),
        guard=AsyncMock(),
    )


@pytest.fixture
async def timeline(hass: HomeAssistant, recorder_mock: Recorder) -> SourcePolicy:
    ids = ["person.owner"]
    registry = er.async_get(hass)
    ids.extend(
        registry.async_get_or_create("sensor", "mobile_app", f"{name}_activity").entity_id
        for name in ("phone", "spare")
    )

    def seed() -> None:
        origin = FEBRUARY - timedelta(days=2)
        with recorder_mock.engine.begin() as connection:
            connection.execute(
                RecorderRuns.__table__.insert(),
                {
                    "run_id": 9000,
                    "start": origin,
                    "end": END + timedelta(hours=1),
                    "closed_incorrect": False,
                    "created": origin,
                },
            )
            row_id = 9000
            for metadata_id, entity_id in enumerate(ids, 9000):
                connection.execute(
                    StatesMeta.__table__.insert(),
                    {
                        "metadata_id": metadata_id,
                        "entity_id": entity_id,
                    },
                )
                values = (
                    [
                        (origin, "home"),
                        (START, "not_home"),
                        (FEBRUARY + timedelta(minutes=30), "home"),
                    ]
                    if entity_id.startswith("person.")
                    else [
                        (origin, "walking"),
                        (START, "private wifi name"),
                        (START + timedelta(minutes=30), "in vehicle"),
                        (FEBRUARY, "still"),
                    ]
                )
                previous = None
                for when, state in values:
                    connection.execute(
                        States.__table__.insert(),
                        {
                            "state_id": row_id,
                            "metadata_id": metadata_id,
                            "state": state,
                            "old_state_id": previous,
                            "last_updated_ts": when.timestamp(),
                        },
                    )
                    previous, row_id = row_id, row_id + 1
        with session_scope(hass=hass, read_only=True) as session:
            recorder_mock.states_manager.load_from_db(session)

    await async_recorder(hass, seed)
    return SourcePolicy(scope="user", user_id=USER, owners=dict.fromkeys(ids, USER))


async def test_cross_month_trip_resumes_native_history_and_new_versions_reread(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "presence-resume")
    original = PresenceProvider._reduce
    calls = []
    interrupt = True

    def reduce(self, ctx, presence, start, *args):
        calls.append(start)
        if interrupt and start >= FEBRUARY:
            raise WorkCancelledError
        return original(self, ctx, presence, start, *args)

    with patch.object(PresenceProvider, "_reduce", reduce):
        with pytest.raises(WorkCancelledError):
            await PresenceProvider(hass, timeline, checkpoints(storage)).collect(context())
        assert await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
        interrupt = False
        calls.clear()
        resumed = context()
        await PresenceProvider(hass, timeline, checkpoints(storage)).collect(resumed)
        assert min(calls) == FEBRUARY
        assert resumed.inputs.presence.seconds == {"not_home": 5400, "home": 1800}
        assert resumed.inputs.presence.longest_away == 5400
        calls.clear()
        repeated = context()
        await PresenceProvider(hass, timeline, checkpoints(storage)).collect(repeated)
        assert not calls
        assert repeated.inputs.presence == resumed.inputs.presence
        for cache in (checkpoints(storage, version=2), checkpoints(storage, revision="changed")):
            calls.clear()
            fresh = context()
            await PresenceProvider(hass, timeline, cache).collect(fresh)
            assert min(calls) == START
            assert fresh.inputs.presence == resumed.inputs.presence


async def test_phone_checkpoints_are_per_entity_and_exclude_arbitrary_labels(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "phone-resume")
    calls = []
    original = PresenceProvider._reduce
    interrupt = True

    def reduce(self, ctx, presence, start, *args):
        calls.append((presence.entity_id, start))
        if interrupt and presence.entity_id.endswith("spare_activity"):
            raise WorkCancelledError
        return original(self, ctx, presence, start, *args)

    with patch.object(PresenceProvider, "_reduce", reduce):
        with pytest.raises(WorkCancelledError):
            await PhoneActivityProvider(hass, timeline, checkpoints(storage)).collect(context())
        raw = await storage.get(checkpoints(storage).attempt, "S10", "2025-01")
        assert "private wifi" not in json.dumps(raw)
        assert "in_vehicle" in json.dumps(raw)
        interrupt = False
        calls.clear()
        resumed = context()
        await PhoneActivityProvider(hass, timeline, checkpoints(storage)).collect(resumed)
        assert all(entity_id.endswith("spare_activity") for entity_id, _ in calls)
        assert len(resumed.inputs.phone_activity) == 2
        assert all(
            data.seconds == {"in_vehicle": 1800, "still": 3600}
            for data in resumed.inputs.phone_activity.values()
        )


async def test_saved_provider_raw_days_coexist_in_one_month(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "raw-day-resume")
    rollups = RollupStorage(hass, "outside-period")
    await rollups.put("2025-01-01", {"timezone": "UTC"})
    start = START - timedelta(days=1)
    end = start + timedelta(hours=2)
    first = context(start, end)
    await SavedPersonalProvider(hass, timeline, rollups, "presence", checkpoints(storage)).collect(
        first
    )
    saved = await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
    assert len(saved) == 2
    with patch.object(PresenceProvider, "_reduce", side_effect=AssertionError("cached days")):
        second = context(start, end)
        await SavedPersonalProvider(
            hass, timeline, rollups, "presence", checkpoints(storage)
        ).collect(second)
    assert second.inputs.presence == first.inputs.presence


async def test_live_partial_month_is_read_again_when_more_history_becomes_available(
    hass: HomeAssistant,
    timeline: SourcePolicy,
    freezer: FrozenDateTimeFactory,
) -> None:
    storage = CheckpointStorage(hass, "live-presence")
    freezer.move_to(FEBRUARY + timedelta(minutes=30))
    await PresenceProvider(hass, timeline, checkpoints(storage)).collect(context())
    assert await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
    assert not await storage.get(checkpoints(storage).attempt, "S3", "2025-02")
    freezer.move_to(END)
    original = PresenceProvider._reduce
    calls = []

    def reduce(self, ctx, data, start, *args):
        calls.append(start)
        return original(self, ctx, data, start, *args)

    completed = context()
    with patch.object(PresenceProvider, "_reduce", reduce):
        await PresenceProvider(hass, timeline, checkpoints(storage)).collect(completed)
    assert min(calls) == FEBRUARY
    assert completed.inputs.presence.seconds == {"not_home": 5400, "home": 1800}


async def test_completed_month_at_exact_clock_boundary(
    hass: HomeAssistant,
    timeline: SourcePolicy,
    freezer: FrozenDateTimeFactory,
) -> None:
    storage = CheckpointStorage(hass, "presence-live-boundary")
    freezer.move_to(FEBRUARY)
    await PresenceProvider(hass, timeline, checkpoints(storage)).collect(context())
    assert await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
    assert not await storage.get(checkpoints(storage).attempt, "S3", "2025-02")


async def test_changed_recording_proof_invalidates_cached_presence(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "changed-recording")
    before = context()
    await PresenceProvider(hass, timeline, checkpoints(storage)).collect(before)

    def mark_crashed() -> None:
        with recorder_mock.engine.begin() as connection:
            connection.execute(
                RecorderRuns.__table__.update()
                .where(
                    RecorderRuns.run_id == 9000,
                )
                .values(closed_incorrect=True)
            )

    await async_recorder(hass, mark_crashed)
    after = context()
    with patch.object(
        PresenceProvider, "_reduce", side_effect=AssertionError("unverified session")
    ):
        await PresenceProvider(hass, timeline, checkpoints(storage)).collect(after)
    assert after.inputs.presence is None
    assert before.inputs.presence.longest_away == 5400


async def test_corruption_with_valid_digest_is_a_native_history_cache_miss(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "corrupt-presence")
    before = context()
    cache = checkpoints(storage)
    await PresenceProvider(hass, timeline, cache).collect(before)
    saved = await storage.get(cache.attempt, "S3", "2025-01")
    item = next(iter(saved.values()))
    item["data"]["seconds"] = {"not_home": -1}
    item["output"] = digest(item["data"])
    await storage.put(cache.attempt, "S3", "2025-01", saved)
    original = PresenceProvider._reduce
    calls = []

    def reduce(self, ctx, data, start, *args):
        calls.append(start)
        return original(self, ctx, data, start, *args)

    after = context()
    with patch.object(PresenceProvider, "_reduce", reduce):
        await PresenceProvider(hass, timeline, checkpoints(storage)).collect(after)
    assert min(calls) == START
    assert all(start < FEBRUARY for start in calls)
    assert after.inputs.presence == before.inputs.presence


async def test_current_privacy_guard_precedes_cached_personal_data(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "private-presence")
    await PresenceProvider(hass, timeline, checkpoints(storage)).collect(context())
    cache = checkpoints(storage)
    cache.guard = AsyncMock(side_effect=PermissionDeniedError("opted_out"))
    after = context()
    with (
        patch.object(PresenceProvider, "_reduce", side_effect=AssertionError("revoked history")),
        pytest.raises(PermissionDeniedError),
    ):
        await PresenceProvider(hass, timeline, cache).collect(after)
    assert after.inputs.presence is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("seconds", {"home": -1}),
        ("seconds", {"home": True}),
        ("seconds", {"home": float("nan")}),
        ("seconds", {"home": 8000}),
        ("home_days", ["2024-01-01"]),
        ("away_days", ["bad"]),
        ("home_days", ["2025-01-31", "2025-01-31"]),
        ("prefix_open", 1),
        ("recording_verified", None),
        ("observed_until", "2025-02-01T00:00:00"),
        ("observed_until", 1),
        ("longest_away", float("inf")),
        ("away_stretch", 5000),
    ],
)
def test_corrupt_presence_snapshot_is_rejected_atomically(field, value) -> None:
    data = Presence(
        "person.owner",
        {"not_home": 3600},
        longest_away=3600,
        away_stretch=3600,
        away_prefix=3600,
        observed_until=FEBRUARY,
        recording_verified=True,
    )
    raw = {**encode(data), field: value}
    assert restore(data, raw, Period(START, END)) is None
    assert data.seconds == {"not_home": 3600}


def test_phone_codec_canonicalizes_only_recognized_labels() -> None:
    data = Presence(
        "sensor.activity",
        {"in vehicle": 900, "In Vehicle": 900, "secret": 1800},
        observed_until=FEBRUARY,
        recording_verified=True,
    )
    raw = encode(data, ACTIVITIES)
    assert raw["seconds"] == {"in_vehicle": 1800}
    assert "secret" not in json.dumps(raw)
    assert restore(data, raw, Period(START, END), ACTIVITIES).seconds == {"in_vehicle": 1800}
    assert restore(data, {**raw, "seconds": {"secret": 1}}, Period(START, END), ACTIVITIES) is None


def test_snapshot_day_at_exclusive_month_end_is_rejected() -> None:
    data = Presence(
        "person.owner",
        {"not_home": 3600},
        away_days={"2025-02-01"},
        observed_until=FEBRUARY,
        recording_verified=True,
    )
    assert restore(data, encode(data), Period(START, FEBRUARY)) is None


def _snapshot(**changes) -> dict:
    data = Presence("person.owner", {}, recording_verified=True)
    return {**encode(data), **changes}


@pytest.mark.parametrize(
    "raw",
    [
        None,
        [],
        {key: value for key, value in _snapshot().items() if key != "seconds"},
        {**_snapshot(), "extra": 1},
        _snapshot(home_days="2025-01-31"),
        _snapshot(away_days=["2025-01-31", "2025-02-01", "2025-02-01"]),
        # Time cannot be attributed to labels without knowing how far history was read.
        _snapshot(seconds={"home": 60}, observed_until=None),
    ],
)
def test_malformed_presence_snapshot_shapes_are_rejected(raw) -> None:
    template = Presence("person.owner", {}, recording_verified=True)
    assert restore(template, raw, Period(START, END)) is None


def test_empty_snapshot_without_an_observation_boundary_restores() -> None:
    template = Presence("person.owner", {}, recording_verified=True)
    restored = restore(template, _snapshot(home_days=["2025-02-01"]), Period(START, END))
    assert restored is not None
    assert restored.observed_until is None
    assert restored.seconds == {}
    assert restored.home_days == {"2025-02-01"}
