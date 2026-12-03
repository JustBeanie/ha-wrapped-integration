"""Simultaneous household presence, bounded by recording sessions and current consent."""

from __future__ import annotations

import asyncio
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    HouseholdPresence,
    PeriodContext,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError

from .access import SourcePolicy
from .activity import day_end
from .household_queries import household_intervals
from .recording import intersect, recording_windows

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

    def __init__(self, hass: HomeAssistant, policy: SourcePolicy) -> None:
        """Bind the generation's ownership and exclusions before querying any history."""
        self.hass, self.policy = hass, policy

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
        recorder = get_instance(self.hass)
        runs = await recorder.async_add_executor_job(
            recording_windows, self.hass, ctx.period.start, min(ctx.period.end, dt_util.utcnow())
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
        cursor = ctx.period.start
        while cursor < ctx.period.end:
            stop = min(day_end(cursor, ctx.period.timezone), ctx.period.end)
            for span in intersect(runs, cursor, stop):
                home_ids, away, known = await recorder.async_add_executor_job(
                    household_intervals, self.hass, sorted(members), span
                )
                day = span.start.astimezone(ZoneInfo(ctx.period.timezone)).date().isoformat()
                for entity_id in home_ids:
                    data.home_days.setdefault(entity_id, set()).add(day)
                data.known_seconds += known
                if eligible:
                    data.away_seconds += away
                await asyncio.sleep(0)
            cursor = stop
        if data.home_days or data.known_seconds:
            ctx.inputs.household = data
            ctx.inputs.capabilities.add(Capability.HOUSEHOLD_PRESENCE)
        else:
            ctx.inputs.unavailable[self.id] = (
                "No known household presence intervals in retained history."
            )
