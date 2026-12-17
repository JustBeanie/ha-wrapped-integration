"""Which recorded transitions open a way into the home: lock unlocks and cover openings."""

from __future__ import annotations

LOCK_SECURED = ("locked", "locking", "unlocking", "jammed")
LOCK_OPEN = ("unlocked", "open")
COVER_SECURED = ("closed", "closing", "opening")
OPENING_CLASSES = frozenset({"door", "window", "opening", "garage_door"})


def is_unlock(entity_id: str, old: str, new: str) -> bool:
    """Count arriving at unlocked/open from a secured state once; latch steps do not repeat it."""
    domain = entity_id.partition(".")[0]
    if domain == "lock":
        return new in LOCK_OPEN and old in LOCK_SECURED
    return domain == "cover" and new == "open" and old in COVER_SECURED
