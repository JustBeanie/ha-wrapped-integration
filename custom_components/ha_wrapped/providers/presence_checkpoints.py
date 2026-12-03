"""Validated cumulative presence reductions, without raw history or phone labels."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import math
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import Period, Presence

NUMBERS = ("longest_away", "away_stretch", "away_prefix")
DAYS = ("home_days", "away_days")
FIELDS = {*NUMBERS, *DAYS, "seconds", "prefix_open", "observed_until", "recording_verified"}
MAX_LABELS = 4096
MAX_LABEL_LENGTH = 255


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
    zone = ZoneInfo(period.timezone)
    first = period.start.astimezone(zone).date()
    last = (period.end - timedelta(microseconds=1)).astimezone(zone).date()
    try:
        days = {key: _days(raw[key], first, last) for key in DAYS}
        observed = _observed(raw["observed_until"], period)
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
