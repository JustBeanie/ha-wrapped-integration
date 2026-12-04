"""Simultaneous household presence, bounded by recording sessions and current consent."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.checkpoints import digest
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    HouseholdPresence,
    Period,
    PeriodContext,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.work import async_pace, async_recorder, async_worker

from .access import SourcePolicy
from .activity import day_end
from .household_checkpoints import encode, restore
from .household_queries import household_intervals
from .recording import RecordingWindow, intersect, recording_windows
from .statistics_checkpoints import months

if TYPE_CHECKING:
    from custom_components.ha_wrapped.checkpoints import CheckpointSession

MAX_HOUSEHOLD_SOURCES = 32


def household_roster(policy: SourcePolicy) -> tuple[dict[str, str], bool]:
    """Require known ownership for positive proofs and every current person for all-away."""
    people = {
        entity_id: owner
        for entity_id, owner in policy.owners.items()
        if entity_id.startswith("person.")
    }
    members = {
        entity_id: owner
        for entity_id, owner in people.items()
        if owner and policy.allows(entity_id)
    }
    return members, len(members) == len(people) and not policy.has_user_exclusions


class HouseholdPresenceProvider:
    """S3 household: union home-day proofs and intersect known-away intervals."""

    id = "S3.household"

    def __init__(
        self,
        hass: HomeAssistant,
        policy: SourcePolicy,
        checkpoints: CheckpointSession | None = None,
    ) -> None:
        """Bind the generation's ownership and exclusions before querying any history."""
        self.hass, self.policy = hass, policy
        self.checkpoints = checkpoints

    async def collect(self, ctx: PeriodContext) -> None:
        """Keep unknown states, downtime and excluded people out of all-away evidence."""
        if ctx.scope != "home" or self.policy.scope != "home":
            raise PermissionDeniedError("other_user")
        members, eligible = household_roster(self.policy)
        if not members or len(members) > MAX_HOUSEHOLD_SOURCES:
            ctx.inputs.unavailable[self.id] = (
                "No eligible household person sources, or the bounded source limit was exceeded."
            )
            return
        runs = await async_recorder(
            self.hass,
            recording_windows,
            self.hass,
            ctx.period.start,
            min(ctx.period.end, dt_util.utcnow()),
        )
        if not runs:
            ctx.inputs.unavailable[self.id] = (
                "No verified recording sessions; simultaneous household presence "
                "cannot be established."
            )
            return
        data = HouseholdPresence(
            members=members,
            away_eligible=eligible,
            sources=(self.id,),
            coverage=Coverage(
                runs[0].start,
                runs[-1].end,
                None,
                "Known presence states within verified recording sessions only. Missing history, "
                "unknown states and downtime are omitted; "
                "untracked people and guests are not measured.",
            ),
        )
        if not eligible:
            ctx.inputs.unavailable[f"{self.id}.away"] = (
                "All-away is omitted because a current person is excluded "
                "or lacks proven ownership."
            )
        data = await self._collect_months(ctx, data, runs)
        if self.checkpoints and self.checkpoints.failed:
            ctx.inputs.unavailable[f"{self.id}.checkpoints"] = (
                "Some household checkpoints are unavailable; "
                "remaining history was read from recorder."
            )
        if data.home_days or data.known_seconds:
            ctx.inputs.household = data
            ctx.inputs.capabilities.add(Capability.HOUSEHOLD_PRESENCE)
        else:
            ctx.inputs.unavailable[self.id] = (
                "No known household presence intervals in retained history."
            )

    async def _collect_months(
        self, ctx: PeriodContext, data: HouseholdPresence, runs: list[RecordingWindow]
    ) -> HouseholdPresence:
        recorder = get_instance(self.hass)
        database = digest([recorder.db_url, recorder.schema_version])
        key = f"{self.id}:{digest(ctx.period.as_dict())}"
        now = dt_util.utcnow()
        complete = {month for month, _start, stop in months(ctx.period) if stop <= now}
        end = min(ctx.period.end, now)
        for month, left, right in months(Period(ctx.period.start, end, ctx.period.timezone)):
            cacheable = self.checkpoints if month in complete else None
            saved = await cacheable.get("S3", month) if cacheable else {}
            fingerprint = (
                await async_worker(
                    self.hass,
                    digest,
                    [
                        "household-v1",
                        database,
                        ctx.period.as_dict(),
                        left.isoformat(),
                        right.isoformat(),
                        [
                            [
                                span.start.isoformat(),
                                span.end.isoformat(),
                                span.session_start.isoformat(),
                            ]
                            for span in intersect(runs, left, right)
                        ],
                        await async_worker(self.hass, encode, data),
                    ],
                )
                if cacheable
                else ""
            )
            item = saved.get(key)
            if (
                isinstance(item, dict)
                and item.get("input") == fingerprint
                and item.get("output") == await async_worker(self.hass, digest, item.get("data"))
                and (
                    restored := await async_worker(
                        self.hass,
                        restore,
                        data,
                        item.get("data"),
                        Period(ctx.period.start, right, ctx.period.timezone),
                    )
                )
                is not None
            ):
                data = restored
                await asyncio.sleep(0)
                continue
            cursor = left
            while cursor < right:
                stop = min(day_end(cursor, ctx.period.timezone), right)
                for span in intersect(runs, cursor, stop):
                    home_ids, away, known = await async_recorder(
                        self.hass, household_intervals, self.hass, sorted(data.members), span
                    )
                    day = span.start.astimezone(ZoneInfo(ctx.period.timezone)).date().isoformat()
                    for entity_id in home_ids:
                        data.home_days.setdefault(entity_id, set()).add(day)
                    data.known_seconds += known
                    if data.away_eligible:
                        data.away_seconds += away
                    await async_pace()
                cursor = stop
            if cacheable:
                snapshot = await async_worker(self.hass, encode, data)
                saved[key] = {
                    "input": fingerprint,
                    "output": await async_worker(self.hass, digest, snapshot),
                    "data": snapshot,
                }
                await cacheable.put("S3", month, saved)
        return data
