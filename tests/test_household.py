"""Independent simultaneous timelines, saved-history privacy and local-day boundaries."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from functools import partial
import json
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Events, RecorderRuns, States, StatesMeta
from homeassistant.core import HomeAssistant
import pytest
from sqlalchemy import Engine, delete

from custom_components.ha_wrapped.engine.runner import generate
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext
from custom_components.ha_wrapped.household_data import (
    decode_household,
    encode_household,
    merge_household,
)
from custom_components.ha_wrapped.insights.household import all_tracked_away, days_someone_home
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.household import HouseholdPresenceProvider
from custom_components.ha_wrapped.providers.rollups import SavedHouseholdProvider
from custom_components.ha_wrapped.rollup import day_period
from custom_components.ha_wrapped.rollup_data import encode
from custom_components.ha_wrapped.rollup_storage import RollupStorage

from .test_activity import OTHER, START, USER, activity_context, seed

MEMBERS = {"person.first": USER, "person.second": OTHER}


def seed_household(engine: Engine) -> None:
    """Seed two timelines: both-away only 04:00-06:00; one unknown at 03:00-04:00."""
    with engine.begin() as conn:
        row_id = 9700
        for metadata_id, (entity_id, states) in enumerate(
            (
                ("person.first", [(-1, "home"), (2, "not_home"), (4, "not_home"), (6, "home")]),
                (
                    "person.second",
                    [(-1, "not_home"), (1, "home"), (3, "unknown"), (4, "Work"), (7, "home")],
                ),
            ),
            9700,
        ):
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": metadata_id, "entity_id": entity_id}
            )
            previous = None
            for hour, state in states:
                conn.execute(
                    States.__table__.insert(),
                    {
                        "state_id": row_id,
                        "metadata_id": metadata_id,
                        "state": state,
                        "old_state_id": previous,
                        "last_updated_ts": START.timestamp() + hour * 3600,
                    },
                )
                previous, row_id = row_id, row_id + 1


async def seeded_household(hass: HomeAssistant, recorder: Recorder) -> SourcePolicy:
    await seed(recorder, hass)
    assert recorder.engine is not None
    await recorder.async_add_executor_job(partial(seed_household, recorder.engine))
    return SourcePolicy(owners=MEMBERS)


async def test_presence_intersects_away_and_unions_home_days(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, policy).collect(ctx)
    data = ctx.inputs.household
    assert data is not None
    assert data.home_days == {entity_id: {"2025-01-01"} for entity_id in MEMBERS}
    assert data.away_seconds == 7200  # Not the sum of each person's individual away time.
    assert data.known_seconds == 7 * 3600  # Unknown 03:00-04:00 never proves absence.
    assert days_someone_home(ctx)[0].value == 1  # Two people home on one day still counts once.
    assert all_tracked_away(ctx)[0].value == 2
    assert all_tracked_away(ctx)[0].coverage.fraction is None
    story = await generate(
        hass,
        "home",
        2025,
        lambda _: None,
        period=ctx.period,
        providers=[HouseholdPresenceProvider(hass, policy)],
    )
    facts = [card["fact"] for card in story.cards if "fact" in card]
    assert {fact["insight_id"]: fact["value"] for fact in facts} == {
        "days_someone_home": 1,
        "all_tracked_away": 2,
    }
    payload = json.dumps(facts)
    assert all(
        secret not in payload for secret in (USER, OTHER, "person.first", "person.second", "Work")
    )


@pytest.mark.parametrize("kind", ["user", "entity", "unmapped"])
async def test_excluded_or_unmapped_person_suppresses_all_away(
    hass: HomeAssistant, recorder_mock: Recorder, kind: str
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    if kind == "user":
        policy = replace(policy, excluded_users=frozenset({OTHER}))
    elif kind == "entity":
        policy = replace(policy, patterns=("person.second",))
    else:
        policy = replace(policy, owners={**MEMBERS, "person.unmapped": None})
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, policy).collect(ctx)
    assert days_someone_home(ctx)[0].value == 1
    assert not all_tracked_away(ctx)
    assert ctx.inputs.household.away_seconds == 0
    assert "S3.household.away" in ctx.inputs.unavailable


async def test_missing_person_history_is_not_away(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    ctx = activity_context()
    await HouseholdPresenceProvider(
        hass, replace(policy, owners={**MEMBERS, "person.missing": "03" * 16})
    ).collect(ctx)
    assert days_someone_home(ctx)[0].value == 1
    assert not all_tracked_away(ctx)
    assert ctx.inputs.household.known_seconds == 0


async def test_restart_gaps_are_not_part_of_household_durations(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    policy = await seeded_household(hass, recorder_mock)

    def split() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            conn.execute(
                RecorderRuns.__table__.update().where(RecorderRuns.run_id == 9000),
                {"end": START + timedelta(hours=2)},
            )
            conn.execute(
                RecorderRuns.__table__.insert(),
                {
                    "run_id": 9700,
                    "start": START + timedelta(hours=4),
                    "end": START + timedelta(hours=8),
                    "closed_incorrect": False,
                },
            )

    await recorder_mock.async_add_executor_job(split)
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, policy).collect(ctx)
    assert ctx.inputs.household.away_seconds == 7200
    assert ctx.inputs.household.known_seconds == 6 * 3600


@pytest.mark.parametrize(("day", "hours"), [(date(2025, 3, 9), 23), (date(2025, 11, 2), 25)])
async def test_household_hours_follow_dst_day_length(
    hass: HomeAssistant, recorder_mock: Recorder, day: date, hours: int
) -> None:
    period = day_period(day, ZoneInfo("America/Denver"))

    def insert() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            conn.execute(
                RecorderRuns.__table__.insert(),
                {
                    "run_id": 9700,
                    "start": period.start,
                    "end": period.end,
                    "closed_incorrect": False,
                },
            )
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": 9700, "entity_id": "person.first"}
            )
            conn.execute(
                States.__table__.insert(),
                {
                    "state_id": 9700,
                    "metadata_id": 9700,
                    "state": "not_home",
                    "last_updated_ts": period.start.timestamp(),
                },
            )

    await recorder_mock.async_add_executor_job(insert)
    ctx = PeriodContext(period, Inputs())
    await HouseholdPresenceProvider(hass, SourcePolicy(owners={"person.first": USER})).collect(ctx)
    assert all_tracked_away(ctx)[0].value == hours
    assert not days_someone_home(ctx)


async def test_saved_household_survives_purge_and_opt_out_preserves_other_home_proofs(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    ctx = PeriodContext(Period(START, START + timedelta(days=1)), Inputs())
    await HouseholdPresenceProvider(hass, policy).collect(ctx)
    storage = RollupStorage(hass, "household-fixture")
    await storage.put("2025-01-01", encode(ctx, policy))

    def purge() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            conn.execute(delete(States))
            conn.execute(delete(Events))

    await recorder_mock.async_add_executor_job(purge)
    saved = replace(ctx, inputs=Inputs())
    with patch.object(
        HouseholdPresenceProvider,
        "collect",
        side_effect=AssertionError("saved whole day must not query raw history"),
    ):
        await SavedHouseholdProvider(hass, policy, storage).collect(saved)
    assert all_tracked_away(saved)[0].value == 2
    assert days_someone_home(saved)[0].sources == ("S12",)
    await storage.purge_user(OTHER)
    reloaded = RollupStorage(hass, "household-fixture")
    encoded = await reloaded.get("2025-01-01", "UTC")
    assert OTHER not in json.dumps(encoded)
    assert "person.second" not in json.dumps(encoded)
    after = replace(ctx, inputs=Inputs())
    await SavedHouseholdProvider(
        hass, replace(policy, excluded_users=frozenset({OTHER})), reloaded
    ).collect(after)
    assert days_someone_home(after)[0].value == 1
    assert not all_tracked_away(after)
    assert after.inputs.household.home_days == {"person.first": {"2025-01-01"}}


async def test_saved_group_is_invalidated_when_ownership_or_roster_changes(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, policy).collect(ctx)
    encoded = encode_household(ctx.inputs.household)
    changed = replace(policy, owners={"person.first": "03" * 16, "person.second": OTHER})
    data = decode_household(encoded, changed)
    assert not data.away_eligible
    assert data.away_seconds == data.known_seconds == 0
    assert data.home_days == {"person.second": {"2025-01-01"}}
    joined = merge_household(ctx.inputs.household, data)
    assert not joined.away_eligible
    assert joined.away_seconds == 0


async def test_optional_household_source_and_home_scope(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, SourcePolicy()).collect(ctx)
    assert "S3.household" in ctx.inputs.unavailable
    policy = await seeded_household(hass, recorder_mock)
    with patch.object(recorder_mock, "schema_version", 999):
        unknown = activity_context()
        await HouseholdPresenceProvider(hass, policy).collect(unknown)
    assert unknown.inputs.household is None
    assert "verified recording" in unknown.inputs.unavailable["S3.household"]
    with pytest.raises(PermissionDeniedError):
        await HouseholdPresenceProvider(hass, policy).collect(activity_context(user_id=USER))


def seed_second_day(engine: Engine) -> None:
    """Record another eight-hour session: both away for the first hour, then home."""
    start = START + timedelta(days=1)
    with engine.begin() as conn:
        conn.execute(
            RecorderRuns.__table__.insert(),
            {
                "run_id": 9700,
                "start": start,
                "end": start + timedelta(hours=8),
                "closed_incorrect": False,
            },
        )
        for offset, metadata_id in enumerate((9700, 9701)):
            for hour, state in ((0, "not_home"), (offset + 1, "home")):
                conn.execute(
                    States.__table__.insert(),
                    {
                        "metadata_id": metadata_id,
                        "state": state,
                        "last_updated_ts": (start + timedelta(hours=hour)).timestamp(),
                    },
                )


@pytest.mark.parametrize("saved_day", [date(2025, 1, 1), date(2025, 1, 2)])
async def test_saved_and_raw_intervals_are_disjoint_in_either_order(
    hass: HomeAssistant, recorder_mock: Recorder, saved_day: date
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_second_day, recorder_mock.engine))
    saved = PeriodContext(day_period(saved_day, ZoneInfo("UTC")), Inputs())
    await HouseholdPresenceProvider(hass, policy).collect(saved)
    storage = RollupStorage(hass, "mixed-household")
    await storage.put(saved_day.isoformat(), encode(saved, policy))
    whole = PeriodContext(Period(START, START + timedelta(days=2)), Inputs())
    await SavedHouseholdProvider(hass, policy, storage).collect(whole)
    assert days_someone_home(whole)[0].value == 2
    assert all_tracked_away(whole)[0].value == 3
    assert whole.inputs.household.known_seconds == 15 * 3600
    assert whole.inputs.household.sources == ("S12", "S3.household")


@pytest.mark.parametrize(
    ("kind", "hours"), [("legacy", 2), ("empty", 2), ("partial", 1), ("timezone", 1)]
)
async def test_legacy_empty_partial_and_changed_timezone_use_retained_history(
    hass: HomeAssistant, recorder_mock: Recorder, kind: str, hours: int
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    original = PeriodContext(day_period(date(2025, 1, 1), ZoneInfo("UTC")), Inputs())
    await HouseholdPresenceProvider(hass, policy).collect(original)
    data = encode(original, policy)
    if kind == "legacy":
        del data["household"]
    elif kind == "empty":
        data["household"] = None
    storage = RollupStorage(hass, "fallback-household")
    await storage.put("2025-01-01", data)
    period = original.period
    if kind == "partial":
        period = Period(START + timedelta(hours=4), START + timedelta(hours=5))
    elif kind == "timezone":
        period = day_period(date(2025, 1, 1), ZoneInfo("America/New_York"))
    ctx = PeriodContext(period, Inputs())
    await SavedHouseholdProvider(hass, policy, storage).collect(ctx)
    assert all_tracked_away(ctx)[0].value == hours
    assert ctx.inputs.household.sources == ("S3.household",)
    if kind == "timezone":
        assert "S12.timezone" in ctx.inputs.unavailable
    with pytest.raises(PermissionDeniedError):
        await SavedHouseholdProvider(hass, policy, storage).collect(activity_context(user_id=USER))


async def test_no_known_intervals_and_bounded_source_limit_do_not_fabricate_facts(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    policy = await seeded_household(hass, recorder_mock)
    assert recorder_mock.engine is not None

    def clear_states() -> None:
        with recorder_mock.engine.begin() as conn:
            conn.execute(delete(States))

    await recorder_mock.async_add_executor_job(clear_states)
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, policy).collect(ctx)
    assert ctx.inputs.household is None
    assert not days_someone_home(ctx)
    assert not all_tracked_away(ctx)
    with patch("custom_components.ha_wrapped.providers.household.MAX_HOUSEHOLD_SOURCES", 1):
        bounded = activity_context()
        await HouseholdPresenceProvider(hass, policy).collect(bounded)
    assert "limit" in bounded.inputs.unavailable["S3.household"]
