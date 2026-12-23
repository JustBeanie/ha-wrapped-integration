"""Personal facts use owned sources, explicit selections and dated observations only."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
import json
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.auth.models import User
from homeassistant.components import calendar, todo
from homeassistant.components.recorder import Recorder
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped.engine.archetypes import choose
from custom_components.ha_wrapped.engine.story import Candidate, assemble
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    Fact,
    Inputs,
    InventoryCount,
    Period,
    PeriodContext,
    Presence,
    Statistic,
)
from custom_components.ha_wrapped.insights.personal import (
    PERSONAL_INSIGHTS,
    my_actions,
    my_first_action,
    my_manual_share,
)
from custom_components.ha_wrapped.models import JobManager, JobState, RecapKey
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.privacy import PersonalSources, PrivacyPreferences
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.personal import (
    ManualShareProvider,
    PersonalInventoryProvider,
    PhoneActivityProvider,
    PresenceProvider,
    event_start,
)
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from tests.test_activity import START, USER, activity_context, seed
from tests.test_privacy import call


def policy(**kwargs: object) -> SourcePolicy:
    return SourcePolicy(scope="user", user_id=USER, **kwargs)


async def test_owned_presence_real_history(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context(user_id=USER)
    await PresenceProvider(hass, policy(owners={"person.owner": USER})).collect(ctx)
    data = ctx.inputs.presence
    assert data is not None
    assert data.seconds == {"home": 14400, "not_home": 7200, "Work": 7200}
    assert data.longest_away == 14400
    assert data.home_days == data.away_days == {"2025-01-01"}
    assert data.coverage.fraction is None
    assert Capability.PRESENCE in ctx.inputs.capabilities
    for source_policy in (
        policy(),
        policy(owners={"person.other": "other"}),
        policy(blocked=frozenset({"person.owner"}), owners={"person.owner": USER}),
    ):
        empty = activity_context(user_id=USER)
        await PresenceProvider(hass, source_policy).collect(empty)
        assert empty.inputs.presence is None
    with pytest.raises(PermissionDeniedError):
        await PresenceProvider(hass, policy()).collect(activity_context())


def test_presence_unknown_and_dst(hass: HomeAssistant) -> None:
    start = datetime(2025, 11, 2, 4, tzinfo=UTC)  # Local midnight before fallback.
    end = start + timedelta(hours=25)
    ctx = PeriodContext(Period(start, end, ZoneInfo("America/New_York")), Inputs(), "user", USER)
    data = Presence("person.owner")
    records = [
        State(
            data.entity_id,
            state,
            {"latitude": 50, "longitude": 60},
            last_updated=start + timedelta(hours=hour),
        )
        for hour, state in ((0, "home"), (2, "Work"), (3, "unknown"), (4, "not_home"), (6, "home"))
    ]
    provider = PresenceProvider(hass, policy())
    with patch(
        "custom_components.ha_wrapped.providers.personal.history.get_significant_states",
        return_value={data.entity_id: records},
    ) as helper:
        provider._reduce(ctx, data, start, end)
    assert data.seconds == {"home": 21 * 3600, "Work": 3600, "not_home": 7200}
    assert data.longest_away == 7200  # Unknown gap breaks the trip.
    assert data.home_days == data.away_days == {"2025-11-02"}
    assert helper.call_args.kwargs["no_attributes"] is True
    assert "latitude" not in repr(data)
    with patch(
        "custom_components.ha_wrapped.providers.personal.history.get_significant_states",
        return_value={},
    ):
        provider._reduce(ctx, data, start, end)
    assert data.away_stretch == 0
    assert event_start(date(2025, 11, 2), ZoneInfo("America/New_York")) == start
    assert event_start(start.replace(tzinfo=None), ZoneInfo("UTC")) is None
    assert event_start(start, ZoneInfo("UTC")) == start


class Calendar(calendar.CalendarEntity):
    """A real calendar type returning deliberately overlapping fixture responses."""

    _attr_name = "My calendar"

    def __init__(self, events: list[calendar.CalendarEvent]) -> None:
        """Keep responses and call windows observable."""
        self.events = events
        self.windows: list[tuple[datetime, datetime]] = []

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[calendar.CalendarEvent]:
        """Return the same events for every requested chunk."""
        self.windows.append((start_date, end_date))
        return self.events  # Deliberately overlapping provider responses.


class Todo(todo.TodoListEntity):
    """Expose dated completions through the actual HA entity interface."""

    _attr_name = "My list"


async def test_selected_inventories_dates_and_payload_minimization(hass: HomeAssistant) -> None:
    ctx = activity_context(user_id=USER)
    ctx = replace(ctx, period=replace(ctx.period, end=START + timedelta(days=8)))
    boundary = START + timedelta(days=7)
    entity = Calendar(
        [
            calendar.CalendarEvent(
                START - timedelta(days=1), START + timedelta(hours=1), "before period"
            ),
            calendar.CalendarEvent(
                START, START + timedelta(hours=1), "private appointment", location="private address"
            ),
            calendar.CalendarEvent(boundary, boundary + timedelta(hours=1), "private title"),
            calendar.CalendarEvent(
                ctx.period.end, ctx.period.end + timedelta(hours=1), "after period"
            ),
            calendar.CalendarEvent(date(2025, 1, 2), date(2025, 1, 3), "all day secret"),
        ]
    )
    # A misbehaving integration may bypass CalendarEvent's own timezone validation.
    entity.events.append(SimpleNamespace(start=START.replace(tzinfo=None)))
    listing = Todo()
    listing._attr_todo_items = [
        todo.TodoItem("private task", status=todo.TodoItemStatus.COMPLETED, completed=START),
        todo.TodoItem("undated", status=todo.TodoItemStatus.COMPLETED, due=START),
        todo.TodoItem(
            "naive", status=todo.TodoItemStatus.COMPLETED, completed=START.replace(tzinfo=None)
        ),
        todo.TodoItem("outside", status=todo.TodoItemStatus.COMPLETED, completed=ctx.period.end),
        todo.TodoItem("pending", status=todo.TodoItemStatus.NEEDS_ACTION, completed=START),
    ]
    hass.data[calendar.DATA_COMPONENT] = SimpleNamespace(get_entity=lambda _: entity)
    hass.data[todo.DATA_COMPONENT] = SimpleNamespace(get_entity=lambda _: listing)
    sources = PersonalSources(("calendar.mine",), ("todo.mine",))
    await PersonalInventoryProvider(hass, policy(), sources).collect(ctx)
    assert ctx.inputs.calendars["calendar.mine"].count == 3
    assert ctx.inputs.todos["todo.mine"].count == 1
    assert entity.windows == [(START, boundary), (boundary, ctx.period.end)]
    assert "attendance" in ctx.inputs.calendars["calendar.mine"].coverage.note
    assert "due dates are never" in ctx.inputs.unavailable["S11.todo.mine.dates"]
    assert "naive" in ctx.inputs.unavailable["S11.calendar.mine.dates"]
    assert "private" not in repr(ctx.inputs)
    denied = activity_context(user_id=USER)
    await PersonalInventoryProvider(
        hass, policy(blocked=frozenset({"calendar.mine", "todo.mine"})), sources
    ).collect(denied)
    assert not denied.inputs.calendars
    assert not denied.inputs.todos
    with pytest.raises(PermissionDeniedError):
        await PersonalInventoryProvider(hass, policy(), sources).collect(activity_context())


async def test_missing_inventory_and_independent_failures(hass: HomeAssistant) -> None:
    for sources in (PersonalSources(), PersonalSources(("calendar.missing",), ("todo.missing",))):
        ctx = activity_context(user_id=USER)
        await PersonalInventoryProvider(hass, policy(), sources).collect(ctx)
        assert not ctx.inputs.calendars
        assert not ctx.inputs.todos
        assert ctx.inputs.unavailable
    for error in (HomeAssistantError(), TimeoutError(), NotImplementedError()):
        entity = Calendar([])
        hass.data[calendar.DATA_COMPONENT] = SimpleNamespace(
            get_entity=lambda _, entity=entity: entity
        )
        with patch.object(entity, "async_get_events", side_effect=error):
            ctx = activity_context(user_id=USER)
            await PersonalInventoryProvider(
                hass, policy(), PersonalSources(("calendar.bad",))
            ).collect(ctx)
            assert (
                ctx.inputs.unavailable["S11.calendar.bad"] == "Selected calendar could not be read."
            )


async def test_personal_facts_and_deterministic_story(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context(user_id=USER)
    await ActivityProvider(hass, policy(owners={"person.owner": USER})).collect(ctx)
    await PresenceProvider(hass, policy(owners={"person.owner": USER})).collect(ctx)
    ctx.inputs.rooms = {"light.kitchen": "Kitchen"}
    ctx.inputs.statistics["sensor.steps"] = Statistic(
        "sensor.steps",
        "My phone",
        "steps",
        "steps",
        first=START,
        last=START + timedelta(hours=8),
        samples=8,
        total=1234,
        months={"2025-01": 1234},
    )
    ctx.inputs.capabilities = set(Capability)
    coverage = ctx.inputs.activity_coverage
    ctx.inputs.calendars["calendar.mine"] = InventoryCount("calendar.mine", "Mine", 2, coverage)
    ctx.inputs.todos["todo.mine"] = InventoryCount(
        "todo.mine", "Mine", 3, coverage, frozenset({"2025-01-01"})
    )
    ctx.inputs.activity["light.kitchen"].days["2025-01-04"] = 1  # A Saturday.
    ctx.inputs.phone_activity["sensor.activity"] = ctx.inputs.presence
    ctx.inputs.manual_share = (3, 6)
    candidates = [
        Candidate(insight, fact)
        for insight in PERSONAL_INSIGHTS
        for fact in await insight.compute(ctx)
    ]
    assert {item.fact.insight_id for item in candidates} == {
        insight.id for insight in PERSONAL_INSIGHTS
    }
    assert my_actions(ctx)[0].value == 3
    assert my_first_action(ctx)[0].details["display_value"] == "00:00"
    # A valid action at midnight must not be discarded as a numeric zero.
    cards = assemble(ctx, candidates)
    assert cards == assemble(ctx, list(reversed(candidates)))
    assert cards[0]["headline"] == "My Wrapped"
    assert len([card for card in cards if "fact" in card]) <= 14
    assert "private" not in json.dumps(cards)
    for insight in PERSONAL_INSIGHTS:
        assert not await insight.compute(activity_context())
        assert not await insight.compute(activity_context(user_id=USER))
    ctx.inputs.manual_share = (0, 6)
    assert my_manual_share(ctx)[0].value == 0


async def test_sources_api_own_only_persists_and_revokes_cache(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: User,
) -> None:
    hass.states.async_set("calendar.mine", "off", {"friendly_name": "Mine"})
    hass.states.async_set("todo.mine", "0")
    client = await hass_ws_client(hass)
    response = (await call(client, type="ha_wrapped/sources/get"))["result"]
    assert response["enabled"]
    assert len(response["candidates"]) == 2
    assert response["sources"] == PersonalSources().as_dict()
    payload = {
        "calendars": ["calendar.mine", "calendar.mine"],
        "todos": ["todo.mine"],
        "share_manual_actions": True,
    }
    assert (await call(client, type="ha_wrapped/sources/set", **payload))["success"]
    jobs = setup_integration.runtime_data.jobs
    saved = jobs.privacy.sources[hass_admin_user.id]
    assert saved == PersonalSources(("calendar.mine",), ("todo.mine",), True)
    reloaded = PrivacyPreferences(hass, setup_integration.entry_id)
    await reloaded.async_load()
    assert reloaded.sources == jobs.privacy.sources
    assert reloaded.revision == 1
    await call(client, type="ha_wrapped/sources/set", **payload)
    assert jobs.privacy.revision == 1  # Idempotent saves do not invalidate recaps.
    assert not (await call(client, type="ha_wrapped/sources/set", **payload, user_id="other"))[
        "success"
    ]
    assert not (await call(client, type="ha_wrapped/sources/get", user_id="other"))["success"]
    assert not (
        await call(
            client, type="ha_wrapped/sources/set", **{**payload, "calendars": ["light.wrong"]}
        )
    )["success"]
    assert not (
        await call(
            client, type="ha_wrapped/sources/set", **{**payload, "calendars": ["calendar.missing"]}
        )
    )["success"]
    with patch.object(jobs.privacy._store, "async_save", side_effect=OSError()):
        failed = await call(
            client, type="ha_wrapped/sources/set", **{**payload, "share_manual_actions": False}
        )
    assert not failed["success"]
    assert jobs.privacy.sources[hass_admin_user.id] == saved
    await jobs.async_set_opt_out(hass_admin_user.id, True)
    assert reloaded.sources == jobs.privacy.sources  # Opt-out preserves private selections.
    assert not (await call(client, type="ha_wrapped/sources/get"))["result"]["enabled"]
    assert not (await call(client, type="ha_wrapped/sources/set", **payload))["success"]
    await jobs.async_set_opt_out(hass_admin_user.id, False)
    key = RecapKey("user", 2025, hass_admin_user.id)
    jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await jobs.async_get_recap(key) is not None
    await jobs.async_set_sources(hass_admin_user.id, PersonalSources())
    assert await jobs.async_get_recap(key) is None


async def test_sources_change_during_generation(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_admin_user: User,
    blocked_job: object,
) -> None:
    jobs = setup_integration.runtime_data.jobs
    job = jobs.async_start(RecapKey("user", 2025, hass_admin_user.id))
    await hass.async_block_till_done()
    await jobs.async_set_sources(hass_admin_user.id, PersonalSources(share_manual_actions=True))
    blocked_job.set()
    await jobs.async_wait_stopped()
    assert job.state is JobState.CANCELLED
    assert await jobs._storage.get(job.key) is None


@pytest.mark.parametrize(
    ("insight_id", "value", "details", "expected"),
    [
        ("my_actions", 10, {"observed_days": 3, "hours": {22: 6}}, "Night Owl"),
        ("my_actions", 9, {"observed_days": 3, "hours": {22: 6}}, None),
        ("my_actions", 10, {"observed_days": 2, "hours": {22: 6}}, None),
        ("my_actions", 10, {"observed_days": 3, "hours": {22: 5}}, None),
        ("my_actions", 10, {"observed_days": 3, "climate_actions": 6}, "Climate Controller"),
        ("my_home_time", 60, {"known_hours": 80}, "Homebody"),
        ("my_home_time", 60, {"known_hours": 71}, None),
        ("my_home_time", 40, {"known_hours": 80}, None),
    ],
)
def test_personal_archetypes_evidence_thresholds(
    insight_id: str, value: float, details: dict, expected: str | None
) -> None:
    ctx = activity_context(user_id=USER)
    fact = Fact(
        insight_id,
        value,
        "",
        None,
        "",
        ctx.period,
        (),
        Coverage(START, ctx.period.end, None, "retained"),
        details,
    )
    result = choose(ctx, [fact])
    assert (result["headline"] if result else None) == expected
    assert choose(ctx, []) is None


def test_home_archetypes_need_valid_comparisons() -> None:
    ctx = activity_context()
    covered = Coverage(START, ctx.period.end, 1, "matched")
    fact = Fact(
        "energy_totals",
        90,
        "kWh",
        None,
        "",
        ctx.period,
        (),
        covered,
        {
            "group": "import",
            "comparison_valid": True,
            "compared_hours": 8760,
            "comparison_hours": 8760,
        },
        100,
    )
    assert choose(ctx, [fact])["headline"] == "Energy Saver"
    for invalid in (
        replace(fact, comparison=None),
        replace(fact, comparison=80),
        replace(fact, details={**fact.details, "comparison_valid": False}),
        replace(fact, details={"group": "import"}),
        replace(fact, details={**fact.details, "group": "solar"}),
        replace(fact, coverage=replace(covered, fraction=None)),
        replace(fact, coverage=replace(covered, fraction=0.89)),
    ):
        assert choose(ctx, [invalid]) is None
    share = replace(
        fact, insight_id="attribution_share", value=75, details={"observed_changes": 100}
    )
    assert choose(ctx, [share])["headline"] == "Tireless Automator"
    assert choose(ctx, [replace(share, details={"observed_changes": 99})]) is None
    gadget = replace(fact, insight_id="devices_added", value=5)
    # Ties keep the table order, which puts behaviour before inventory counts.
    assert choose(ctx, [gadget, share, fact])["headline"] == "Tireless Automator"
    assert choose(ctx, [gadget])["headline"] == "Gadget Collector"


async def test_manual_share_default_off_and_unanimous_consent(hass: HomeAssistant) -> None:
    async def reduce_actions(self: ActivityProvider, ctx: PeriodContext) -> None:
        assert self.manual_only
        ctx.inputs.user_action_counts = {USER: 3, "other": 2}
        ctx.inputs.activity_coverage = Coverage(START, ctx.period.end, None, "retained")

    with patch.object(ActivityProvider, "collect", reduce_actions):
        ctx = activity_context(user_id=USER)
        await ManualShareProvider(hass, policy(), frozenset()).collect(ctx)
        assert ctx.inputs.manual_share is None
        await ManualShareProvider(hass, policy(), frozenset({USER})).collect(ctx)
        assert ctx.inputs.manual_share is None
        await ManualShareProvider(hass, policy(), frozenset({USER, "other"})).collect(ctx)
        assert ctx.inputs.manual_share == (3, 5)
        assert my_manual_share(ctx)[0].value == 60
        assert "other" not in json.dumps(my_manual_share(ctx)[0].as_dict())
        assert not ctx.inputs.user_action_counts
        assert not ctx.inputs.activity
    for counts, unresolved in (({}, False), ({USER: 1}, True)):

        async def unavailable(
            self: ActivityProvider,
            ctx: PeriodContext,
            counts: dict = counts,
            unresolved: bool = unresolved,
        ) -> None:
            ctx.inputs.user_action_counts = counts
            if unresolved:
                ctx.inputs.unavailable["S4.attribution"] = "unresolved"

        ctx = activity_context(user_id=USER)
        with patch.object(ActivityProvider, "collect", unavailable):
            await ManualShareProvider(hass, policy(), frozenset({USER})).collect(ctx)
        assert ctx.inputs.manual_share is None
    with pytest.raises(PermissionDeniedError):
        await ManualShareProvider(hass, policy(), frozenset()).collect(activity_context())


async def test_manual_comparison_suppresses_real_unresolved_contexts(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context()
    await ActivityProvider(hass, manual_only=True).collect(ctx)
    assert ctx.inputs.user_action_counts == {USER: 3}
    assert "S4.attribution" in ctx.inputs.unavailable
    assert all(not item.seconds for item in ctx.inputs.activity.values())
    personal = activity_context(user_id=USER)
    await ManualShareProvider(hass, policy(), frozenset({USER})).collect(personal)
    assert personal.inputs.manual_share is None


async def test_owned_phone_activity_allowlist(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    await seed(recorder_mock, hass)
    registry = er.async_get(hass)
    entity = registry.async_get_or_create("sensor", "mobile_app", "phone_detected_activity")
    hass.states.async_set(entity.entity_id, "walking", {"friendly_name": "My phone"})
    records = [
        State(entity.entity_id, value, last_updated=START + timedelta(hours=hour))
        for hour, value in (
            (0, "walking"),
            (2, "in vehicle"),
            (3, "private wifi name"),
            (4, "unknown"),
            (5, "still"),
        )
    ]
    source = policy(owners={entity.entity_id: USER})
    with patch(
        "custom_components.ha_wrapped.providers.personal.history.get_significant_states",
        return_value={entity.entity_id: records},
    ):
        ctx = activity_context(user_id=USER)
        await PhoneActivityProvider(hass, source).collect(ctx)
    assert ctx.inputs.phone_activity[entity.entity_id].seconds == {
        "walking": 7200,
        "in_vehicle": 3600,
        "still": 10800,
    }
    assert ctx.inputs.source_names[entity.entity_id] == "My phone"
    assert Capability.PHONE in ctx.inputs.capabilities
    assert "private wifi" not in repr(ctx.inputs)
    with patch(
        "custom_components.ha_wrapped.providers.personal.history.get_significant_states",
        return_value={},
    ):
        ctx = activity_context(user_id=USER)
        await PhoneActivityProvider(hass, source).collect(ctx)
        assert not ctx.inputs.phone_activity
        assert "No recognized" in ctx.inputs.unavailable["S10.activity"]
    ctx = activity_context(user_id=USER)
    await PhoneActivityProvider(hass, policy(owners={entity.entity_id: "other"})).collect(ctx)
    assert not ctx.inputs.phone_activity


async def test_steps_owned_and_cumulative_baseline(hass: HomeAssistant) -> None:
    metadata = [
        {
            "statistic_id": entity_id,
            "statistics_unit_of_measurement": "steps",
            "has_sum": True,
            "has_mean": False,
        }
        for entity_id in ("sensor.mine", "sensor.other")
    ]
    rows = [
        {"start": (START + timedelta(hours=hour)).timestamp(), "sum": value}
        for hour, value in ((0, 1000), (1, 1050), (2, 1080))
    ]
    with (
        patch(
            "custom_components.ha_wrapped.providers.statistics.recorder_statistics.list_statistic_ids",
            return_value=metadata,
        ),
        patch(
            "custom_components.ha_wrapped.providers.statistics.recorder_statistics.statistics_during_period",
            return_value={"sensor.mine": rows},
        ),
    ):
        ctx = activity_context(user_id=USER)
        await StatisticsProvider(
            hass, policy(owners={"sensor.mine": USER, "sensor.other": "other"})
        ).collect(ctx)
    assert set(ctx.inputs.statistics) == {"sensor.mine"}
    assert (
        ctx.inputs.statistics["sensor.mine"].total == 80
    )  # First reading isn't 1000 fabricated steps.
    assert ctx.inputs.statistics["sensor.mine"].months == {"2025-01": 80}
    with patch(
        "custom_components.ha_wrapped.providers.statistics.recorder_statistics.list_statistic_ids",
        return_value=metadata,
    ):
        home = activity_context()
        await StatisticsProvider(hass).collect(home)
    assert not home.inputs.statistics


async def test_production_personal_job_and_reload(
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
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("user", 2025, hass_admin_user.id, start="2025-01-01", end="2025-01-02")
    job = jobs.async_start(key)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert job.state is JobState.READY
    recap = await jobs.async_get_recap(key)
    assert recap is not None
    assert any(card.get("fact", {}).get("insight_id") == "my_actions" for card in recap.cards)
    assert "S4.assist" in recap.unavailable
    reloaded = JobManager(hass, setup_integration)
    assert await reloaded.async_get_recap(key) == recap


async def test_local_hour_buckets_handle_quarter_hour_zones(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context()
    ctx = replace(ctx, period=replace(ctx.period, zone=ZoneInfo("Asia/Kathmandu")))
    await ActivityProvider(hass).collect(ctx)
    assert ctx.inputs.activity["sensor.counter"].hours == {6: 1}


async def test_source_selection_rechecks_read_permissions(
    hass: HomeAssistant,
    setup_integration: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_user: User,
    hass_read_only_access_token: str,
) -> None:
    hass.states.async_set("calendar.readable", "off")
    hass.states.async_set("calendar.private", "off")
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await setup_integration.runtime_data.jobs.async_set_sources(
        hass_read_only_user.id, PersonalSources(("calendar.private", "calendar.removed"))
    )
    with patch.object(
        type(hass_read_only_user.permissions),
        "check_entity",
        side_effect=lambda entity_id, _permission: entity_id != "calendar.private",
    ):
        result = (await call(client, type="ha_wrapped/sources/get"))["result"]
        assert [item["entity_id"] for item in result["candidates"]] == ["calendar.readable"]
        assert result["sources"]["calendars"] == []
        saved = await call(
            client,
            type="ha_wrapped/sources/set",
            calendars=["calendar.readable"],
            todos=[],
            share_manual_actions=False,
        )
        assert saved["success"]
        denied = await call(
            client,
            type="ha_wrapped/sources/set",
            calendars=["calendar.private"],
            todos=[],
            share_manual_actions=False,
        )
        assert not denied["success"]
    assert hass_read_only_user.id in setup_integration.runtime_data.jobs.privacy.sources
