"""Real SQLite interruption, connection cleanup and fail-closed generation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
import logging
from threading import Event
from time import monotonic
from unittest.mock import patch

from homeassistant.components.recorder import Recorder, get_instance
from homeassistant.components.recorder.db_schema import Base, States, StatesMeta
from homeassistant.components.recorder.util import execute_stmt_lambda_element
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    Table,
    create_engine,
    event,
    func,
    lambda_stmt,
    literal,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from custom_components.ha_wrapped.engine.types import EntityActivity, PeriodContext
from custom_components.ha_wrapped.models import JobState, Recap, RecapKey
from custom_components.ha_wrapped.providers import query_budget
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.query_budget import (
    RecorderReadError,
    RecorderReadTimeoutError,
    read_session,
)
from custom_components.ha_wrapped.work import WorkCancelledError, async_recorder, cancel_signal


def expensive_query(count: int = 1_000_000_000):
    numbers = select(literal(1).label("value")).cte("numbers", recursive=True)
    numbers = numbers.union_all(select(numbers.c.value + 1).where(numbers.c.value < count))
    return select(func.sum(numbers.c.value))


@pytest.fixture
async def file_engine(
    hass: HomeAssistant, recorder_mock: Recorder, tmp_path: object
) -> AsyncIterator[Engine]:
    def create() -> Engine:
        engine = create_engine(f"sqlite:///{tmp_path}/read-budget.db")
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE writable (value INTEGER)")
        return engine

    engine = await async_recorder(hass, create)
    with patch.object(recorder_mock, "get_session", sessionmaker(bind=engine)):
        yield engine
    await async_recorder(hass, engine.dispose)


async def test_actual_sqlite_deadline_and_reusable_connection(
    hass: HomeAssistant, file_engine: Engine
) -> None:
    def interrupted() -> None:
        with read_session(hass, seconds=0.03) as session:
            session.scalar(expensive_query())

    started = monotonic()
    with pytest.raises(RecorderReadTimeoutError, match="execution budget"):
        await async_recorder(hass, interrupted)
    assert monotonic() - started < 3

    def reuse() -> None:
        # An expired progress callback or query_only flag must not survive check-in.
        with file_engine.begin() as connection:
            connection.exec_driver_sql("INSERT INTO writable VALUES (42)")
            assert connection.scalar(expensive_query(20_000)) == 200_010_000
        with read_session(hass) as session:
            assert session.scalar(select(literal(42))) == 42
        assert not list(file_engine.dispatch.before_cursor_execute)

    await async_recorder(hass, reuse)


@pytest.mark.parametrize("inner_query", [False, True])
async def test_nested_sqlite_reads_restore_outer_deadline(
    hass: HomeAssistant, file_engine: Engine, inner_query: bool
) -> None:
    def nested() -> None:
        with read_session(hass, seconds=0.03) as outer:
            assert outer.scalar(select(literal(1))) == 1
            with read_session(hass, seconds=5) as inner:
                assert inner.scalar(select(literal(2))) == 2
                if inner_query:
                    inner.scalar(expensive_query())
            outer.scalar(expensive_query())

    # A nested lease cannot extend its parent's deadline, even on a second physical connection.
    started = monotonic()
    with pytest.raises(RecorderReadTimeoutError, match="execution budget"):
        await async_recorder(hass, nested)
    assert monotonic() - started < 3


async def test_shared_sqlite_handler_restores_the_outer_budget(hass: HomeAssistant) -> None:
    def nested() -> None:
        with read_session(hass, seconds=0.03) as outer:
            with read_session(hass) as inner:
                assert inner.scalar(select(literal(1))) == 1
            outer.scalar(expensive_query())

    with pytest.raises(RecorderReadTimeoutError, match="execution budget"):
        await async_recorder(hass, nested)


async def test_scoped_session_restores_its_original_bind_and_transaction_owner(
    hass: HomeAssistant,
) -> None:
    def exercise() -> None:
        session = get_instance(hass).get_session()
        bind = session.get_bind()
        for _ in range(4):
            with read_session(hass) as leased:
                assert leased.scalar(select(literal(42))) == 42
            assert session.get_bind() is bind
        # Refusing an unrelated caller's transaction must not close or roll it back.
        with session.begin():
            with (
                pytest.raises(RecorderReadError, match="own its transaction"),
                read_session(hass),
            ):
                pytest.fail("An unrelated transaction was accepted")
            assert session.in_transaction()
            assert session.scalar(select(literal(1))) == 1
        session.close()

    await async_recorder(hass, exercise)


async def test_query_parameters_are_hidden_even_with_sql_debug_logging(
    hass: HomeAssistant, file_engine: Engine, caplog: object
) -> None:
    caplog.set_level(logging.INFO, logger="sqlalchemy.engine")
    private_value = "private_household_entity_and_user"
    previous = file_engine.hide_parameters

    def query() -> None:
        with read_session(hass) as session:
            assert session.scalar(select(literal(private_value))) == private_value

    await async_recorder(hass, query)
    assert "SQL parameters hidden" in caplog.text
    assert private_value not in caplog.text
    assert file_engine.hide_parameters is previous


async def test_unconsumed_result_is_closed_before_the_connection_is_returned(
    hass: HomeAssistant, file_engine: Engine
) -> None:
    def exercise() -> None:
        with read_session(hass) as session:
            result = session.execute(select(literal(1)).union_all(select(literal(2))))
            assert next(result)[0] == 1
            assert not result.closed
        assert result.closed
        with file_engine.begin() as connection:
            connection.exec_driver_sql("INSERT INTO writable VALUES (42)")

    await async_recorder(hass, exercise)


async def test_metadata_extrema_do_not_scan_every_history_row(
    hass: HomeAssistant, file_engine: Engine
) -> None:
    def exercise() -> None:
        Base.metadata.create_all(file_engine)
        with file_engine.begin() as connection:
            connection.execute(
                StatesMeta.__table__.insert(), {"metadata_id": 1, "entity_id": "sensor.bulk"}
            )
            connection.execute(
                States.__table__.insert(),
                [
                    {"metadata_id": 1, "state": "on", "last_updated_ts": float(index)}
                    for index in range(10_000)
                ],
            )
        checks = []
        original = query_budget._Budget.interrupted

        def count(budget):
            checks.append(1)
            return original(budget)

        with patch.object(query_budget._Budget, "interrupted", count):
            assert ActivityProvider(hass)._sql_metadata() == (0.0, 9999.0, ["sensor.bulk"])
        # Count VM progress callbacks, rather than relying on CI machine wall-clock speed.
        # A full min/max scan of these 10,000 rows needs far more than 10,000 VM instructions.
        assert len(checks) < 10

    await async_recorder(hass, exercise)


async def test_sqlite_cancel_drains_the_query_before_returning(
    hass: HomeAssistant, file_engine: Engine
) -> None:
    entered, stop = Event(), Event()

    def started(_connection, _cursor, statement, *_args) -> None:
        if "numbers" in statement:
            entered.set()

    def query() -> None:
        with read_session(hass) as session:
            session.scalar(expensive_query())

    event.listen(file_engine, "before_cursor_execute", started)
    token = cancel_signal.set(stop)
    try:
        task = asyncio.create_task(async_recorder(hass, query))
        assert await asyncio.to_thread(entered.wait, 3)
        stop.set()
        with pytest.raises(WorkCancelledError):
            await task
    finally:
        cancel_signal.reset(token)
        event.remove(file_engine, "before_cursor_execute", started)
    assert not file_engine.pool.checkedout()


async def test_sqlite_stricter_connection_policy_is_preserved(
    hass: HomeAssistant, file_engine: Engine
) -> None:
    def exercise() -> None:
        with file_engine.connect() as connection:
            raw = connection.connection.driver_connection
            original_busy = raw.execute("PRAGMA busy_timeout").fetchone()[0]
            raw.execute("PRAGMA busy_timeout=7")
            raw.execute("PRAGMA query_only=ON")
        try:
            with read_session(hass, seconds=1) as session:
                raw = session.connection().connection.driver_connection
                assert raw.execute("PRAGMA busy_timeout").fetchone()[0] == 7
                assert raw.execute("PRAGMA query_only").fetchone()[0] == 1
                assert session.scalar(select(literal(42))) == 42
            with file_engine.connect() as connection:
                raw = connection.connection.driver_connection
                assert raw.execute("PRAGMA busy_timeout").fetchone()[0] == 7
                assert raw.execute("PRAGMA query_only").fetchone()[0] == 1
        finally:
            with file_engine.connect() as connection:
                raw = connection.connection.driver_connection
                raw.execute("PRAGMA query_only=OFF")
                raw.execute(f"PRAGMA busy_timeout={original_busy}")

    await async_recorder(hass, exercise)


async def test_read_only_guard_and_private_sql_failure_are_not_logged(
    hass: HomeAssistant, file_engine: Engine, caplog: object
) -> None:
    # Match production's non-debug SQL logging while checking exception handling.
    caplog.set_level(logging.WARNING, logger="sqlalchemy.engine")
    private_value = "private_entity_and_user_name"
    table = Table("writable", MetaData(), Column("value", Integer))

    def rejected_write() -> None:
        with read_session(hass) as session:
            session.execute(table.insert().values(value=1))

    with pytest.raises(RecorderReadError, match="Only recorder SELECT"):
        await async_recorder(hass, rejected_write)

    def private_failure() -> None:
        with read_session(hass) as session:
            session.scalar(select(func.nonexistent_function(literal(private_value))))

    with pytest.raises(RecorderReadError, match="could not be completed") as error:
        await async_recorder(hass, private_failure)
    assert private_value not in str(error.value)
    assert private_value not in caplog.text
    assert error.value.__suppress_context__


@pytest.mark.parametrize("orm_rows", [False, True])
@pytest.mark.parametrize("deadline_failure", [False, True])
async def test_native_retry_helper_cannot_log_or_retry_private_sql_errors(
    hass: HomeAssistant, file_engine: Engine, caplog: object, orm_rows: bool, deadline_failure: bool
) -> None:
    caplog.set_level(logging.WARNING, logger="sqlalchemy.engine")
    private_value = "private_query_parameter"
    statement = (
        expensive_query()
        if deadline_failure
        else select(func.nonexistent_function(literal(private_value)))
    )
    compiled = lambda_stmt(lambda: statement)
    original_connection_type = file_engine._connection_cls
    original_options = dict(file_engine.get_execution_options())
    attempts: list[str] = []

    def capture(_connection, _cursor, query, *_args):
        attempts.append(query)

    def query() -> None:
        with read_session(hass, seconds=0.03) as session:
            execute_stmt_lambda_element(session, compiled, orm_rows=orm_rows)

    event.listen(file_engine, "before_cursor_execute", capture)
    try:
        with pytest.raises(RecorderReadError):
            await async_recorder(hass, query)
    finally:
        event.remove(file_engine, "before_cursor_execute", capture)
    assert len(attempts) == 1
    assert "Error executing query" not in caplog.text
    assert private_value not in caplog.text
    assert file_engine._connection_cls is original_connection_type
    assert dict(file_engine.get_execution_options()) == original_options


@pytest.mark.parametrize("seconds", [0, -1, float("nan"), float("inf")])
async def test_invalid_budget_does_not_open_a_recorder_session(
    hass: HomeAssistant, recorder_mock: Recorder, seconds: float
) -> None:
    with (
        patch.object(recorder_mock, "get_session", side_effect=AssertionError("No checkout")),
        pytest.raises(ValueError, match="finite and positive"),
        read_session(hass, seconds=seconds),
    ):
        pytest.fail("Invalid budget was accepted")


async def test_connection_timeout_is_fatal_and_has_no_private_payload(
    hass: HomeAssistant, recorder_mock: Recorder, caplog: object
) -> None:
    with (
        patch.object(
            recorder_mock, "get_session", side_effect=TimeoutError("private-database-host")
        ),
        pytest.raises(RecorderReadError, match="could not be completed") as error,
        read_session(hass),
    ):
        pytest.fail("Connection timeout was accepted")
    assert "private-database-host" not in str(error.value)
    assert "private-database-host" not in caplog.text


async def test_timed_out_provider_cannot_publish_partial_facts(
    hass: HomeAssistant, setup_integration: MockConfigEntry, caplog: object
) -> None:
    jobs = setup_integration.runtime_data.jobs
    key = RecapKey("home", 2025)
    previous = Recap(key, datetime(2026, 1, 1, tzinfo=UTC), 1)
    await jobs._storage.save(previous)
    ready_before = hass.states.get("event.ha_wrapped_recap").state

    async def partial(_self: ActivityProvider, context: PeriodContext) -> None:
        context.inputs.activity["light.private_name"] = EntityActivity(
            "light.private_name", "private household", changes=100
        )
        raise RecorderReadTimeoutError("Recorder read exceeded its execution budget")

    with patch.object(ActivityProvider, "collect", partial):
        job = jobs.async_start(key)
        await jobs.async_wait_stopped()
    assert job.state is JobState.ERROR
    assert await jobs._storage.get(key) == previous
    assert hass.states.get("event.ha_wrapped_recap").state == ready_before
    assert "private_name" not in caplog.text
