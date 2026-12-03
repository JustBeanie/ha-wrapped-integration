"""Execution budgets on leased recorder read sessions, without engine-wide hooks."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
import math
import sqlite3
import sys
from time import monotonic
from typing import Any, Never, cast, override

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant
from sqlalchemy import event
from sqlalchemy.engine import Connection, CursorResult, ExecutionContext
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from custom_components.ha_wrapped.work import WorkCancelledError, cancel_signal, work_checkpoint

SQL_SECONDS = 5.0
SQLITE_INSTRUCTIONS = 1000
_active_deadline: ContextVar[float | None] = ContextVar("wrapped_read_deadline", default=None)


class RecorderReadError(Exception):
    """Abort generation after a failed read, without exposing SQL or partial reductions."""


class RecorderReadTimeoutError(RecorderReadError):
    """A bounded read did not finish; unlike optional-source errors this must not be swallowed."""


class _Budget:
    def __init__(self, seconds: float) -> None:
        self.deadline = monotonic() + seconds
        if (parent := _active_deadline.get()) is not None:
            self.deadline = min(self.deadline, parent)
        self.signal = cancel_signal.get()
        self.results: list[CursorResult[Any]] = []

    def interrupted(self) -> int:
        return int(bool(self.signal and self.signal.is_set()) or monotonic() >= self.deadline)

    def check(self) -> None:
        work_checkpoint()
        if monotonic() >= self.deadline:
            raise RecorderReadTimeoutError("Recorder read exceeded its execution budget")

    def milliseconds(self) -> int:
        self.check()
        return max(1, math.ceil((self.deadline - monotonic()) * 1000))


_sqlite_handlers: ContextVar[dict[sqlite3.Connection, _Budget] | None] = ContextVar(
    "wrapped_sqlite_handlers", default=None
)


def _read_error(err: Exception, budget: _Budget) -> Exception:
    if budget.signal and budget.signal.is_set():
        return WorkCancelledError()
    original = getattr(err, "orig", err)
    code = getattr(original, "sqlite_errorcode", None)
    state = getattr(original, "pgcode", None)
    number = original.args[0] if original.args else None
    if (
        budget.interrupted()
        or code in {5, 6, 9}
        or state == "57014"
        or (type(number) is int and number in {1969, 3024})
    ):
        return RecorderReadTimeoutError("Recorder read exceeded its execution budget")
    return RecorderReadError("Recorder read could not be completed")


class _ReadConnection(Connection):
    """Translate driver failures before native helper retry/logging can disclose their SQL."""

    @override
    def execute(self, *args: Any, **kwargs: Any) -> CursorResult[Any]:
        result = super().execute(*args, **kwargs)
        budget = cast(_Budget, self.get_execution_options()["ha_wrapped_read_budget"])
        budget.results.append(result)
        return result

    @override
    def _handle_dbapi_exception(self, *args: Any, **kwargs: Any) -> Never:
        try:
            super()._handle_dbapi_exception(*args, **kwargs)
        except SQLAlchemyError as err:
            budget = cast(_Budget, self.get_execution_options()["ha_wrapped_read_budget"])
            raise _read_error(err, budget) from None
        raise RecorderReadError("Recorder read could not be completed")


@contextmanager
def _lease(hass: HomeAssistant, budget: _Budget) -> Iterator[tuple[Session, bool]]:
    session = get_instance(hass).get_session()
    bind = session.get_bind()
    if session.in_transaction():
        parent = bind.get_execution_options().get("ha_wrapped_read_budget")
        if not isinstance(parent, _Budget):
            raise RecorderReadError("Recorder read session must own its transaction")
        previous = parent.deadline
        parent.deadline = min(previous, budget.deadline)
        try:
            yield session, False
        finally:
            parent.deadline = previous
        return
    if isinstance(bind, Connection):
        raise RecorderReadError("Recorder read session must own its transaction")
    # The view shares HA's pool/configuration and inherits its events. Its custom
    # connection class never changes the original engine or dialect dispatch.
    # Restore the bind because HA can reuse this scoped Session after close().
    read_engine = bind.execution_options(ha_wrapped_read_budget=budget)
    read_engine._connection_cls = _ReadConnection  # noqa: SLF001 -- private engine view only
    read_engine.hide_parameters = True
    session.bind = read_engine
    try:
        yield session, True
    finally:
        try:
            session.close()
        finally:
            session.bind = bind


def _control(connection: Connection, statement: str) -> Any:
    """Use an ordinary cursor even when the data query uses a server-side cursor."""
    raw: Any = connection.connection.driver_connection
    cursor = raw.cursor()
    try:
        cursor.execute(statement)
        return cursor.fetchone() if cursor.description else None
    finally:
        cursor.close()


@contextmanager
def _sqlite(connection: Connection, budget: _Budget) -> Iterator[Callable[[str], str]]:
    raw = cast(sqlite3.Connection, connection.connection.driver_connection)
    busy = int(raw.execute("PRAGMA busy_timeout").fetchone()[0])
    read_only = int(raw.execute("PRAGMA query_only").fetchone()[0])
    handlers = _sqlite_handlers.get()
    token = None
    if handlers is None:
        handlers = {}
        token = _sqlite_handlers.set(handlers)
    previous = handlers.get(raw)
    if previous is not None:
        budget.deadline = min(budget.deadline, previous.deadline)
    try:
        raw.execute(f"PRAGMA busy_timeout={min(busy, budget.milliseconds())}")
        raw.execute("PRAGMA query_only=ON")
        handlers[raw] = budget
        raw.set_progress_handler(budget.interrupted, SQLITE_INSTRUCTIONS)
        yield lambda statement: statement
    finally:
        original_error = sys.exception()
        try:
            raw.set_progress_handler(
                previous.interrupted if previous else None, SQLITE_INSTRUCTIONS
            )
            raw.execute(f"PRAGMA query_only={read_only}")
            raw.execute(f"PRAGMA busy_timeout={busy}")
        except sqlite3.Error:
            connection.invalidate()
            if original_error is None:
                raise RecorderReadError("Recorder read connection could not be reset") from None
        finally:
            if previous is None:
                handlers.pop(raw, None)
            else:
                handlers[raw] = previous
            if token is not None:
                _sqlite_handlers.reset(token)


@contextmanager
def _server(connection: Connection, budget: _Budget) -> Iterator[Callable[[str], str]]:
    dialect = connection.dialect.name
    maria = dialect == "mariadb" or bool(getattr(connection.dialect, "is_mariadb", False))
    if dialect == "postgresql":
        _control(connection, "SET TRANSACTION READ ONLY")
        row = _control(connection, "SELECT setting FROM pg_settings WHERE name='statement_timeout'")
        previous = float(row[0])
    else:
        _control(connection, "START TRANSACTION READ ONLY")
        variable = "max_statement_time" if maria else "max_execution_time"
        previous = float(_control(connection, f"SELECT @@session.{variable}")[0])

    def limit(statement: str) -> str:
        milliseconds = budget.milliseconds()
        if maria:
            if 0 < previous <= milliseconds / 1000:
                return statement
            return f"SET STATEMENT max_statement_time={milliseconds / 1000:.3f} FOR {statement}"
        if previous > 0:
            milliseconds = min(milliseconds, int(previous))
        if dialect == "postgresql":
            _control(connection, f"SET LOCAL statement_timeout={milliseconds}")
        else:
            _control(connection, f"SET SESSION max_execution_time={milliseconds}")
        return statement

    try:
        yield limit
    finally:
        if dialect != "postgresql" and not maria:
            original_error = sys.exception()
            try:
                _control(connection, f"SET SESSION max_execution_time={int(previous)}")
            except connection.dialect.loaded_dbapi.Error:
                connection.invalidate()
                if original_error is None:
                    raise RecorderReadError("Recorder read connection could not be reset") from None


@contextmanager
def read_session(hass: HomeAssistant, *, seconds: float | None = None) -> Iterator[Session]:
    """Keep budgets and read-only state on a leased connection until all rows are consumed.

    Nothing is registered on the recorder engine or session factory. SQLite handlers
    are stacked for nested reads on HA's thread-local connection and cleared before
    check-in. Server transaction flags disappear on rollback; MySQL's session timeout
    is explicitly restored. A failed reset invalidates the connection.
    """
    seconds = SQL_SECONDS if seconds is None else seconds
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("Recorder read budget must be finite and positive")
    budget = _Budget(seconds)
    budget.check()
    token = _active_deadline.set(budget.deadline)
    try:
        with _lease(hass, budget) as (session, owned):
            if not owned:
                yield session
                budget.check()
                return
            connection = session.connection()
            dialect = connection.dialect.name
            if dialect not in {"sqlite", "postgresql", "mysql", "mariadb"}:
                raise RecorderReadError("Recorder dialect has no supported read execution budget")

            def before_execute(
                _connection: Connection,
                _cursor: Any,
                statement: str,
                parameters: Any,
                context: ExecutionContext,
                _many: bool,
            ) -> tuple[str, Any]:
                budget.check()
                if context.compiled is None or not getattr(
                    context.compiled.statement, "is_select", False
                ):
                    raise RecorderReadError("Only recorder SELECT statements are allowed")
                return limit(statement), parameters

            manager = (
                _sqlite(connection, budget) if dialect == "sqlite" else _server(connection, budget)
            )
            try:
                with manager as limit:
                    event.listen(connection, "before_cursor_execute", before_execute, retval=True)
                    try:
                        yield session
                        budget.check()
                    finally:
                        try:
                            for result in budget.results:
                                result.close()
                        finally:
                            budget.results.clear()
                            event.remove(connection, "before_cursor_execute", before_execute)
            except (SQLAlchemyError, connection.dialect.loaded_dbapi.Error) as err:
                raise _read_error(err, budget) from None
    except (SQLAlchemyError, TimeoutError) as err:
        raise _read_error(err, budget) from None
    finally:
        _active_deadline.reset(token)
