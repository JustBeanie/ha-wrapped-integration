"""Recorder counts, duration boundaries, safe ancestry and schema-gated fallback."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import partial
import json
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.auth.models import User
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import (
    EventData,
    Events,
    EventTypes,
    RecorderRuns,
    States,
    StatesMeta,
)
from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sqlalchemy.engine import Engine

from custom_components.ha_wrapped.engine.story import Candidate, assemble
from custom_components.ha_wrapped.engine.types import (
    Capability,
    EntityActivity,
    Inputs,
    Period,
    PeriodContext,
)
from custom_components.ha_wrapped.insights.activity import (
    DETAIL_INSIGHTS,
    attribution_share,
    doors_opened,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy, async_source_policy
from custom_components.ha_wrapped.providers.activity import ActivityProvider, day_end
from custom_components.ha_wrapped.providers.attribution import (
    AUTOMATION,
    DEVICE,
    UNKNOWN,
    Attribution,
    ContextNode,
    ContextResolver,
    merge_node,
)

START = datetime(2025, 1, 1, tzinfo=UTC)
USER = "01" * 16
OTHER = "02" * 16


def binary(number: int) -> bytes:
    """Distinct deterministic recorder context identifiers."""
    return number.to_bytes(16, "big")


def seed_activity(engine: Engine) -> None:
    """Independent eight-hour timeline with known transitions, causes and durations."""
    with engine.begin() as conn:
        conn.execute(
            RecorderRuns.__table__.insert(),
            {
                "run_id": 9000,
                "start": START - timedelta(hours=1),
                "end": START + timedelta(hours=8),
                "closed_incorrect": False,
                "created": START - timedelta(hours=1),
            },
        )
        for index, entity_id in enumerate(
            ("light.kitchen", "person.owner", "media_player.tv", "sensor.counter"), 9000
        ):
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": index, "entity_id": entity_id}
            )
        row_id = 9000
        for metadata_id, changes in (
            (
                9000,
                [
                    (-1, "off", None, None),
                    (0, "on", USER, None),
                    (1 / 12, "on", USER, None),
                    (1, "off", None, 100),
                    (2, "on", None, 101),
                    (3, "off", None, None),
                    (4, "on", None, 999),
                    (5, "unknown", None, None),
                    (6, "off", None, None),
                    (7, "on", None, 102),
                    (8, "off", None, None),
                ],
            ),
            (
                9001,
                [
                    (-1, "home", None, None),
                    (2, "not_home", None, None),
                    (4, "Work", None, None),
                    (6, "home", None, None),
                ],
            ),
            (9002, [(-1, "playing", None, None), (5, "paused", None, None)]),
            (9003, [(-1, "0", None, None), (0.75, "1", None, None)]),
        ):
            previous_id = None
            for hour, state, user, parent in changes:
                conn.execute(
                    States.__table__.insert(),
                    {
                        "state_id": row_id,
                        "metadata_id": metadata_id,
                        "state": state,
                        "old_state_id": previous_id,
                        "last_updated_ts": START.timestamp() + hour * 3600,
                        "context_id_bin": binary(101 if parent == 101 else row_id),
                        "context_user_id_bin": bytes.fromhex(user) if user else None,
                        "context_parent_id_bin": binary(parent)
                        if parent and parent != 101
                        else None,
                    },
                )
                previous_id = row_id
                row_id += 1
        for index, event_type in enumerate(
            ("script_started", "automation_triggered", "homeassistant_start"), 9000
        ):
            conn.execute(
                EventTypes.__table__.insert(), {"event_type_id": index, "event_type": event_type}
            )
        events = [
            (100, "script_started", USER, None, "script.morning", -1),
            (101, "automation_triggered", USER, None, "automation.motion", 1),
            (102, "script_started", None, 100, "script.nested", 7),
            (103, "homeassistant_start", None, None, None, 0),
            (104, "homeassistant_start", None, None, None, 4),
        ]
        for offset, (context, event_type, user, parent, entity_id, hour) in enumerate(events, 9000):
            conn.execute(
                EventData.__table__.insert(),
                {
                    "data_id": offset,
                    "shared_data": json.dumps({"entity_id": entity_id}),
                },
            )
            conn.execute(
                Events.__table__.insert(),
                {
                    "event_id": offset,
                    "event_type_id": 9000
                    + ("script_started", "automation_triggered", "homeassistant_start").index(
                        event_type
                    ),
                    "time_fired_ts": START.timestamp() + hour * 3600,
                    "data_id": offset,
                    "context_id_bin": binary(context),
                    "context_user_id_bin": bytes.fromhex(user) if user else None,
                    "context_parent_id_bin": binary(parent) if parent else None,
                },
            )


def activity_context(*, user_id: str | None = None) -> PeriodContext:
    """Return a half-open period, independent of the machine's current time."""
    return PeriodContext(
        Period(START, START + timedelta(hours=8)), Inputs(), "user" if user_id else "home", user_id
    )


async def seed(recorder: Recorder, hass: HomeAssistant) -> None:
    """Insert through the real schema and refresh the helper's oldest-state bound."""
    assert recorder.engine is not None
    await recorder.async_add_executor_job(partial(seed_activity, recorder.engine))

    def load() -> None:
        with session_scope(hass=hass, read_only=True) as session:
            recorder.states_manager.load_from_db(session)

    await recorder.async_add_executor_job(load)


async def test_real_recorder_counts_and_durations(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context()
    await ActivityProvider(hass).collect(ctx)
    assert Capability.ACTIVITY in ctx.inputs.capabilities
    light = ctx.inputs.activity["light.kitchen"]
    assert light.changes == 6  # Attribute updates, unknown recovery and end boundary excluded.
    assert light.opened == 4
    assert light.causes == {"user": 3, "automation": 1, "device": 1, "unknown": 1}
    assert light.seconds == {"on": 4 * 3600, "off": 3 * 3600}
    assert light.hours == {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 7: 1}
    assert ctx.inputs.activity["person.owner"].seconds == {
        "home": 4 * 3600,
        "not_home": 2 * 3600,
        "Work": 2 * 3600,
    }
    assert ctx.inputs.activity["media_player.tv"].seconds["playing"] == 5 * 3600
    assert ctx.inputs.events == {
        "automation_triggered": {"automation.motion": 1},
        "script_started": {"script.nested": 1},
        "homeassistant_start": {"homeassistant": 2},
    }
    assert ctx.inputs.activity_coverage is not None
    assert (
        ctx.inputs.activity_coverage.fraction is None
    )  # Bounds cannot prove recording continuity.


async def test_personal_reduction_and_exclusions(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    policy = SourcePolicy(scope="user", user_id=USER, owners={"person.owner": USER})
    ctx = activity_context(user_id=USER)
    await ActivityProvider(hass, policy).collect(ctx)
    assert ctx.inputs.activity["light.kitchen"].changes == 3
    assert ctx.inputs.activity["light.kitchen"].causes == {"user": 3}
    assert not ctx.inputs.activity["light.kitchen"].seconds  # Household on-time is not personal.
    assert ctx.inputs.activity["person.owner"].seconds["Work"] == 7200
    assert "media_player.tv" not in ctx.inputs.activity
    assert not ctx.inputs.events
    excluded = activity_context()
    await ActivityProvider(
        hass,
        SourcePolicy(
            excluded_users=frozenset({USER}),
            patterns=("media_player.*", "sensor.*"),
            owners={"person.owner": USER},
        ),
    ).collect(excluded)
    assert set(excluded.inputs.activity) == {"light.kitchen"}
    assert excluded.inputs.activity["light.kitchen"].changes == 2
    assert "script_started" not in excluded.inputs.events
    assert "unresolved actors" in excluded.inputs.unavailable["S3.privacy"]
    assert "automation_triggered" not in excluded.inputs.events


async def test_schema_gate_and_helper_parity(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    await seed(recorder_mock, hass)
    # Helpers use the current entity inventory; the fixture has no registry rows.
    for entity_id in ("light.kitchen", "person.owner", "media_player.tv"):
        hass.states.async_set(entity_id, "unknown")
    ctx = activity_context()
    with (
        patch.object(recorder_mock, "schema_version", 999),
        patch.object(
            ActivityProvider,
            "_sql_metadata",
            side_effect=AssertionError("own SQL must be disabled"),
        ),
    ):
        await ActivityProvider(hass).collect(ctx)
    light = ctx.inputs.activity["light.kitchen"]
    assert light.changes == 6
    assert light.causes == {"unknown": 6}
    assert light.seconds == {"on": 4 * 3600, "off": 3 * 3600}
    assert "ancestry" in ctx.inputs.unavailable["S4.attribution"]
    assert "not loaded" in ctx.inputs.unavailable["S4.logbook"]
    assert ctx.inputs.activity_sources == ("S3.history",)


async def test_empty_and_wrong_scope(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    ctx = activity_context()
    with patch.object(ActivityProvider, "_sql_metadata", return_value=(None, None, [])):
        await ActivityProvider(hass).collect(ctx)
    assert ctx.inputs.unavailable["S3/S4"] == "No retained recorder history."
    with pytest.raises(PermissionDeniedError):
        await ActivityProvider(hass).collect(activity_context(user_id=USER))
    assert not SourcePolicy(scope="user").permits_cause(None)
    assert not SourcePolicy(scope="user").allows("light.any")


def test_context_resolution_safety() -> None:
    nodes = {
        "user": ContextNode(USER),
        "script": ContextNode(parent_id="user"),
        "automation": ContextNode(USER, "user", automation=True),
        "child": ContextNode(USER, "automation"),
        "broken": ContextNode(parent_id="missing"),
        "cycle": ContextNode(parent_id="cycle"),
        "conflict": ContextNode(USER, ambiguous=True),
        "other": ContextNode(OTHER),
        "mixed_users": ContextNode(USER, "other"),
    }
    calls = []

    def load(ids: set[str]) -> dict[str, ContextNode]:
        calls.append(ids)
        return {key: nodes[key] for key in ids if key in nodes}

    resolver = ContextResolver(load)
    resolver.prime(nodes)
    assert resolver.resolve("script", None, "user") == Attribution("user", USER)
    assert resolver.resolve("child", USER, "automation") == AUTOMATION
    for key in ("broken", "cycle", "conflict", "mixed_users"):
        assert resolver.resolve(key, None, None) == UNKNOWN
    assert resolver.resolve(None, None, None) == DEVICE
    assert resolver.resolve(None, USER, None) == Attribution("user", USER)
    assert resolver.resolve(None, None, "missing") == UNKNOWN
    resolver.prime(nodes)
    assert len(calls) == 2  # Missing ancestors are cached as missing, not queried repeatedly.
    assert merge_node(ContextNode(USER), ContextNode(OTHER)).ambiguous
    assert merge_node(ContextNode(parent_id="a"), ContextNode(parent_id="b")).ambiguous


def test_dst_day_chunks() -> None:
    for start, expected_hours in (
        (datetime(2025, 3, 9, 7, tzinfo=UTC), 23),
        (datetime(2025, 11, 2, 6, tzinfo=UTC), 25),
    ):
        assert (
            day_end(start, ZoneInfo("America/Denver")) - start
        ).total_seconds() == expected_hours * 3600


async def test_detail_insights_use_observed_numbers(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context()
    await ActivityProvider(hass).collect(ctx)
    candidates = []
    facts = {}
    for insight in DETAIL_INSIGHTS:
        for fact in await insight.compute(ctx):
            facts[fact.insight_id] = fact
            candidates.append(Candidate(insight, fact))
    assert {key: fact.value for key, fact in facts.items()} == {
        "total_changes": 11,
        "busiest_day": 11,
        "busiest_hour": 2,
        "most_toggled": 6,
        "media_played": 5,
        "attribution_share": pytest.approx(100 / 11),
        "automation_runs": 1,
        "script_runs": 1,
        "core_starts": 2,
    }
    assert facts["busiest_hour"].label.endswith("00:00")
    assert facts["attribution_share"].details["observed_changes"] == 11
    assert sum(
        row["value"] for row in facts["attribution_share"].details["ranking"]
    ) == pytest.approx(100)
    assert facts["attribution_share"].details["observed_counts"] == {
        "user": 3,
        "automation": 1,
        "device": 6,
        "unknown": 1,
    }
    assert facts["automation_runs"].sources == ("S4",)
    assert facts["total_changes"].sources == ("S3",)
    assert all(fact.coverage.fraction is None for fact in facts.values())
    assert assemble(ctx, candidates) == assemble(ctx, list(reversed(candidates)))
    ctx.inputs.activity["binary_sensor.door"] = EntityActivity(
        "binary_sensor.door", "Front door", changes=20, opened=9, device_class="door"
    )
    ctx.inputs.activity["binary_sensor.motion"] = EntityActivity(
        "binary_sensor.motion", "Motion", changes=100, opened=60, device_class="motion"
    )
    fact = doors_opened(ctx)[0]
    assert fact.value == 9
    assert [row["label"] for row in fact.details["ranking"]] == ["Front door"]


async def test_sparse_detail_never_invents_counts() -> None:
    ctx = activity_context()
    for insight in DETAIL_INSIGHTS:
        assert await insight.compute(ctx) == []
    ctx.inputs.activity["light.a"] = EntityActivity(
        "light.a", "A", changes=7, causes={"unknown": 7}
    )
    assert attribution_share(ctx) == []


async def test_ownership_and_entity_permissions(hass: HomeAssistant, hass_owner_user: User) -> None:
    hass_user = hass_owner_user
    phone = MockConfigEntry(domain="mobile_app", data={"user_id": hass_user.id})
    phone.add_to_hass(hass)
    unknown = MockConfigEntry(domain="mobile_app", data={})
    unknown.add_to_hass(hass)
    private = ar.async_get(hass).async_create("Private")
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone.entry_id,
        identifiers={("mobile_app", "test-phone")},
    )
    dr.async_get(hass).async_update_device(device.id, area_id=private.id)
    registry = er.async_get(hass)
    steps = registry.async_get_or_create(
        "sensor", "mobile_app", "steps", config_entry=phone, device_id=device.id
    )
    other = registry.async_get_or_create("sensor", "mobile_app", "unknown", config_entry=unknown)
    person = registry.async_get_or_create("person", "person", "missing")
    hass.states.async_set("person.owner", "home", {"user_id": hass_user.id, "latitude": 51.1234567})
    policy = await async_source_policy(hass, "user", hass_user.id)
    assert policy.allows(steps.entity_id)
    assert policy.allows("person.owner")
    assert not policy.allows(other.entity_id)
    assert not policy.allows(person.entity_id)
    assert not policy.allows("light.removed")  # No current HA permissions can be checked.
    assert "51.1234567" not in str(policy)
    home = await async_source_policy(hass, "home", None, excluded_areas=frozenset({private.id}))
    assert not home.allows(steps.entity_id)
    assert not SourcePolicy(unreadable=frozenset({"light.secret"})).allows("light.secret")
    assert not SourcePolicy(blocked=frozenset({"light.secret"})).allows("light.secret")
    assert not SourcePolicy(
        scope="user", user_id=OTHER, owners={steps.entity_id: hass_user.id}
    ).allows(steps.entity_id)
    for user_id, excluded in (
        (None, frozenset()),
        ("missing", frozenset()),
        (hass_user.id, frozenset({hass_user.id})),
    ):
        with pytest.raises(PermissionDeniedError):
            await async_source_policy(hass, "user", user_id, excluded_users=excluded)


async def test_adaptive_context_windows(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    await seed(recorder_mock, hass)
    ctx = activity_context()
    with patch("custom_components.ha_wrapped.providers.activity.MAX_CONTEXTS", 1):
        await ActivityProvider(hass).collect(ctx)
    assert ctx.inputs.activity["light.kitchen"].causes == {
        "user": 3,
        "automation": 1,
        "device": 1,
        "unknown": 1,
    }


async def test_logbook_fallback_counts_events(hass: HomeAssistant, recorder_mock: Recorder) -> None:
    assert await async_setup_component(hass, "automation", {})
    assert await async_setup_component(hass, "script", {})
    assert await async_setup_component(hass, "logbook", {})
    await hass.async_block_till_done()
    await seed(recorder_mock, hass)
    hass.states.async_set("light.kitchen", "unknown")
    ctx = activity_context()
    await ActivityProvider(hass, prefer_sql=False).collect(ctx)
    assert ctx.inputs.events == {
        "automation_triggered": {"automation.motion": 1},
        "script_started": {"script.nested": 1},
    }
    assert ctx.inputs.event_sources == ("S4.logbook",)


async def test_dense_context_limit_keeps_excess_unknown(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)

    def add() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            conn.execute(
                States.__table__.insert(),
                {
                    "state_id": 9990,
                    "metadata_id": 9000,
                    "state": "off",
                    "old_state_id": 9001,
                    "last_updated_ts": START.timestamp() + 0.25,
                    "context_id_bin": binary(9990),
                    "context_user_id_bin": bytes.fromhex(USER),
                },
            )

    await recorder_mock.async_add_executor_job(add)
    ctx = PeriodContext(Period(START, START + timedelta(seconds=1)), Inputs())
    with patch("custom_components.ha_wrapped.providers.activity.MAX_CONTEXTS", 1):
        await ActivityProvider(hass).collect(ctx)
    assert ctx.inputs.activity["light.kitchen"].causes == {"user": 1, "unknown": 1}
    assert "excess contexts" in ctx.inputs.unavailable["S4.attribution"]


async def test_personal_helpers_do_not_guess_actions(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    hass.states.async_set("person.owner", "unknown")
    hass.states.async_set("light.kitchen", "unknown")
    policy = SourcePolicy(scope="user", user_id=USER, owners={"person.owner": USER})
    ctx = activity_context(user_id=USER)
    await ActivityProvider(hass, policy, prefer_sql=False).collect(ctx)
    assert set(ctx.inputs.activity) == {"person.owner"}
    assert ctx.inputs.activity["person.owner"].changes == 0
    assert ctx.inputs.activity["person.owner"].seconds == {
        "home": 14400,
        "not_home": 7200,
        "Work": 7200,
    }


async def test_outside_retention_and_no_eligible_entities(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = PeriodContext(Period(START - timedelta(days=4), START - timedelta(days=3)), Inputs())
    await ActivityProvider(hass).collect(ctx)
    assert "outside retained" in ctx.inputs.unavailable["S3/S4"]
    empty = activity_context()
    await ActivityProvider(
        hass, SourcePolicy(patterns=("*",), excluded_users=frozenset({USER}))
    ).collect(empty)
    # Starts have no entity and remain eligible system events even if all entities are excluded.
    assert not empty.inputs.activity
    assert empty.inputs.events == {"homeassistant_start": {"homeassistant": 2}}


def test_deep_or_missing_context_stays_unknown() -> None:
    nodes = {str(index): ContextNode(parent_id=str(index + 1)) for index in range(20)}
    resolver = ContextResolver(lambda ids: {key: nodes[key] for key in ids if key in nodes})
    resolver.prime({"0"})
    assert resolver.resolve("0", None, "1") == UNKNOWN
    assert resolver.resolve("absent", None, "also_absent") == UNKNOWN
