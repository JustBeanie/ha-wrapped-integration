"""Validate roster-bound household reductions before restoring a completed month."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
import math
from typing import Any
from zoneinfo import ZoneInfo

from custom_components.ha_wrapped.engine.types import HouseholdPresence, Period

FIELDS = {"members", "home_days", "away_seconds", "known_seconds", "away_eligible"}


def encode(data: HouseholdPresence) -> dict[str, Any]:
    """Store per-member home-day proofs and the inseparable roster's known/away totals."""
    return {
        "members": dict(data.members),
        "home_days": {entity_id: sorted(days) for entity_id, days in data.home_days.items()},
        "away_seconds": float(data.away_seconds),
        "known_seconds": float(data.known_seconds),
        "away_eligible": data.away_eligible,
    }


def restore(template: HouseholdPresence, raw: Any, period: Period) -> HouseholdPresence | None:
    """Keep current ownership, eligibility, coverage and source labels on every cache read."""
    if not isinstance(raw, dict) or set(raw) != FIELDS:
        return None
    duration = (period.end - period.start).total_seconds()
    if (
        raw["members"] != template.members
        or type(raw["away_eligible"]) is not bool
        or raw["away_eligible"] != template.away_eligible
        or any(not _duration(raw[key], duration) for key in ("away_seconds", "known_seconds"))
        or raw["away_seconds"] > raw["known_seconds"]
        or (not template.away_eligible and raw["away_seconds"] != 0)
        or not isinstance(raw["home_days"], dict)
        or not set(raw["home_days"]) <= template.members.keys()
    ):
        return None
    zone = ZoneInfo(period.timezone)
    first = period.start.astimezone(zone).date()
    last = (period.end - timedelta(microseconds=1)).astimezone(zone).date()
    home_days: dict[str, set[str]] = {}
    try:
        for entity_id, days in raw["home_days"].items():
            if not isinstance(days, list) or not days or len(days) > (last - first).days + 1:
                return None
            if any(
                not isinstance(day, str)
                or not first <= date.fromisoformat(day) <= last
                or date.fromisoformat(day).isoformat() != day
                for day in days
            ) or len(set(days)) != len(days):
                return None
            home_days[entity_id] = set(days)
    except (TypeError, ValueError):
        return None
    return replace(
        template,
        members=dict(template.members),
        home_days=home_days,
        away_seconds=float(raw["away_seconds"]),
        known_seconds=float(raw["known_seconds"]),
    )


def _duration(value: Any, limit: float) -> bool:
    return type(value) in (int, float) and 0 <= value <= limit + 0.000001 and math.isfinite(value)
