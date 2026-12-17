"""Execute production SELECTs on isolated MariaDB and PostgreSQL fixture databases."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
import json
import os
import re
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Base
from homeassistant.core import HomeAssistant
import pytest
from sqlalchemy import Column, Integer, MetaData, Table, create_engine, event, func, inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.household import HouseholdPresenceProvider
from custom_components.ha_wrapped.providers.query_budget import (
    RecorderReadError,
    RecorderReadTimeoutError,
    read_session,
)
from custom_components.ha_wrapped.rollup_data import encode
from custom_components.ha_wrapped.work import async_recorder

from .test_activity import START, USER, activity_context, seed_activity
from .test_household import MEMBERS, seed_household
from .test_recording import seed_climate, seed_media


@pytest.mark.parametrize("backend", ["MARIADB", "POSTGRESQL"])
async def test_live_database_queries(
    backend: str, hass: HomeAssistant, recorder_mock: Recorder, socket_enabled: None
) -> None:
    """Check arithmetic, JSON extraction, ancestry and SELECT-only access on each engine."""
    raw_url = os.environ.get(f"WRAPPED_TEST_{backend}_URL")
    if not raw_url:
        pytest.skip(f"No isolated {backend} fixture server configured")
    url = make_url(raw_url)
    # Never create or drop tables in an arbitrary configured database.
    assert url.database == "ha_wrapped_fixture"
    assert url.host in {"127.0.0.1", "localhost"}
    engine = create_engine(url)
    assert not inspect(engine).get_table_names(), "Fixture database must be empty"
    Base.metadata.create_all(engine)
    try:
        for seed in (seed_activity, seed_media, seed_climate, seed_household):
            seed(engine)
        statements: list[str] = []

        def capture(_conn: object, _cursor: object, statement: str, *_args: object) -> None:
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", capture)
        ctx = activity_context()
        with (
            patch.object(recorder_mock, "get_session", sessionmaker(bind=engine)),
            patch.object(recorder_mock, "dialect_name", engine.dialect.name),
        ):
            policy = SourcePolicy(owners={"person.owner": USER})
            provider = ActivityProvider(hass, policy, capture=True)
            assert await provider.async_oldest() == START - timedelta(hours=1)
            await provider.collect(ctx)
            personal = activity_context(user_id=USER)
            await ActivityProvider(hass, SourcePolicy(scope="user", user_id=USER)).collect(personal)
            local = replace(
                ctx,
                inputs=type(ctx.inputs)(),
                period=replace(ctx.period, zone=ZoneInfo("Asia/Kathmandu")),
            )
            await ActivityProvider(hass).collect(local)
            await assert_household_fixture(hass)
        event.remove(engine, "before_cursor_execute", capture)
        light = ctx.inputs.activity["light.kitchen"]
        encoded = encode(ctx, policy)
        assert "context_id" not in json.dumps(encoded)
        assert len(encoded["entities"]["light.kitchen"]["changes"]) == 4
        assert light.changes == 6
        assert light.causes == {"user": 3, "automation": 1, "device": 1, "unknown": 1}
        assert light.seconds == {"on": 14400, "off": 10800}
        assert light.hours == {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 7: 1}
        assert ctx.inputs.activity["media_player.tv"].media_sources == {
            "Music": 7200,
            "HDMI 1": 10800,
        }
        assert ctx.inputs.activity["climate.hall"].seconds == {"heating": 10800, "cooling": 3600}
        assert ctx.inputs.activity["sensor.counter"].hours == {0: 1}
        assert personal.inputs.action_days == {
            "2025-01-01": (START.timestamp(), START.timestamp() + 7 * 3600)
        }
        assert personal.inputs.user_action_counts == {USER: 3}
        assert local.inputs.activity["sensor.counter"].hours == {6: 1}
        assert ctx.inputs.events["automation_triggered"] == {"automation.motion": 1}
        assert ctx.inputs.events["homeassistant_start"] == {"homeassistant": 2}
        assert statements
        assert all(is_read_statement(query) for query in statements)
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


async def assert_household_fixture(hass: HomeAssistant) -> None:
    """Validate simultaneous interval arithmetic through the patched recorder engine."""
    ctx = activity_context()
    await HouseholdPresenceProvider(hass, SourcePolicy(owners=MEMBERS)).collect(ctx)
    assert ctx.inputs.household is not None
    assert ctx.inputs.household.away_seconds == 7200
    assert ctx.inputs.household.known_seconds == 7 * 3600
    assert ctx.inputs.household.home_days == {entity_id: {"2025-01-01"} for entity_id in MEMBERS}


def is_read_statement(query: str) -> bool:
    """Allow SELECTs and MariaDB's bounded per-statement wrapper, with no data writes."""
    if query.lstrip().upper().startswith("SELECT"):
        return True
    wrapped = re.fullmatch(
        r"SET STATEMENT max_statement_time=([0-9]+\.[0-9]{3}) FOR SELECT[\s\S]+", query
    )
    return wrapped is not None and 0 < float(wrapped[1]) <= 5


@pytest.mark.parametrize("backend", ["MARIADB", "POSTGRESQL"])
async def test_real_server_deadlines_restore_connection_state(  # noqa: PLR0915
    backend: str, hass: HomeAssistant, recorder_mock: Recorder, socket_enabled: None
) -> None:
    """Interrupt a real query, preserve stricter policy and return a writable connection."""
    raw_url = os.environ.get(f"WRAPPED_TEST_{backend}_URL")
    if not raw_url:
        pytest.skip(f"No isolated {backend} fixture server configured")
    url = make_url(raw_url)
    assert url.database == "ha_wrapped_fixture"
    assert url.host in {"127.0.0.1", "localhost"}

    def exercise() -> None:
        engine = create_engine(url, pool_size=1, max_overflow=0)
        assert not inspect(engine).get_table_names(), "Fixture database must be empty"
        metadata = MetaData()
        table = Table("wrapped_budget_fixture", metadata, Column("value", Integer))
        setting = "statement_timeout" if backend == "POSTGRESQL" else "max_statement_time"
        sleep = func.pg_sleep if backend == "POSTGRESQL" else func.sleep
        get_setting = (
            "SELECT setting FROM pg_settings WHERE name='statement_timeout'"
            if backend == "POSTGRESQL"
            else "SELECT @@session.max_statement_time"
        )
        metadata.create_all(engine)
        try:
            with engine.connect() as connection:
                original = float(connection.exec_driver_sql(get_setting).scalar_one())
            with patch.object(recorder_mock, "get_session", sessionmaker(bind=engine)):
                with (
                    pytest.raises(RecorderReadTimeoutError, match="execution budget"),
                    read_session(hass, seconds=0.03) as session,
                ):
                    session.scalar(select(sleep(1)))
                # The exact same pooled connection must have no surviving deadline/read-only state.
                with engine.begin() as connection:
                    assert float(connection.exec_driver_sql(get_setting).scalar_one()) == original
                    connection.execute(table.insert().values(value=1))
                    connection.scalar(select(sleep(0.05)))
                with (
                    pytest.raises(RecorderReadError, match="Only recorder SELECT"),
                    read_session(hass) as session,
                ):
                    session.execute(table.insert().values(value=2))
                # A user-supplied stricter timeout must not be relaxed by our five-second default.
                with engine.begin() as connection:
                    value = "20" if backend == "POSTGRESQL" else "0.0005"
                    connection.exec_driver_sql(f"SET SESSION {setting}={value}")
                strict_statements: list[str] = []

                def capture(_connection, _cursor, statement, *_args):
                    strict_statements.append(statement)

                event.listen(engine, "before_cursor_execute", capture)
                try:
                    with (
                        pytest.raises(RecorderReadTimeoutError, match="execution budget"),
                        read_session(hass, seconds=1) as session,
                    ):
                        session.scalar(select(sleep(0.1)))
                finally:
                    event.remove(engine, "before_cursor_execute", capture)
                assert strict_statements
                assert all("SET STATEMENT" not in query for query in strict_statements)
                with engine.begin() as connection:
                    expected = 20 if backend == "POSTGRESQL" else 0.0005
                    assert float(connection.exec_driver_sql(get_setting).scalar_one()) == expected
                    connection.exec_driver_sql(f"SET SESSION {setting}={original}")
                    assert connection.scalar(select(func.count()).select_from(table)) == 1
        finally:
            metadata.drop_all(engine)
            engine.dispose()

    await async_recorder(hass, exercise)
