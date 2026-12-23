"""Gatekeeper, phantom load, door left open and weekend house: evidence or a skip."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime, timedelta

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import (
    RecorderRuns,
    States,
    StatesMeta,
    Statistics,
    StatisticsMeta,
)
from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant
import pytest

from custom_components.ha_wrapped.engine.archetypes import choose
from custom_components.ha_wrapped.engine.fun import quip
from custom_components.ha_wrapped.engine.types import (
    SKIP_REASONS,
    Capability,
    Coverage,
    EntityActivity,
    Fact,
    Inputs,
    Period,
    PeriodContext,
    Skip,
    Statistic,
)
from custom_components.ha_wrapped.insights.habits import (
    HABIT_INSIGHTS,
    door_left_open,
    gatekeeper,
    phantom_load,
    weekend_house,
)
from custom_components.ha_wrapped.providers import activity_checkpoints
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.gates import is_unlock
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.providers.statistics_checkpoints import encode, restore
from custom_components.ha_wrapped.rollup_data import (
    encode as encode_day,
    merge_activity,
    reduce_activity,
)

from .test_activity import START, activity_context

HOUR = 3600


def skip_reason(insight, ctx: PeriodContext) -> str:
    """Return the SKIP_REASONS key an insight raises, failing if it returns instead."""
    with pytest.raises(Skip) as skip:
        insight(ctx)
    assert skip.value.reason in SKIP_REASONS
    return skip.value.reason


GAP_START, GAP_END = 4, 5
DOOR = "binary_sensor.door"
TIMELINE = {
    "lock.front": [
        (-1, "locked"),
        (1, "unlocking"),
        (1.01, "unlocked"),
        (2, "locked"),
        (3, "unlocked"),
        (3.5, "open"),  # A latch step after unlocking is not another unlock.
        (5, "unlocked"),  # Restart: a fresh row, not a transition.
        (6, "locked"),
    ],
    "cover.garage": [
        (-1, "closed"),
        (1, "opening"),
        (1.02, "open"),
        (2, "closing"),
        (2.02, "closed"),
        (5, "closed"),
        (6, "opening"),
        (6.02, "open"),
    ],
    DOOR: [
        (-1, "off"),
        (0.5, "on"),
        (1, "on"),  # Attribute update: the same open interval continues.
        (1.5, "off"),
        (2, "on"),  # Open until the session ends at 04:00.
        (5, "on"),  # Still open after restart, but the gap ends the interval.
        (6, "off"),
    ],
}
CLASSES = {"lock.front": "", "cover.garage": "garage", DOOR: "door"}


def seed_gates(engine) -> None:
    """Two recording sessions with a gap from 04:00 to 05:00."""
    with engine.begin() as conn:
        for run_id, (left, right) in enumerate(((-1, GAP_START), (GAP_END, 8)), 9100):
            conn.execute(
                RecorderRuns.__table__.insert(),
                {
                    "run_id": run_id,
                    "start": START + timedelta(hours=left),
                    "end": START + timedelta(hours=right),
                    "closed_incorrect": False,
                    "created": START + timedelta(hours=left),
                },
            )
        row_id = 9100
        for metadata_id, (entity_id, changes) in enumerate(TIMELINE.items(), 9100):
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": metadata_id, "entity_id": entity_id}
            )
            previous = None
            for hour, state in changes:
                conn.execute(
                    States.__table__.insert(),
                    {
                        "state_id": row_id,
                        "metadata_id": metadata_id,
                        "state": state,
                        "old_state_id": None if hour == GAP_END else previous,
                        "last_updated_ts": START.timestamp() + hour * HOUR,
                    },
                )
                previous, row_id = row_id, row_id + 1


async def gates(hass: HomeAssistant, recorder: Recorder) -> None:
    assert recorder.engine is not None
    await recorder.async_add_executor_job(seed_gates, recorder.engine)

    def load() -> None:
        with session_scope(hass=hass, read_only=True) as session:
            recorder.states_manager.load_from_db(session)

    await recorder.async_add_executor_job(load)
    for entity_id, device_class in CLASSES.items():
        hass.states.async_set(entity_id, "unknown", {"device_class": device_class})


def check(ctx: PeriodContext) -> None:
    activity = ctx.inputs.activity
    assert activity["lock.front"].unlocks == 2
    assert activity["cover.garage"].unlocks == 2
    assert activity[DOOR].unlocks == 0
    runs = activity[DOOR].open_runs
    assert max(end - start for start, end in runs) == 2 * HOUR  # Never joined across the gap.
    garage, lock = gatekeeper(ctx)[::-1]
    assert (lock.value, lock.details["kind"], lock.unit) == (2, "lock", "unlocks")
    assert (garage.value, garage.details["kind"]) == (2, "garage")
    door = door_left_open(ctx)[0]
    assert door.value == 2
    assert door.details["date"] == "2025-01-01"
    assert door.details["ranking"][0]["subject"] == DOOR


async def test_recorded_gates_and_open_intervals_stop_at_session_gaps(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await gates(hass, recorder_mock)
    ctx = activity_context()
    await ActivityProvider(hass).collect(ctx)
    check(ctx)
    fallback = activity_context()
    await ActivityProvider(hass, prefer_sql=False).collect(fallback)
    check(fallback)
    blocked = activity_context()
    await ActivityProvider(
        hass, SourcePolicy(blocked=frozenset({DOOR, "lock.front", "cover.garage"}))
    ).collect(blocked)
    assert not {DOOR, "lock.front", "cover.garage"} & set(blocked.inputs.activity)
    assert not gatekeeper(blocked)
    assert not door_left_open(blocked)


async def test_saved_days_keep_unlocks_and_open_runs(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await gates(hass, recorder_mock)
    policy = SourcePolicy()
    captured = activity_context()
    await ActivityProvider(hass, policy, capture=True).collect(captured)
    data = encode_day(captured, policy)
    assert all(len(row) == 8 for row in data["entities"]["lock.front"]["changes"])
    restored = activity_context()
    reduce_activity(restored, data, policy, {})
    check(restored)
    # Days saved before these counters existed cannot prove a lock leader or an open interval.
    legacy = deepcopy(data)
    for record in legacy["entities"].values():
        record.pop("open_runs")
        record["changes"] = [row[:7] for row in record["changes"]]
    old = activity_context()
    reduce_activity(old, legacy, policy, {})
    assert not old.inputs.activity["lock.front"].unlocks_complete
    assert skip_reason(gatekeeper, old) == "unlocks_not_counted"
    assert skip_reason(door_left_open, old) == "open_runs_not_recorded"
    assert "S12.open_runs" in old.inputs.unavailable
    personal = PeriodContext(captured.period, Inputs(), "user", "01" * 16)
    reduce_activity(personal, data, SourcePolicy(scope="user", user_id="01" * 16), {})
    assert all(not item.open_runs for item in personal.inputs.activity.values())


def test_monthly_checkpoints_validate_open_runs() -> None:
    period = Period(START, START + timedelta(days=1))
    item = EntityActivity(DOOR, "Door", device_class="door", unlocks=0)
    item.add("device", 1, 0, "2025-01-01", 1)
    item.add_open_runs([(START.timestamp(), START.timestamp() + HOUR)])
    inputs = Inputs(activity={DOOR: item})
    raw = activity_checkpoints.encode(inputs)
    restored = activity_checkpoints.restore(raw, period, SourcePolicy(), [DOOR], ({}, {}))
    assert restored is not None
    assert restored.activity[DOOR].open_runs == item.open_runs
    for runs in (
        [[START.timestamp() + HOUR, START.timestamp()]],
        [[START.timestamp() - 1, START.timestamp()]],
        [[0, 1]] * 4,
        [[START.timestamp()]],
        "x",
    ):
        broken = deepcopy(raw)
        broken["entities"][DOOR]["open_runs"] = runs
        assert not activity_checkpoints.restore(broken, period, SourcePolicy(), [DOOR], ({}, {}))
    broken = deepcopy(raw)
    broken["entities"][DOOR]["unlocks"] = 2
    assert activity_checkpoints.restore(broken, period, SourcePolicy(), [DOOR], ({}, {})) is None


def test_open_runs_join_touching_days_and_stay_bounded() -> None:
    day = 86400.0
    first = Inputs(activity={DOOR: EntityActivity(DOOR, "Door", device_class="door")})
    first.activity[DOOR].add_open_runs([(0, 10), (20, 25), (30, 31), (day - 5, day)])
    assert first.activity[DOOR].open_runs == [(0, 10), (20, 25), (day - 5, day)]
    second = Inputs(activity={DOOR: EntityActivity(DOOR, "Door", device_class="door")})
    second.activity[DOOR].add_open_runs([(day, day + 50), (day + 60, day + 61), (day, day)])
    merge_activity(first, second)
    # Open over midnight: one interval, not two.
    assert first.activity[DOOR].open_runs == [(0, 10), (day - 5, day + 50), (day + 60, day + 61)]


@pytest.mark.parametrize(
    ("entity_id", "old", "new", "expected"),
    [
        ("lock.a", "locked", "unlocked", True),
        ("lock.a", "unlocking", "unlocked", True),
        ("lock.a", "unlocked", "open", False),
        ("lock.a", "locked", "unlocking", False),
        ("cover.a", "opening", "open", True),
        ("cover.a", "closed", "opening", False),
        ("valve.a", "closed", "open", False),
    ],
)
def test_unlock_rule(entity_id: str, old: str, new: str, *, expected: bool) -> None:
    assert is_unlock(entity_id, old, new) is expected


def habits_context(**activity: EntityActivity) -> PeriodContext:
    ctx = PeriodContext(Period(START, START + timedelta(days=28)), Inputs())
    ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "Fixture")
    ctx.inputs.activity_sources = ("S3",)
    ctx.inputs.activity = dict(activity)
    return ctx


def test_gatekeeper_never_sums_locks_and_garages() -> None:
    ctx = habits_context(
        front=EntityActivity("lock.front", "Front", unlocks=9),
        back=EntityActivity("lock.back", "Back", unlocks=4),
        garage=EntityActivity("cover.garage", "Garage", device_class="garage", unlocks=3),
        blind=EntityActivity("cover.blind", "Blind", device_class="blind", unlocks=50),
    )
    lock, garage = gatekeeper(ctx)
    assert (lock.value, [row["value"] for row in lock.details["ranking"]]) == (9, [9, 4])
    assert (garage.value, len(garage.details["ranking"])) == (3, 1)
    ctx.inputs.activity["garage"].unlocks_complete = False
    assert [fact.details["kind"] for fact in gatekeeper(ctx)] == ["lock"]
    ctx.inputs.activity["front"].unlocks_complete = False
    assert skip_reason(gatekeeper, ctx) == "unlocks_not_counted"


def test_weekend_house_compares_only_observed_days() -> None:
    # January 2025: the 4th, 5th, 11th and 12th are weekend days.
    weekend = {f"2025-01-{day:02d}": 30 for day in (4, 5, 11, 12)}
    weekdays = {f"2025-01-{day:02d}": 10 for day in (6, 7, 8, 9)}
    ctx = habits_context(light=EntityActivity("light.a", "A", days={**weekend, **weekdays}))
    fact = weekend_house(ctx)[0]
    assert fact.value == 3
    assert fact.details["weekend_days"] == fact.details["weekday_days"] == 4
    # Missing weekdays are not zeros; too few observed days in a group skips the card.
    del ctx.inputs.activity["light"].days["2025-01-06"]
    assert skip_reason(weekend_house, ctx) == "weekend_too_few_days"
    # A partly observed weekend day does not count either.
    ctx.inputs.activity["light"].days["2025-01-10"] = 10
    ctx.inputs.activity_coverage = Coverage(
        START + timedelta(days=11, hours=6), ctx.period.end, None, "Fixture"
    )
    assert skip_reason(weekend_house, ctx) == "weekend_too_few_days"
    ctx.inputs.activity_coverage = None  # Nothing observed is ordinary missing data.
    assert not weekend_house(ctx)
    # Quiet weekdays leave nothing to divide by: ordinary missing data, not a short history.
    quiet = habits_context(light=EntityActivity("light.a", "A", days={**weekend, **weekdays}))
    quiet.inputs.activity["light"].days.update(dict.fromkeys(weekdays, 0))
    assert not weekend_house(quiet)


async def test_each_card_skips_without_its_input() -> None:
    ctx = habits_context()
    for insight in HABIT_INSIGHTS:
        if insight.id != "phantom_load":
            assert await insight.compute(ctx) == []
    assert skip_reason(phantom_load, ctx) == "grid_meter_not_configured"
    door = EntityActivity(DOOR, "Door", device_class="motion")
    door.add_open_runs([(START.timestamp(), START.timestamp() + HOUR)])
    assert not door_left_open(habits_context(door=door))
    closed = habits_context(door=EntityActivity(DOOR, "Door", device_class="door"))
    assert skip_reason(door_left_open, closed) == "no_open_intervals"


def grid(**values) -> Statistic:
    return Statistic("sensor.grid", "Grid", "kWh", "energy", START, START + timedelta(hours=8), 8)


def test_phantom_load_needs_one_configured_meter_and_a_floor() -> None:
    ctx = habits_context()
    stat = grid()
    ctx.inputs.statistics = {"sensor.grid": stat}
    # No Energy preferences: no grid import to read.
    assert skip_reason(phantom_load, ctx) == "grid_meter_not_configured"
    ctx.inputs.energy = {"import": ("sensor.missing",)}
    assert skip_reason(phantom_load, ctx) == "import_meters_missing"
    ctx.inputs.energy = {"import": ("sensor.grid",)}
    # No adjacent hours: no floor.
    assert skip_reason(phantom_load, ctx) == "grid_floor_hours_missing"
    stat.floor, stat.floor_at = 0.0, START
    # Zero import cannot reveal the standby draw.
    assert skip_reason(phantom_load, ctx) == "grid_floor_zero"
    stat.floor = 0.25
    fact = phantom_load(ctx)[0]
    assert (fact.value, fact.unit, fact.details["hour"]) == (250, "W", START.isoformat())
    ctx.inputs.energy = {"import": ("sensor.grid", "sensor.night")}
    # Separate meters' floors are never added.
    assert skip_reason(phantom_load, ctx) == "grid_meters_multiple"


async def test_real_statistics_floor_skips_hours_next_to_gaps(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    sums = {-1: 100, 0: 101, 1: 101.5, 2: 102.5, 4: 102.6, 5: 103.0}

    def seed_statistics() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            meta = {
                "id": 9900,
                "statistic_id": "sensor.grid",
                "source": "recorder",
                "unit_of_measurement": "kWh",
                "has_sum": True,
                "has_mean": False,
            }
            if "mean_type" in StatisticsMeta.__table__.columns:
                meta["mean_type"] = 0
            conn.execute(StatisticsMeta.__table__.insert(), meta)
            conn.execute(
                Statistics.__table__.insert(),
                [
                    {
                        "metadata_id": 9900,
                        "start_ts": (START + timedelta(hours=hour)).timestamp(),
                        "sum": value,
                    }
                    for hour, value in sums.items()
                ],
            )

    await recorder_mock.async_add_executor_job(seed_statistics)
    ctx = activity_context()
    ctx.inputs.energy = {"import": ("sensor.grid",)}
    await StatisticsProvider(hass).collect(ctx)
    stat = ctx.inputs.statistics["sensor.grid"]
    # 0.1 kWh after the missing 03:00 spans two hours and is skipped.
    assert stat.floor == pytest.approx(0.4)
    assert stat.floor_at == START + timedelta(hours=5)
    assert restore(stat, encode(stat)) == stat
    assert phantom_load(ctx)[0].value == pytest.approx(400)


def card(insight_id: str, value: float, **details) -> Fact:
    period = Period(START, START + timedelta(days=365))
    coverage = Coverage(START, START + timedelta(days=100), None, "Fixture")
    return Fact(insight_id, value, "", None, "", period, (), coverage, details)


@pytest.mark.parametrize(
    ("fact", "expected"),
    [
        (card("gatekeeper", 500, kind="lock"), "About 5 unlocks a day. Busy front door."),
        (
            card("gatekeeper", 40, kind="garage"),
            "Up and down 40 times. The garage door earned its keep.",
        ),
        (card("phantom_load", 125), "Even with everything off: about 3 kWh a day, just idling."),
        (card("door_left_open", 72), "Open for 3 days straight. Were you born in a barn?"),
        (card("door_left_open", 5), "5 hours open in one go. Shut the door, the heating's on!"),
        (card("weekend_house", 1.5), "1.5 times as busy at the weekend. Party house?"),
        (card("weekend_house", 0.5), "Quieter at the weekend. Everyone was out having fun."),
        (card("weekend_house", 1.1), "Weekend or weekday, the house kept the same pace."),
    ],
)
def test_habit_quips(fact: Fact, expected: str) -> None:
    assert quip(fact) == expected


def test_lock_quip_needs_a_day_of_history() -> None:
    fact = card("gatekeeper", 5, kind="lock")
    short = Fact(
        fact.insight_id,
        fact.value,
        fact.unit,
        None,
        "",
        fact.period,
        (),
        Coverage(START, START + timedelta(hours=2), None, "Fixture"),
        fact.details,
    )
    assert quip(short) is None


def test_weekend_warrior_personality() -> None:
    ctx = PeriodContext(Period(START, START + timedelta(days=365)), Inputs())
    result = choose(ctx, [card("weekend_house", 2.6)])
    assert result is not None
    assert result["headline"] == "Weekend Warrior"
    assert choose(ctx, [card("weekend_house", 1.2)]) is None


def test_local_dates_decide_weekends() -> None:
    assert date(2025, 1, 4).weekday() == 5
    assert datetime(2025, 1, 4, tzinfo=UTC).date().isoformat() == "2025-01-04"
    assert Capability.ACTIVITY in HABIT_INSIGHTS[0].requires
