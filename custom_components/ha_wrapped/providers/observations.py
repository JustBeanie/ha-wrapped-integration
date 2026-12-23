"""S13: observed removals and Core changes, filtered before facts receive any evidence."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import Capability, Coverage, PeriodContext
from custom_components.ha_wrapped.observation_storage import allows_snapshot
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.work import async_worker

from .access import SourcePolicy

if TYPE_CHECKING:
    from custom_components.ha_wrapped.observation_storage import ObservationStorage


class ObservationProvider:
    """Read only sparse requested-year files; historical registry snapshots prove no removals."""

    id = "S13"

    def __init__(
        self, hass: HomeAssistant, policy: SourcePolicy, storage: ObservationStorage | None
    ) -> None:
        """Bind current consent; the optional store is never instantiated for personal recaps."""
        self.hass, self.policy, self.storage = hass, policy, storage

    async def collect(self, ctx: PeriodContext) -> None:
        """Never stamp the present Core version or registry inventory onto a historical date."""
        if ctx.scope != "home" or self.policy.scope != "home":
            raise PermissionDeniedError("other_user")
        if self.storage is None:
            ctx.inputs.unavailable[self.id] = "Live observations have not been collected."
            return
        try:
            started, years = await self.storage.read(ctx.period.start, ctx.period.end)
        except (OSError, ValueError):
            ctx.inputs.unavailable[self.id] = "Live observation storage could not be read."
            return
        first = dt_util.parse_datetime(started) if started else None
        end = min(ctx.period.end, dt_util.utcnow())
        if first is None or first >= end:
            ctx.inputs.unavailable[self.id] = (
                "Live observations do not cover this historical period."
            )
            return
        changes = []
        for data in years:
            count, versions, omitted = await async_worker(self.hass, self._reduce, ctx, data)
            ctx.inputs.removed_devices += count
            changes.extend(versions)
            if omitted:
                ctx.inputs.unavailable["S13.privacy"] = (
                    "Some device-removal observations were omitted by the current privacy policy."
                )
            if data["limited"]:
                ctx.inputs.unavailable["S13.limit"] = (
                    "The bounded observation journal is partial; some events were not retained."
                )
        ctx.inputs.version_changes = tuple(sorted(changes, key=lambda item: item["when"]))
        ctx.inputs.observations_coverage = Coverage(
            max(first, ctx.period.start),
            end,
            None,
            "Observed while collection was enabled, since its first baseline. "
            "Downtime, disabled collection and unobserved intermediate versions remain unknown. "
            "Version dates are observation dates, not installation times.",
        )
        ctx.inputs.capabilities.add(Capability.OBSERVATIONS)

    def _reduce(
        self, ctx: PeriodContext, data: dict[str, Any]
    ) -> tuple[int, list[dict[str, str]], bool]:
        def inside(item: dict[str, Any]) -> bool:
            return ctx.period.start <= datetime.fromisoformat(item["when"]) < ctx.period.end

        removed, omitted = 0, False
        for item in data["removals"]:
            if inside(item):
                if allows_snapshot(item["source"], self.policy):
                    removed += 1
                else:
                    omitted = True
        versions = [
            {key: item[key] for key in ("when", "from", "to")}
            for item in data["versions"]
            if inside(item)
        ]
        return removed, versions, omitted
