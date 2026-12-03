"""Verified recording-session windows; crashed sessions never become guessed uptime."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.db_schema import RecorderRuns, States, StatesMeta
from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from sqlalchemy import func, or_, select

from custom_components.ha_wrapped.const import SUPPORTED_SCHEMA_VERSIONS


@dataclass(frozen=True, slots=True)
class RecordingWindow:
    """A clipped known-running span, retaining the true session start for boundary states."""

    start: datetime
    end: datetime
    session_start: datetime


def utc(value: datetime) -> datetime:
    """Normalize recorder UTC datetimes, including drivers returning naive values."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def recording_windows(
    hass: HomeAssistant, start: datetime, end: datetime
) -> list[RecordingWindow] | None:
    """Run on the recorder executor, gated like every other internal-table SELECT."""
    recorder = get_instance(hass)
    if recorder.schema_version not in SUPPORTED_SCHEMA_VERSIONS:
        return None
    manager = recorder.recorder_runs_manager
    current = manager.current.run_id if manager.active else None
    result: list[RecordingWindow] = []
    with session_scope(hass=hass, read_only=True) as session:
        rows = session.execute(
            select(
                RecorderRuns.run_id,
                RecorderRuns.start,
                RecorderRuns.end,
                RecorderRuns.closed_incorrect,
            )
            .where(
                RecorderRuns.start < end, or_(RecorderRuns.end > start, RecorderRuns.end.is_(None))
            )
            .order_by(RecorderRuns.start)
        )
        for run_id, began_at, stopped, incorrect in rows:
            if incorrect or (stopped is None and run_id != current):
                continue
            began = utc(began_at)
            left, right = max(start, began), min(end, utc(stopped) if stopped else dt_util.utcnow())
            if left < right:
                # Duplicate/overlapping run rows must not multiply time.
                left = max(left, result[-1].end) if result else left
                if left < right:
                    result.append(RecordingWindow(left, right, began))
    return result


def intersect(
    windows: list[RecordingWindow] | None, start: datetime, end: datetime
) -> list[RecordingWindow]:
    """Retain native helper semantics with unknown coverage on an unsupported schema."""
    if windows is None:
        return [RecordingWindow(start, end, datetime.min.replace(tzinfo=UTC))]
    return [
        RecordingWindow(max(start, span.start), min(end, span.end), span.session_start)
        for span in windows
        if span.start < end and span.end > start
    ]


def has_boundary(
    hass: HomeAssistant, entity_id: str, start: datetime, session_start: datetime
) -> bool:
    """Never carry a state observed before a shutdown into a new recording session."""
    if session_start == datetime.min.replace(tzinfo=UTC):
        return True
    with session_scope(hass=hass, read_only=True) as session:
        stamp = session.scalar(
            select(func.max(States.last_updated_ts))
            .join(StatesMeta)
            .where(StatesMeta.entity_id == entity_id, States.last_updated_ts < start.timestamp())
        )
    return stamp is not None and float(stamp) >= session_start.timestamp()
