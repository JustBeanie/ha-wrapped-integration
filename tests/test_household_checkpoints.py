"""Household checkpoints retain simultaneous evidence and reject stale rosters atomically."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import RecorderRuns, States
from homeassistant.core import HomeAssistant
import pytest

from custom_components.ha_wrapped.checkpoints import CheckpointSession, CheckpointStorage, digest
from custom_components.ha_wrapped.engine.types import (
    HouseholdPresence,
    Inputs,
    Period,
    PeriodContext,
)
from custom_components.ha_wrapped.models import RecapKey
from custom_components.ha_wrapped.providers import household
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.household import HouseholdPresenceProvider
from custom_components.ha_wrapped.providers.household_checkpoints import encode, restore
from custom_components.ha_wrapped.providers.rollups import SavedHouseholdProvider
from custom_components.ha_wrapped.rollup_storage import RollupStorage
from custom_components.ha_wrapped.work import WorkCancelledError, async_recorder
from tests.test_activity import OTHER, START as ORIGINAL_START
from tests.test_household import MEMBERS, seeded_household

FEBRUARY = datetime(2025, 2, 1, tzinfo=UTC)
START, END = FEBRUARY - timedelta(hours=4), FEBRUARY + timedelta(hours=4)


def context() -> PeriodContext:
    return PeriodContext(Period(START, END), Inputs())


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
async def timeline(hass: HomeAssistant, recorder_mock: Recorder) -> SourcePolicy:
    policy = await seeded_household(hass, recorder_mock)

    def shift() -> None:
        with recorder_mock.engine.begin() as connection:
            connection.execute(
                States.__table__.update()
                .where(
                    States.metadata_id.in_([9700, 9701]),
                )
                .values(
                    last_updated_ts=States.last_updated_ts
                    + (START - ORIGINAL_START).total_seconds()
                )
            )
            connection.execute(
                RecorderRuns.__table__.update()
                .where(
                    RecorderRuns.run_id == 9000,
                )
                .values(start=START - timedelta(hours=1), end=END)
            )

    await async_recorder(hass, shift)
    return policy


async def test_resume_preserves_unknown_gaps_simultaneous_away_and_member_days(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "household-resume")
    original = household.household_intervals
    calls = []
    interrupt = True

    def query(_hass, ids, span):
        calls.append(span.start)
        if interrupt and span.start >= FEBRUARY:
            raise WorkCancelledError
        return original(_hass, ids, span)

    with patch.object(household, "household_intervals", query):
        with pytest.raises(WorkCancelledError):
            await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(context())
        assert await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
        interrupt = False
        calls.clear()
        resumed = context()
        await HouseholdPresenceProvider(
            hass,
            timeline,
            checkpoints(CheckpointStorage(hass, "household-resume")),
        ).collect(resumed)
        assert calls == [FEBRUARY]
        data = resumed.inputs.household
        assert data.away_seconds == 7200
        assert data.known_seconds == 7 * 3600
        assert data.home_days == {key: {"2025-01-31", "2025-02-01"} for key in MEMBERS}
        calls.clear()
        repeated = context()
        await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(repeated)
        assert not calls
        assert repeated.inputs.household == data
        fresh = context()
        await HouseholdPresenceProvider(hass, timeline, checkpoints(storage, version=2)).collect(
            fresh
        )
        assert min(calls) == START
        assert fresh.inputs.household == data


async def test_changed_roster_cannot_restore_the_old_all_away_composite(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "household-roster")
    before = context()
    await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(before)
    assert before.inputs.household.away_seconds == 7200
    after = context()
    policy = replace(timeline, excluded_users=frozenset({OTHER}))
    # Deliberately keep the attempt namespace to exercise the record's own roster proof too.
    await HouseholdPresenceProvider(hass, policy, checkpoints(storage)).collect(after)
    assert after.inputs.household.members == {"person.first": MEMBERS["person.first"]}
    assert not after.inputs.household.away_eligible
    assert after.inputs.household.away_seconds == 0
    assert after.inputs.household.home_days == {"person.first": {"2025-01-31", "2025-02-01"}}


async def test_rehashed_invalid_member_record_is_recomputed_before_merge(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "household-corruption")
    before = context()
    cache = checkpoints(storage)
    await HouseholdPresenceProvider(hass, timeline, cache).collect(before)
    saved = await storage.get(cache.attempt, "S3", "2025-01")
    record = next(iter(saved.values()))
    record["data"]["home_days"]["person.unrelated"] = ["2025-01-31"]
    record["output"] = digest(record["data"])
    await storage.put(cache.attempt, "S3", "2025-01", saved)
    calls = []
    original = household.household_intervals

    def query(_hass, ids, span):
        calls.append(span.start)
        return original(_hass, ids, span)

    after = context()
    with patch.object(household, "household_intervals", query):
        await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(after)
    assert calls == [START]
    assert after.inputs.household == before.inputs.household


async def test_saved_provider_passes_checkpoints_to_raw_gaps(
    hass: HomeAssistant,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "household-raw-gap")
    rollups = RollupStorage(hass, "household-rollups")
    first = context()
    await SavedHouseholdProvider(hass, timeline, rollups, checkpoints(storage)).collect(first)
    with patch.object(household, "household_intervals", side_effect=AssertionError("cached gaps")):
        second = context()
        await SavedHouseholdProvider(hass, timeline, rollups, checkpoints(storage)).collect(second)
    assert first.inputs.household == second.inputs.household


async def test_changed_recording_boundary_recomputes_cached_member_proofs(
    hass: HomeAssistant,
    recorder_mock: Recorder,
    timeline: SourcePolicy,
) -> None:
    storage = CheckpointStorage(hass, "household-recording")
    before = context()
    await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(before)
    restarted = FEBRUARY + timedelta(minutes=30)

    def change_boundary() -> None:
        with recorder_mock.engine.begin() as connection:
            connection.execute(
                RecorderRuns.__table__.update()
                .where(
                    RecorderRuns.run_id == 9000,
                )
                .values(start=restarted)
            )

    await async_recorder(hass, change_boundary)
    after = context()
    await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(after)
    assert after.inputs.household.away_seconds == 0
    # Both midnight states precede the new session; fresh home states arrive at 02:00/03:00.
    assert after.inputs.household.known_seconds == 3600
    assert after.inputs.household.home_days == {key: {"2025-02-01"} for key in MEMBERS}
    assert after.inputs.household.coverage.start == restarted
    assert before.inputs.household.away_seconds == 7200


async def test_completed_month_at_exact_clock_boundary(
    hass: HomeAssistant,
    timeline: SourcePolicy,
    freezer: FrozenDateTimeFactory,
) -> None:
    storage = CheckpointStorage(hass, "household-live-boundary")
    freezer.move_to(FEBRUARY)
    await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(context())
    assert await storage.get(checkpoints(storage).attempt, "S3", "2025-01")
    assert not await storage.get(checkpoints(storage).attempt, "S3", "2025-02")
    freezer.move_to(END)
    calls = []
    original = household.household_intervals

    def query(_hass, ids, span):
        calls.append(span.start)
        return original(_hass, ids, span)

    after = context()
    with patch.object(household, "household_intervals", query):
        await HouseholdPresenceProvider(hass, timeline, checkpoints(storage)).collect(after)
    assert calls == [FEBRUARY]
    assert after.inputs.household.known_seconds == 7 * 3600
    assert after.inputs.household.away_seconds == 7200


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("known_seconds", -1),
        ("known_seconds", True),
        ("known_seconds", float("nan")),
        ("known_seconds", 10**1000),
        ("known_seconds", 100_000),
        ("away_seconds", float("inf")),
        ("away_seconds", 7201),
        ("away_eligible", 1),
        ("away_eligible", False),
        ("members", {"person.first": "a different owner"}),
        ("home_days", {"person.unrelated": ["2025-01-31"]}),
        ("home_days", {"person.first": ["2024-01-01"]}),
        ("home_days", {"person.first": ["bad"]}),
        ("home_days", {"person.first": ["2025-01-31", "2025-01-31"]}),
        ("home_days", {"person.first": []}),
    ],
)
def test_invalid_household_snapshot_is_an_atomic_cache_miss(field, value) -> None:
    data = HouseholdPresence(
        members=MEMBERS,
        home_days={"person.first": {"2025-01-31"}},
        known_seconds=7200,
        away_seconds=3600,
    )
    raw = {**encode(data), field: value}
    assert restore(data, raw, Period(START, END)) is None
    assert data.known_seconds == 7200
    assert data.home_days == {"person.first": {"2025-01-31"}}


def test_empty_and_ineligible_prefixes_have_stable_numeric_fingerprints() -> None:
    data = HouseholdPresence(members=MEMBERS, away_eligible=False)
    raw = encode(data)
    restored = restore(data, raw, Period(START, END))
    assert restored is not None
    assert digest(encode(restored)) == digest(raw)
    assert restore(data, {**raw, "away_seconds": 1}, Period(START, END)) is None


def test_snapshot_day_at_exclusive_month_end_is_rejected() -> None:
    data = HouseholdPresence(
        members=MEMBERS,
        home_days={"person.first": {"2025-02-01"}},
        known_seconds=3600,
    )
    assert restore(data, encode(data), Period(START, FEBRUARY)) is None
