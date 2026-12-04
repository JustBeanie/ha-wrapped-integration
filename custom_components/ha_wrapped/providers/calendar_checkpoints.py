"""Monthly calendar reductions: start counts only, never titles, locations or attendees."""

from __future__ import annotations

from typing import Any

MAX_COUNT = 2**31 - 1
FIELDS = {"count", "ambiguous"}


def encode(count: int, ambiguous: int) -> dict[str, int]:
    """Keep the two integers a month contributes to the period total."""
    return {"count": count, "ambiguous": ambiguous}


def restore(raw: Any) -> tuple[int, int] | None:
    """Reject anything but two bounded non-negative integers."""
    if (
        not isinstance(raw, dict)
        or set(raw) != FIELDS
        or any(type(raw[key]) is not int or not 0 <= raw[key] <= MAX_COUNT for key in FIELDS)
    ):
        return None
    return raw["count"], raw["ambiguous"]
