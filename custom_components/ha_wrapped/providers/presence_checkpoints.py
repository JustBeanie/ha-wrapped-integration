"""Validated cumulative presence reductions, without raw history or phone labels."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import math
from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import Period, Presence

NUMBERS = ("longest_away", "away_stretch", "away_prefix")
DAYS = ("home_days", "away_days")
DOOR = {"door"}
FIELDS = {
    *NUMBERS,
    *DAYS,
    *DOOR,
    "seconds",
    "prefix_open",
    "observed_until",
    "recording_verified",
}
MAX_LABELS = 4096
MAX_LABEL_LENGTH = 255
# Shorter home stays are treated as tracker flicker rather than a turnaround.
MIN_TURNAROUND = 60


def encode(data: Presence, labels: frozenset[str] | None = None) -> dict[str, Any]:
    """Phone snapshots contain recognized activity labels only; presence retains zone names."""
    seconds: dict[str, float] = {}
    for raw, value in data.seconds.items():
        label = raw.casefold().replace(" ", "_") if labels is not None else raw
        if labels is None or label in labels:
            seconds[label] = seconds.get(label, 0) + value
    return {
        **{key: getattr(data, key) for key in NUMBERS},
        **{key: sorted(getattr(data, key)) for key in DAYS},
        "seconds": seconds,
        "prefix_open": data.prefix_open,
        "observed_until": data.observed_until.isoformat() if data.observed_until else None,
        "recording_verified": data.recording_verified,
        "door": encode_door(data),
    }


def encode_door(data: Presence) -> dict[str, Any]:
    """Door Dash carry state: counts, hours and observed arrival/departure instants."""
    return {
        "arrivals": data.arrivals,
        "arrival_hours": dict(sorted(data.arrival_hours.items())),
        "fastest_turnaround": data.fastest_turnaround,
        "last_known": data.last_known,
        "arrived_at": data.arrived_at.isoformat() if data.arrived_at else None,
        "first_departure": data.first_departure.isoformat() if data.first_departure else None,
        "home_open": data.home_open,
    }


def restore_door(raw: Any, period: Period) -> dict[str, Any]:
    """Validate Door Dash state into Presence keywords, raising ValueError if impossible."""
    if not isinstance(raw, dict) or set(raw) != set(encode_door(Presence(""))):
        raise ValueError("Invalid door checkpoint")
    hours, arrivals, fastest = raw["arrival_hours"], raw["arrivals"], raw["fastest_turnaround"]
    duration = (period.end - period.start).total_seconds()
    if (
        type(arrivals) is not int
        or arrivals < 0
        or not isinstance(hours, dict)
        or any(
            key not in {str(hour) for hour in range(24)} or type(value) is not int or value < 1
            for key, value in hours.items()
        )
        or sum(hours.values()) != arrivals
        or (fastest is not None and not _number(fastest, duration))
        or raw["last_known"] not in (None, "home", "away")
        or type(raw["home_open"]) is not bool
    ):
        raise ValueError("Invalid door checkpoint")
    return {
        "arrivals": arrivals,
        "arrival_hours": dict(hours),
        "fastest_turnaround": fastest,
        "last_known": raw["last_known"],
        "home_open": raw["home_open"],
        "arrived_at": _observed(raw["arrived_at"], period),
        "first_departure": _observed(raw["first_departure"], period),
    }


def restore(
    template: Presence,
    raw: Any,
    period: Period,
    labels: frozenset[str] | None = None,
) -> Presence | None:
    """Reject malformed or impossible snapshots atomically, before applying any values."""
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        return None
    duration = (period.end - period.start).total_seconds()
    if (
        type(raw["prefix_open"]) is not bool
        or type(raw["recording_verified"]) is not bool
        or raw["recording_verified"] != template.recording_verified
        or any(not _number(raw[key], duration) for key in NUMBERS)
        or raw["away_stretch"] > raw["longest_away"]
        or not isinstance(raw["seconds"], dict)
        or len(raw["seconds"]) > MAX_LABELS
    ):
        return None
    seconds = raw["seconds"]
    if (
        any(
            not isinstance(key, str)
            or not key
            or len(key) > MAX_LABEL_LENGTH
            or (labels is not None and key not in labels)
            or not _number(value, duration)
            for key, value in seconds.items()
        )
        or sum(seconds.values()) > duration + 0.000001
    ):
        return None
    zone = period.zone
    first = period.start.astimezone(zone).date()
    last = (period.end - timedelta(microseconds=1)).astimezone(zone).date()
    try:
        days = {key: _days(raw[key], first, last) for key in DAYS}
        observed = _observed(raw["observed_until"], period)
        door = restore_door(raw["door"], period)
    except (TypeError, ValueError):
        return None
    if observed is None and seconds:
        return None
    return Presence(
        template.entity_id,
        seconds=dict(seconds),
        home_days=days["home_days"],
        away_days=days["away_days"],
        longest_away=raw["longest_away"],
        away_stretch=raw["away_stretch"],
        away_prefix=raw["away_prefix"],
        prefix_open=raw["prefix_open"],
        observed_until=observed,
        recording_verified=raw["recording_verified"],
        **door,
    )


def _number(value: Any, duration: float) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= duration


def _days(values: Any, first: date, last: date) -> set[str]:
    if not isinstance(values, list) or len(values) > (last - first).days + 1:
        raise ValueError("Invalid checkpoint dates")
    if any(
        not isinstance(day, str)
        or not first <= date.fromisoformat(day) <= last
        or date.fromisoformat(day).isoformat() != day
        for day in values
    ) or len(set(values)) != len(values):
        raise ValueError("Invalid checkpoint dates")
    return set(values)


def _observed(value: Any, period: Period) -> datetime | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or (parsed := dt_util.parse_datetime(value)) is None
        or parsed.tzinfo is None
        or not period.start <= parsed <= period.end
    ):
        raise ValueError("Invalid checkpoint observation boundary")
    return parsed
