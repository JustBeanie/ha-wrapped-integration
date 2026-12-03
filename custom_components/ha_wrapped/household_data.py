"""Persist separable home-day proofs and invalidate unseparable all-away evidence safely."""

from __future__ import annotations

from typing import Any

from homeassistant.util import dt as dt_util

from .engine.types import Coverage, HouseholdPresence
from .providers.access import SourcePolicy
from .providers.household import household_roster


def encode_household(data: HouseholdPresence | None) -> dict[str, Any] | None:
    """Store aggregate proofs with ownership, never raw presence intervals or zone names."""
    if data is None:
        return None
    return {
        "members": dict(data.members),
        "home_days": {entity_id: sorted(days) for entity_id, days in data.home_days.items()},
        "away_seconds": data.away_seconds,
        "known_seconds": data.known_seconds,
        "away_eligible": data.away_eligible,
        "coverage": data.coverage.as_dict() if data.coverage else None,
    }


def decode_household(value: dict[str, Any], policy: SourcePolicy) -> HouseholdPresence:
    """Apply current ownership/exclusions before reducing stored household evidence."""
    roster, eligible = household_roster(policy)
    members = {
        entity_id: owner
        for entity_id, owner in value["members"].items()
        if owner and roster.get(entity_id) == owner
    }
    eligible = eligible and value["away_eligible"] and members == value["members"] == roster
    observed = value["coverage"]
    return HouseholdPresence(
        members=members,
        home_days={
            entity_id: set(days)
            for entity_id, days in value["home_days"].items()
            if entity_id in members
        },
        away_seconds=float(value["away_seconds"]) if eligible else 0,
        known_seconds=float(value["known_seconds"]) if eligible else 0,
        away_eligible=eligible,
        sources=("S12",),
        coverage=Coverage(
            dt_util.parse_datetime(observed["start"]) if observed["start"] else None,
            dt_util.parse_datetime(observed["end"]) if observed["end"] else None,
            None,
            observed["note"],
        )
        if observed
        else None,
    )


def merge_household(left: HouseholdPresence | None, right: HouseholdPresence) -> HouseholdPresence:
    """Union positive local-day proofs; add away intervals only for an unchanged roster."""
    if left is None:
        return right
    left.away_eligible &= right.away_eligible and left.members == right.members
    left.away_seconds = left.away_seconds + right.away_seconds if left.away_eligible else 0
    left.known_seconds = left.known_seconds + right.known_seconds if left.away_eligible else 0
    left.members.update(right.members)
    for entity_id, days in right.home_days.items():
        left.home_days.setdefault(entity_id, set()).update(days)
    left.sources = tuple(sorted(set(left.sources) | set(right.sources)))
    observations = [item for item in (left.coverage, right.coverage) if item is not None]
    starts = [item.start for item in observations if item.start is not None]
    ends = [item.end for item in observations if item.end is not None]
    left.coverage = Coverage(
        min(starts, default=None),
        max(ends, default=None),
        None,
        "Saved daily proofs and retained known presence within verified recording sessions. "
        "Missing history, unknown states and downtime are omitted; "
        "untracked people and guests are not measured.",
    )
    return left


def purge_household(value: dict[str, Any] | None, user_id: str) -> None:
    """Erase an opted-out member and invalidate the composite that cannot be subtracted."""
    if value is None:
        return
    removed = [entity_id for entity_id, owner in value["members"].items() if owner == user_id]
    if removed:
        value["away_seconds"] = value["known_seconds"] = 0
        value["away_eligible"] = False
    for entity_id in removed:
        del value["members"][entity_id]
        value["home_days"].pop(entity_id, None)
