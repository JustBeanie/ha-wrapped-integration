"""Guard: the integration never loads a time zone from disk on the event loop."""

from __future__ import annotations

from pathlib import Path
import re

PACKAGE = Path(__file__).parent.parent / "custom_components" / "ha_wrapped"


def test_no_zoneinfo_lookups_in_integration() -> None:
    """ZoneInfo(name) reads the tz database on first use; pass Period.zone instead."""
    offenders = [
        f"{path.relative_to(PACKAGE)}:{number}"
        for path in sorted(PACKAGE.rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"\bzoneinfo\b|\bZoneInfo\b|dt_util\.get_time_zone\(", line)
    ]
    assert offenders == []
