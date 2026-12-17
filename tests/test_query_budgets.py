"""Real SQLite interruption, connection cleanup and fail-closed generation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
import logging
from threading import Event
from time import monotonic
from types import SimpleNamespace
from typing import Any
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
from sqlalchemy.pool import StaticPool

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


async def test_expired_outer_deadline_refuses_before_opening_a_session(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    token = query_budget._active_deadline.set(monotonic() - 1)
    try:
        with (
            patch.object(recorder_mock, "get_session", side_effect=AssertionError("No checkout")),
            pytest.raises(RecorderReadTimeoutError, match="execution budget"),
            read_session(hass, seconds=60),
        ):
            pytest.fail("A nested read outlived its parent's deadline")
    finally:
        query_budget._active_deadline.reset(token)


async def test_session_bound_to_a_borrowed_connection_is_refused(
    hass: HomeAssistant, recorder_mock: Recorder, file_engine: Engine
) -> None:
    def exercise() -> None:
        with file_engine.connect() as connection:
            with (
                patch.object(recorder_mock, "get_session", sessionmaker(bind=connection)),
                pytest.raises(RecorderReadError, match="own its transaction"),
                read_session(hass),
            ):
                pytest.fail("A caller-owned connection was accepted")
            connection.exec_driver_sql("INSERT INTO writable VALUES (1)")

    await async_recorder(hass, exercise)


async def test_nested_owned_reads_on_one_physical_sqlite_connection(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    def create() -> Engine:
        return create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )

    engine = await async_recorder(hass, create)

    def nested() -> None:
        with read_session(hass, seconds=0.03) as outer:
            assert outer.scalar(select(literal(1))) == 1
            raw = outer.connection().connection.driver_connection
            with read_session(hass, seconds=5) as inner:
                assert inner.connection().connection.driver_connection is raw
                assert inner.scalar(select(literal(2))) == 2
            # The inner lease restored the outer budget's handler and read-only flag.
            assert raw.execute("PRAGMA query_only").fetchone()[0] == 1
            outer.scalar(expensive_query())

    try:
        with patch.object(recorder_mock, "get_session", sessionmaker(bind=engine)):
            started = monotonic()
            with pytest.raises(RecorderReadTimeoutError, match="execution budget"):
                await async_recorder(hass, nested)
            assert monotonic() - started < 3
    finally:
        await async_recorder(hass, engine.dispose)


@pytest.mark.parametrize("fail_inside", [False, True])
async def test_sqlite_reset_failure_invalidates_the_connection(
    hass: HomeAssistant, file_engine: Engine, fail_inside: bool
) -> None:
    def broken() -> None:
        with read_session(hass) as session:
            raw = session.connection().connection.driver_connection
            raw.close()
            if fail_inside:
                raw.execute("SELECT 1")

    # A body failure wins over the reset failure; either way nothing private escapes.
    message = "could not be completed" if fail_inside else "could not be reset"
    with pytest.raises(RecorderReadError, match=message) as error:
        await async_recorder(hass, broken)
    assert error.value.__suppress_context__ or error.value.__context__ is None

    def reuse() -> None:
        with read_session(hass) as session:
            assert session.scalar(select(literal(42))) == 42

    await async_recorder(hass, reuse)
    assert not file_engine.pool.checkedout()


async def test_unsupported_dialect_has_no_read_budget(
    hass: HomeAssistant, file_engine: Engine
) -> None:
    def query() -> None:
        with read_session(hass) as session:
            session.scalar(select(literal(1)))

    with (
        patch.object(file_engine.dialect, "name", "oracle"),
        pytest.raises(RecorderReadError, match="no supported read execution budget"),
    ):
        await async_recorder(hass, query)
    assert not file_engine.pool.checkedout()


class _DriverError(Exception):
    """Stands in for a server driver's DB-API error."""


class _ServerDriver:
    """A DB-API connection that answers session control statements like a server would."""

    def __init__(
        self, dialect: str, rows: dict[str, tuple[Any, ...]], *, mariadb: bool = False
    ) -> None:
        self.dialect = SimpleNamespace(
            name=dialect, is_mariadb=mariadb, loaded_dbapi=SimpleNamespace(Error=_DriverError)
        )
        self.connection = SimpleNamespace(driver_connection=self)
        self.rows = rows
        self.statements: list[str] = []
        self.open_cursors = 0
        self.fail: str | None = None
        self.invalidated = False

    def cursor(self) -> _ServerDriver:
        self.open_cursors += 1
        return self

    def execute(self, statement: str) -> None:
        self.statements.append(statement)
        if self.fail and statement.startswith(self.fail):
            raise _DriverError("private server detail")
        self.description = [("value",)] if statement in self.rows else None

    def fetchone(self) -> tuple[Any, ...]:
        return self.rows[self.statements[-1]]

    def close(self) -> None:
        self.open_cursors -= 1

    def invalidate(self) -> None:
        self.invalidated = True


PG_TIMEOUT = "SELECT setting FROM pg_settings WHERE name='statement_timeout'"


def _limited(driver: _ServerDriver, seconds: float = 10) -> tuple[str, list[str]]:
    with query_budget._server(driver, query_budget._Budget(seconds)) as limit:
        statement = limit("SELECT 1")
        during = list(driver.statements)
    assert driver.open_cursors == 0
    return statement, during


@pytest.mark.parametrize(("server", "expected"), [("0", None), ("500", 500)])
def test_postgresql_statement_timeout_is_local_and_never_loosened(
    server: str, expected: int | None
) -> None:
    driver = _ServerDriver("postgresql", {PG_TIMEOUT: (server,)})
    statement, during = _limited(driver)
    assert statement == "SELECT 1"
    assert during[:2] == ["SET TRANSACTION READ ONLY", PG_TIMEOUT]
    milliseconds = int(during[2].removeprefix("SET LOCAL statement_timeout="))
    if expected is None:
        assert 9_000 < milliseconds <= 10_000
    else:
        assert milliseconds == expected
    # Transaction-local settings vanish on rollback; nothing is restored by hand.
    assert driver.statements == during


@pytest.mark.parametrize(("server", "expected"), [(0, None), (250, 250)])
def test_mysql_session_timeout_is_restored(server: int, expected: int | None) -> None:
    variable = "SELECT @@session.max_execution_time"
    driver = _ServerDriver("mysql", {variable: (server,)})
    statement, during = _limited(driver)
    assert statement == "SELECT 1"
    assert during[:2] == ["START TRANSACTION READ ONLY", variable]
    milliseconds = int(during[2].removeprefix("SET SESSION max_execution_time="))
    if expected is None:
        assert 9_000 < milliseconds <= 10_000
    else:
        assert milliseconds == expected
    assert driver.statements[3:] == [f"SET SESSION max_execution_time={server}"]


@pytest.mark.parametrize(("dialect", "flag"), [("mariadb", False), ("mysql", True)])
@pytest.mark.parametrize(("server", "wrapped"), [(0, True), (2, False), (60, True)])
def test_mariadb_limits_each_statement_unless_the_server_is_stricter(
    dialect: str, flag: bool, server: float, wrapped: bool
) -> None:
    variable = "SELECT @@session.max_statement_time"
    driver = _ServerDriver(dialect, {variable: (server,)}, mariadb=flag)
    statement, during = _limited(driver)
    assert during == ["START TRANSACTION READ ONLY", variable]
    if wrapped:
        prefix, _, rest = statement.partition(" FOR ")
        assert rest == "SELECT 1"
        assert 9 < float(prefix.removeprefix("SET STATEMENT max_statement_time=")) <= 10
    else:
        assert statement == "SELECT 1"
    assert driver.statements == during


def test_mysql_reset_failure_invalidates_the_connection() -> None:
    variable = "SELECT @@session.max_execution_time"
    driver = _ServerDriver("mysql", {variable: (0,)})
    with (
        pytest.raises(RecorderReadError, match="could not be reset") as error,
        query_budget._server(driver, query_budget._Budget(10)),
    ):
        driver.fail = "SET SESSION"
    assert driver.invalidated
    assert "private" not in str(error.value)
    assert driver.open_cursors == 0


def test_mysql_reset_failure_keeps_the_original_error() -> None:
    variable = "SELECT @@session.max_execution_time"
    driver = _ServerDriver("mysql", {variable: (0,)})

    def timed_out_read() -> None:
        with query_budget._server(driver, query_budget._Budget(10)):
            driver.fail = "SET SESSION"
            raise RecorderReadTimeoutError("Recorder read exceeded its execution budget")

    with pytest.raises(RecorderReadTimeoutError):
        timed_out_read()
    assert driver.invalidated
