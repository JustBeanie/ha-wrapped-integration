"""Door Dash, Checklist Champion and weekend share: owned sources only, counts never titles."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.components import todo
from homeassistant.components.recorder import Recorder
from homeassistant.core import HomeAssistant, State
import pytest

from custom_components.ha_wrapped.engine.types import (
    SKIP_REASONS,
    Coverage,
    EntityActivity,
    Inputs,
    InventoryCount,
    Period,
    PeriodContext,
    Presence,
    Skip,
)
from custom_components.ha_wrapped.insights.personal import (
    PERSONAL_INSIGHTS,
    my_checklist_champion,
    my_door_dash,
    my_weekend,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.providers.personal import (
    PersonalInventoryProvider,
    PresenceProvider,
)
from custom_components.ha_wrapped.providers.presence_checkpoints import encode, restore
from custom_components.ha_wrapped.rollup_data import (
    decode_presence,
    encode_presence,
    merge_presence,
)
from tests.test_activity import START, USER, activity_context, seed
from tests.test_personal import Todo, policy

ZONE = ZoneInfo("America/New_York")
MIDNIGHT = datetime(2025, 1, 1, 5, tzinfo=UTC)  # Local midnight in New York.
NEW = ("my_door_dash", "my_checklist_champion", "my_weekend")


def day(start: datetime = MIDNIGHT, *, user_id: str | None = USER) -> PeriodContext:
    return PeriodContext(
        Period(start, start + timedelta(days=1), ZONE),
        Inputs(),
        "user" if user_id else "home",
        user_id,
    )


def reduce(hass: HomeAssistant, ctx: PeriodContext, rows: list[tuple[float, str]]) -> Presence:
    data = Presence("person.owner", recording_verified=True)
    records = [
        State(data.entity_id, state, last_updated=ctx.period.start + timedelta(hours=hour))
        for hour, state in rows
    ]
    with patch(
        "custom_components.ha_wrapped.providers.personal.history.get_significant_states",
        return_value={data.entity_id: records},
    ):
        PresenceProvider(hass, policy())._reduce(ctx, data, ctx.period.start, ctx.period.end)
    return data


def test_door_dash_counts_observed_arrivals_and_turnarounds(hass: HomeAssistant) -> None:
    ctx = day()
    data = reduce(
        hass,
        ctx,
        [
            (0, "home"),
            (1, "not_home"),  # Left before any observed arrival: a first departure only.
            (3, "home"),
            (3 + 30 / 3600, "not_home"),  # A 30-second flicker is no turnaround.
            (4, "home"),
            (5.5, "Work"),  # 90 minutes home.
            (6, "unknown"),
            (7, "home"),  # Unknown before: not an observed arrival.
            (8, "not_home"),  # So no turnaround either.
            (9, "home"),
        ],
    )
    assert data.arrivals == 3
    assert data.arrival_hours == {"3": 1, "4": 1, "9": 1}
    assert data.fastest_turnaround == 5400
    assert data.first_departure == MIDNIGHT + timedelta(hours=1)
    assert data.arrived_at == MIDNIGHT + timedelta(hours=9)
    assert data.last_known == "home"
    ctx.inputs.presence = data
    data.coverage = Coverage(ctx.period.start, ctx.period.end, None, "test")
    fact = my_door_dash(ctx)[0]
    assert fact.value == 3
    assert fact.details["fastest_turnaround_minutes"] == 90
    assert fact.details["busiest_arrival_hour"] == 3  # Ties choose the earlier hour.
    assert fact.subject == "person.owner"
    # Checkpoints round-trip the carry state and reject impossible door data.
    restored = restore(Presence("person.owner", recording_verified=True), encode(data), ctx.period)
    assert restored is not None
    assert encode(restored) == encode(data)
    for change in (
        {"arrivals": 4},
        {"arrival_hours": {"24": 3}},
        {"last_known": "garage"},
        {"arrived_at": "2030-01-01T00:00:00+00:00"},
        {"home_open": 1},
    ):
        raw = encode(data)
        raw["door"] = {**raw["door"], **change}
        assert restore(Presence("person.owner", recording_verified=True), raw, ctx.period) is None
    old = encode(data)
    old["door"] = []
    assert restore(Presence("person.owner", recording_verified=True), old, ctx.period) is None
    del old["door"]
    assert restore(Presence("person.owner", recording_verified=True), old, ctx.period) is None


def test_door_dash_skips_without_evidence(hass: HomeAssistant) -> None:
    ctx = day()
    assert not my_door_dash(ctx)  # No presence source.
    ctx.inputs.presence = reduce(hass, ctx, [(0, "home"), (2, "not_home")])
    ctx.inputs.presence.coverage = Coverage(ctx.period.start, ctx.period.end, None, "test")
    with pytest.raises(Skip) as skip:
        my_door_dash(ctx)  # Never observed coming home.
    assert skip.value.reason == "no_arrivals"
    assert skip.value.message != SKIP_REASONS["insufficient_data"]
    gap = reduce(hass, ctx, [(0, "not_home")])
    assert gap.last_known == "away"
    with patch(
        "custom_components.ha_wrapped.providers.personal.history.get_significant_states",
        return_value={},
    ):
        PresenceProvider(hass, policy())._reduce(ctx, gap, ctx.period.start, ctx.period.end)
    assert (gap.last_known, gap.arrived_at, gap.home_open) == (None, None, False)


def test_saved_days_join_a_stay_across_midnight_but_not_a_gap() -> None:
    def saved(index: int, **door: object) -> Presence:
        start = MIDNIGHT + timedelta(days=index)
        values = {
            "seconds": {"home": 86400},
            "observed_until": start + timedelta(days=1),
            "arrivals": 0,
            "home_open": False,
            "last_known": "home",
            **door,
        }
        return decode_presence(encode_presence(Presence("person.owner", **values)))  # type: ignore[arg-type]

    evening = MIDNIGHT + timedelta(hours=20)
    first = saved(
        0, arrivals=1, arrival_hours={"20": 1}, arrived_at=evening, fastest_turnaround=7200
    )
    home_all_day = saved(1, home_open=True)
    leave = MIDNIGHT + timedelta(days=2, hours=8)
    third = saved(2, first_departure=leave, last_known="away")
    combined = merge_presence(first, home_all_day, MIDNIGHT + timedelta(days=1))
    assert combined.arrived_at == evening
    combined = merge_presence(combined, third, MIDNIGHT + timedelta(days=2))
    assert combined.fastest_turnaround == 7200
    assert combined.arrivals == 1
    assert combined.arrived_at is None
    quick = saved(0, arrivals=2, arrival_hours={"20": 2}, arrived_at=evening)
    after = saved(1, first_departure=evening + timedelta(hours=1), last_known="away")
    assert merge_presence(quick, after, MIDNIGHT + timedelta(days=1)).fastest_turnaround == 3600
    assert quick.arrival_hours == {"20": 2}
    # A gap (not contiguous) never becomes a turnaround.
    gapped = saved(0, arrivals=1, arrival_hours={"20": 1}, arrived_at=evening)
    later = saved(3, first_departure=leave + timedelta(days=1), last_known="away")
    assert merge_presence(gapped, later, MIDNIGHT + timedelta(days=3)).fastest_turnaround is None
    # Older saved days lack arrival tracking, so Door Dash skips rather than claiming zero.
    old = encode_presence(Presence("person.owner", arrivals=3, arrival_hours={"8": 3}))
    del old["door"]
    legacy = merge_presence(
        saved(0, arrivals=1, arrival_hours={"9": 1}), decode_presence(old), MIDNIGHT
    )
    assert not legacy.arrivals_known
    ctx = day()
    ctx.inputs.presence = legacy
    legacy.coverage = Coverage(ctx.period.start, ctx.period.end, None, "test")
    with pytest.raises(Skip) as skip:
        my_door_dash(ctx)
    assert skip.value.reason == "arrivals_not_tracked"
    assert skip.value.message != SKIP_REASONS["insufficient_data"]


async def test_checklist_champion_streaks_counts_only(hass: HomeAssistant) -> None:
    ctx = PeriodContext(
        Period(MIDNIGHT, MIDNIGHT + timedelta(days=30), ZONE), Inputs(), "user", USER
    )
    lists = {"todo.mine": Todo(), "todo.chores": Todo()}
    done = todo.TodoItemStatus.COMPLETED
    # 03:00 UTC on Jan 2 is still Jan 1 locally, so local dates decide the streak.
    lists["todo.mine"]._attr_todo_items = [
        todo.TodoItem("private task", status=done, completed=MIDNIGHT + timedelta(hours=1)),
        todo.TodoItem("private task 2", status=done, completed=MIDNIGHT + timedelta(hours=22)),
        todo.TodoItem("private task 3", status=done, completed=MIDNIGHT + timedelta(days=1)),
        todo.TodoItem("private task 4", status=done, completed=MIDNIGHT + timedelta(days=5)),
    ]
    lists["todo.chores"]._attr_todo_items = [
        todo.TodoItem("private chore", status=done, completed=MIDNIGHT + timedelta(days=2)),
        todo.TodoItem("private pending", status=todo.TodoItemStatus.NEEDS_ACTION),
    ]
    hass.data[todo.DATA_COMPONENT] = SimpleNamespace(get_entity=lambda entity_id: lists[entity_id])
    sources = PersonalSources((), ("todo.mine", "todo.chores"))
    await PersonalInventoryProvider(hass, policy(), sources).collect(ctx)
    assert ctx.inputs.todos["todo.mine"].days == {"2025-01-01", "2025-01-02", "2025-01-06"}
    fact = my_checklist_champion(ctx)[0]
    assert fact.value == 5
    assert fact.details == {"longest_streak": 3, "active_days": 4, "lists": 2}
    assert fact.subject is None
    assert "private" not in json.dumps(fact.as_dict(), default=str)
    assert not my_checklist_champion(day())  # No selected lists.
    empty = day()
    empty.inputs.todos["todo.mine"] = InventoryCount(
        "todo.mine", "Mine", 0, Coverage(MIDNIGHT, MIDNIGHT, None, "test")
    )
    with pytest.raises(Skip) as skip:
        my_checklist_champion(empty)  # Nothing completed.
    assert skip.value.reason == "no_tasks_completed"
    assert skip.value.message != SKIP_REASONS["insufficient_data"]
    blocked = day()
    await PersonalInventoryProvider(
        hass, policy(blocked=frozenset({"todo.mine", "todo.chores"})), sources
    ).collect(blocked)
    assert not my_checklist_champion(blocked)


def test_weekend_share_uses_local_dates_and_observed_days() -> None:
    ctx = day()
    ctx.inputs.activity_coverage = Coverage(MIDNIGHT, MIDNIGHT + timedelta(days=7), None, "test")
    ctx.inputs.activity["light.kitchen"] = EntityActivity(
        "light.kitchen", "Kitchen", days={"2025-01-01": 6, "2025-01-02": 2}
    )
    with pytest.raises(Skip) as skip:
        my_weekend(ctx)  # No weekend observed: never a claimed zero.
    assert skip.value.reason == "weekend_one_side_unobserved"
    assert skip.value.message != SKIP_REASONS["insufficient_data"]
    ctx.inputs.activity["switch.fan"] = EntityActivity(
        "switch.fan", "Fan", days={"2025-01-04": 2, "2025-01-05": 0}
    )
    fact = my_weekend(ctx)[0]
    assert fact.value == 20
    assert fact.details["weekend_days"] == 1  # A zero-count Sunday is not an observed day.
    assert fact.details["weekend_per_day"] == 2
    assert fact.details["weekday_per_day"] == 4
    assert fact.unit == "%"


async def test_another_users_data_never_appears(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    mine = activity_context(user_id=USER)
    await PresenceProvider(hass, policy(owners={"person.owner": USER})).collect(mine)
    assert mine.inputs.presence is not None
    assert mine.inputs.presence.arrivals == 1  # Seed: not_home at 02:00, home again at 06:00.
    assert my_door_dash(mine)[0].value == 1
    theirs = activity_context(user_id=USER)
    await PresenceProvider(hass, policy(owners={"person.owner": "other"})).collect(theirs)
    assert theirs.inputs.presence is None
    for ctx in (theirs, activity_context(), activity_context(user_id=USER)):
        for insight in PERSONAL_INSIGHTS:
            if insight.id in NEW:
                assert not await insight.compute(ctx)
    # A household or mismatched user context is rejected before any source is read.
    with pytest.raises(PermissionDeniedError):
        await PresenceProvider(hass, policy(owners={"person.owner": USER})).collect(
            activity_context()
        )
    with pytest.raises(PermissionDeniedError):
        await PersonalInventoryProvider(hass, policy(), PersonalSources((), ("todo.x",))).collect(
            PeriodContext(Period(START, START + timedelta(hours=1)), Inputs(), "user", "other")
        )
    # Computed facts from another user's inputs never surface in a home-scope context.
    home = activity_context()
    home.inputs.presence = mine.inputs.presence
    home.inputs.todos = {
        "todo.x": InventoryCount("todo.x", "X", 2, Coverage(START, START, None, "test"))
    }
    assert not my_door_dash(home)
    assert not my_checklist_champion(home)
