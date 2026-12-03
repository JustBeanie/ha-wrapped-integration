"""Schema-gated simultaneous presence reductions; no raw intervals leave the database."""

from __future__ import annotations

from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant
from sqlalchemy import case, func, literal, select, union_all

from custom_components.ha_wrapped.work import work_checkpoint

from .recorder_queries import INVALID, state_intervals
from .recording import RecordingWindow


def household_intervals(
    hass: HomeAssistant, ids: list[str], span: RecordingWindow
) -> tuple[set[str], float, float]:
    """Return sources recorded home, all-known-away seconds and all-known seconds."""
    intervals = state_intervals(span.start, span.end, ids, baseline_start=span.session_start)
    valid = (
        select(intervals)
        .where(intervals.c.state.not_in(INVALID), intervals.c.end > intervals.c.start)
        .subquery()
    )
    home = case((valid.c.state == "home", 1), else_=0)
    endpoints = union_all(
        select(valid.c.start.label("stamp"), home.label("home"), literal(1).label("known")),
        select(valid.c.end.label("stamp"), (-home).label("home"), literal(-1).label("known")),
    ).subquery()
    deltas = (
        select(
            endpoints.c.stamp,
            func.sum(endpoints.c.home).label("home"),
            func.sum(endpoints.c.known).label("known"),
        )
        .group_by(endpoints.c.stamp)
        .subquery()
    )
    totals = select(
        (func.lead(deltas.c.stamp).over(order_by=deltas.c.stamp) - deltas.c.stamp).label("seconds"),
        func.sum(deltas.c.home).over(order_by=deltas.c.stamp, rows=(None, 0)).label("home"),
        func.sum(deltas.c.known).over(order_by=deltas.c.stamp, rows=(None, 0)).label("known"),
    ).subquery()
    known = totals.c.known == len(ids)
    statement = select(
        func.sum(case((known & (totals.c.home == 0), totals.c.seconds), else_=0)),
        func.sum(case((known, totals.c.seconds), else_=0)),
    ).where(totals.c.seconds > 0)
    with session_scope(hass=hass, read_only=True) as session:
        home_ids = set(
            session.scalars(select(valid.c.entity_id).where(valid.c.state == "home").distinct())
        )
        work_checkpoint()
        away, observed = session.execute(statement).one()
    # MariaDB returns aggregate CASE arithmetic as Decimal.
    return home_ids, float(away or 0), float(observed or 0)
