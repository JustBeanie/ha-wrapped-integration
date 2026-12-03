"""Facts about live observations, without claiming complete history or inferred upgrades."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from custom_components.ha_wrapped.engine.types import Capability, Fact, PeriodContext

from .home import HomeInsight


def devices_removed(ctx: PeriodContext) -> list[Fact]:
    """Count eligible registry removal events actually observed by this installation."""
    if not ctx.inputs.removed_devices or ctx.inputs.observations_coverage is None:
        return []
    return [
        Fact(
            "devices_removed",
            ctx.inputs.removed_devices,
            "devices",
            None,
            "Observed eligible device removals",
            ctx.period,
            ("S13",),
            ctx.inputs.observations_coverage,
        )
    ]


def core_version_changes(ctx: PeriodContext) -> list[Fact]:
    """List observed transitions, including downgrades; the first baseline is not an upgrade."""
    changes = ctx.inputs.version_changes
    if not changes or ctx.inputs.observations_coverage is None:
        return []
    return [
        Fact(
            "core_version_changes",
            len(changes),
            "changes",
            None,
            "Observed Core version changes",
            ctx.period,
            ("S13",),
            ctx.inputs.observations_coverage,
            {
                "ranking": [
                    {
                        "label": f"{item['from']} → {item['to']} "
                        f"({datetime.fromisoformat(item['when']).astimezone(ZoneInfo(ctx.period.timezone)):%Y-%m-%d})",
                        "value": 1,
                    }
                    for item in reversed(changes[-5:])
                ],
                "method": "Latest observed transitions, including downgrades. "
                "The initial version is a baseline; intermediate unobserved versions "
                "and the exact upgrade time cannot be reconstructed.",
            },
        )
    ]


OBSERVATION_INSIGHTS = (
    HomeInsight(
        "devices_removed", "devices", frozenset({Capability.OBSERVATIONS}), devices_removed
    ),
    HomeInsight(
        "core_version_changes", "system", frozenset({Capability.OBSERVATIONS}), core_version_changes
    ),
)
