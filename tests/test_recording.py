"""Independent timelines for shutdown gaps, crashed runs and media attribute changes."""

from __future__ import annotations

from datetime import timedelta
from functools import partial
import json
from unittest.mock import patch

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import (
    RecorderRuns,
    StateAttributes,
    States,
    StatesMeta,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar, entity_registry as er
from sqlalchemy import Engine, select

from custom_components.ha_wrapped.insights.catalogue import lights_on_hours
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.personal import PresenceProvider
from custom_components.ha_wrapped.providers.recording import recording_windows
from custom_components.ha_wrapped.rollup_data import encode, reduce_activity

from .test_activity import START, USER, activity_context, seed


async def test_shutdown_gap_never_carries_a_state_into_the_next_run(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)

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
                    "run_id": 9001,
                    "start": START + timedelta(hours=4),
                    "end": START + timedelta(hours=8),
                    "closed_incorrect": False,
                },
            )

    await recorder_mock.async_add_executor_job(split)
    kitchen = ar.async_get(hass).async_create("Kitchen")
    light = er.async_get(hass).async_get_or_create(
        "light", "demo", "kitchen", suggested_object_id="kitchen"
    )
    er.async_get(hass).async_update_entity(light.entity_id, area_id=kitchen.id)
    ctx = activity_context()
    await ActivityProvider(hass).collect(ctx)
    assert ctx.inputs.uptime_seconds == 6 * 3600
    assert ctx.inputs.activity["light.kitchen"].seconds == {"on": 10800, "off": 7200}
    # Four recorded hours on, but one of them fell in the shutdown gap.
    lights = lights_on_hours(ctx)[0]
    assert lights.details["ranking"] == [{"label": "Kitchen", "value": 3.0}]
    excluded = activity_context()
    await ActivityProvider(hass, SourcePolicy(patterns=("light.*",))).collect(excluded)
    assert not lights_on_hours(excluded)
    # The old playing state predates the second session. No playback is assumed at restart.
    assert ctx.inputs.activity["media_player.tv"].seconds == {"playing": 7200, "paused": 10800}
    policy = SourcePolicy(scope="user", user_id=USER, owners={"person.owner": USER})
    personal = activity_context(user_id=USER)
    await PresenceProvider(hass, policy).collect(personal)
    assert personal.inputs.presence is not None
    assert personal.inputs.presence.recording_verified is True
    assert personal.inputs.presence.seconds == {"home": 14400, "Work": 7200}
    assert personal.inputs.presence.longest_away == 7200


async def test_crashed_and_orphan_runs_are_not_verified_uptime(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)

    def change() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            conn.execute(
                RecorderRuns.__table__.update().where(RecorderRuns.run_id == 9000),
                {"closed_incorrect": True},
            )
            conn.execute(
                RecorderRuns.__table__.insert(),
                {"run_id": 9001, "start": START, "end": None, "closed_incorrect": False},
            )

    await recorder_mock.async_add_executor_job(change)
    assert (
        await recorder_mock.async_add_executor_job(
            recording_windows, hass, START, START + timedelta(hours=8)
        )
        == []
    )
    ctx = activity_context()
    await ActivityProvider(hass).collect(ctx)
    assert ctx.inputs.uptime_seconds == 0
    assert ctx.inputs.activity["light.kitchen"].changes == 6
    assert not ctx.inputs.activity["light.kitchen"].seconds
    with patch.object(recorder_mock, "schema_version", 999):
        assert (
            await recorder_mock.async_add_executor_job(
                recording_windows, hass, START, START + timedelta(hours=8)
            )
            is None
        )


def seed_media(engine: Engine) -> None:
    """Add an attribute-only source change, keeping private payload fields as canaries."""
    with engine.begin() as conn:
        conn.execute(
            StateAttributes.__table__.insert(),
            [
                {
                    "attributes_id": 9900,
                    "shared_attrs": json.dumps(
                        {"app_name": "Music", "media_title": "Private title"}
                    ),
                },
                {
                    "attributes_id": 9901,
                    "shared_attrs": json.dumps(
                        {"source": "HDMI 1", "media_content_id": "private URL"}
                    ),
                },
            ],
        )
        old = conn.scalar(
            select(States.state_id).where(States.metadata_id == 9002, States.state == "playing")
        )
        conn.execute(
            States.__table__.update().where(States.state_id == old), {"attributes_id": 9900}
        )
        conn.execute(
            States.__table__.insert(),
            {
                "state_id": 9900,
                "metadata_id": 9002,
                "state": "playing",
                "old_state_id": old,
                "last_updated_ts": START.timestamp() + 2 * 3600,
                "attributes_id": 9901,
            },
        )


async def test_media_app_changes_split_playing_time_without_reading_titles(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_media, recorder_mock.engine))
    ctx = activity_context()
    policy = SourcePolicy()
    await ActivityProvider(hass, policy, capture=True).collect(ctx)
    media = ctx.inputs.activity["media_player.tv"]
    assert media.media_sources == {"Music": 7200, "HDMI 1": 10800}
    assert media.changes == 1  # Attribute-only source changes are not state transitions.
    assert "Private title" not in json.dumps(encode(ctx, policy))
    restored = activity_context()
    data = encode(ctx, policy)
    reduce_activity(restored, data, policy, {})
    assert restored.inputs.activity[media.entity_id].media_sources == media.media_sources
    assert restored.inputs.uptime_seconds == 8 * 3600
    del data["session_bounds"]
    legacy = activity_context()
    reduce_activity(legacy, data, policy, {})
    assert legacy.inputs.activity[media.entity_id].changes == 1
    assert not legacy.inputs.activity[media.entity_id].seconds
    assert "S12.sessions" in legacy.inputs.unavailable
    bounded = activity_context()
    with patch("custom_components.ha_wrapped.providers.activity.MAX_MEDIA_SOURCES", 1):
        await ActivityProvider(hass).collect(bounded)
    assert not bounded.inputs.activity[media.entity_id].media_sources
    assert bounded.inputs.activity[media.entity_id].media_incomplete
    assert "S3.media" in bounded.inputs.unavailable


async def test_vacuum_pause_resume_does_not_start_another_run(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)

    def add() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": 9950, "entity_id": "vacuum.robot"}
            )
            for hour, state in enumerate(
                ("docked", "cleaning", "paused", "cleaning", "returning", "docked", "cleaning")
            ):
                conn.execute(
                    States.__table__.insert(),
                    {
                        "state_id": 9950 + hour,
                        "metadata_id": 9950,
                        "state": state,
                        "old_state_id": 9949 + hour if hour else None,
                        "last_updated_ts": START.timestamp() + hour * 3600,
                    },
                )

    await recorder_mock.async_add_executor_job(add)
    ctx = activity_context()
    await ActivityProvider(hass, capture=True).collect(ctx)
    assert ctx.inputs.activity["vacuum.robot"].cleaning_starts == 2
    restored = activity_context()
    data = encode(ctx, SourcePolicy())
    reduce_activity(restored, data, SourcePolicy(), {})
    assert restored.inputs.activity["vacuum.robot"].cleaning_starts == 2


def seed_climate(engine: Engine) -> None:
    """Seed a thermostat whose mode (state) and action (attribute) disagree, with canaries."""
    actions = {
        9960: {"hvac_action": "heating", "friendly_name": "Private hall"},
        9961: {"hvac_action": "idle"},
        9962: {"hvac_action": "cooling"},
        9963: {"hvac_action": "fan"},
        9964: {"temperature": 21},
    }
    timeline = [
        (-1, "heat", 9960),  # Boundary state: heating from the period start.
        (1, "heat", 9961),
        (2, "cool", 9962),
        (3, "off", 9962),  # A stale action on a thermostat switched off does not count.
        (4, "fan_only", 9963),
        (5, "heat", 9964),  # No action reported: unknown, never heating.
        (5.5, "unavailable", 9960),
        (6, "heat", 9960),
    ]
    with engine.begin() as conn:
        conn.execute(
            StateAttributes.__table__.insert(),
            [
                {"attributes_id": key, "shared_attrs": json.dumps(value)}
                for key, value in actions.items()
            ],
        )
        conn.execute(
            StatesMeta.__table__.insert(), {"metadata_id": 9960, "entity_id": "climate.hall"}
        )
        for index, (hour, state, attributes) in enumerate(timeline):
            conn.execute(
                States.__table__.insert(),
                {
                    "state_id": 9960 + index,
                    "metadata_id": 9960,
                    "state": state,
                    "old_state_id": 9959 + index if index else None,
                    "last_updated_ts": START.timestamp() + hour * 3600,
                    "attributes_id": attributes,
                },
            )


async def test_climate_hvac_action_becomes_heating_and_cooling_seconds(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_climate, recorder_mock.engine))
    ctx = activity_context()
    policy = SourcePolicy()
    await ActivityProvider(hass, policy, capture=True).collect(ctx)
    climate = ctx.inputs.activity["climate.hall"]
    # Heating 00:00-01:00 and 06:00-08:00; cooling 02:00-03:00. Modes never count.
    assert climate.seconds == {"heating": 3 * 3600, "cooling": 3600}
    assert "Private hall" not in json.dumps(encode(ctx, policy))
    restored = activity_context()
    reduce_activity(restored, encode(ctx, policy), policy, {})
    assert restored.inputs.activity["climate.hall"].seconds == climate.seconds
    hass.states.async_set("climate.hall", "heat", {"hvac_action": "heating"})
    fallback = activity_context()
    with patch.object(recorder_mock, "schema_version", 999):
        await ActivityProvider(hass).collect(fallback)
    assert not fallback.inputs.activity["climate.hall"].seconds
    assert "heating or cooling" in fallback.inputs.unavailable["S3.climate"]
