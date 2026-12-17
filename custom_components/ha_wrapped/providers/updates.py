"""S9: installed updates from retained `update.*` history, never inferred from versions."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.const import SUPPORTED_SCHEMA_VERSIONS
from custom_components.ha_wrapped.engine.types import Capability, Coverage, PeriodContext
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.work import async_pace, async_recorder, work_checkpoint

from .access import SourcePolicy
from .query_budget import read_session

WINDOW = timedelta(days=31)
VERSION = "installed_version"


def _version(value: Any) -> str | None:
    """Keep a bounded, non-empty version string; anything else proves nothing."""
    if not isinstance(value, str) or not (text := value.strip()):
        return None
    return text[:64]


class UpdateProvider:
    """Count on→off transitions of update entities whose installed version changed."""

    id = "S9"

    def __init__(self, hass: HomeAssistant, policy: SourcePolicy | None = None) -> None:
        """Bind the generation policy; the schema gate is checked at collection."""
        self.hass = hass
        self.policy = policy or SourcePolicy()

    async def collect(self, ctx: PeriodContext) -> None:
        """Read only retained history: update history beyond the purge window is unknown."""
        if ctx.scope != "home" or self.policy.scope != "home":
            raise PermissionDeniedError("other_user")
        recorder = get_instance(self.hass)
        if recorder.schema_version not in SUPPORTED_SCHEMA_VERSIONS:
            ctx.inputs.unavailable[self.id] = (
                "Update history needs a supported recorder schema; installed updates are omitted."
            )
            return
        oldest = recorder.states_manager.oldest_ts
        start = (
            max(ctx.period.start, dt_util.utc_from_timestamp(oldest))
            if oldest is not None
            else None
        )
        end = min(ctx.period.end, dt_util.utcnow())
        if start is None or end <= start:
            ctx.inputs.unavailable[self.id] = (
                "Update history is only kept within the recorder's purge window, "
                "which does not reach this period."
            )
            return
        counts: dict[str, int] = {}
        cursor = start
        while cursor < end:
            stop = min(cursor + WINDOW, end)
            for entity_id, before, after in await async_recorder(
                self.hass, self._sql_installs, cursor, stop
            ):
                old, new = _version(before), _version(after)
                if old and new and old != new and self.policy.allows(entity_id):
                    counts[entity_id] = counts.get(entity_id, 0) + 1
            await async_pace()
            cursor = stop
        ctx.inputs.updates_installed = counts
        ctx.inputs.updates_coverage = Coverage(
            start,
            end,
            None,
            "Retained update-entity history only; installs before the recorder's purge "
            "window, and installs recorded through an unavailable state, are not counted.",
        )
        ctx.inputs.capabilities.add(Capability.UPDATES)

    def _sql_installs(self, start: datetime, end: datetime) -> list[tuple[str, Any, Any]]:
        """Select only the two installed-version scalars of each on→off transition."""
        from homeassistant.components.recorder.db_schema import StateAttributes, States, StatesMeta  # noqa: PLC0415
        from sqlalchemy import JSON, cast, select, type_coerce  # noqa: PLC0415
        from sqlalchemy.orm import aliased  # noqa: PLC0415

        dialect = str(get_instance(self.hass).dialect_name)
        old, old_attrs = aliased(States), aliased(StateAttributes)

        def version(attrs: Any) -> Any:
            data = (
                cast(attrs.shared_attrs, JSON)
                if dialect == "postgresql"
                else type_coerce(attrs.shared_attrs, JSON)
            )
            return data[VERSION].as_string()

        with read_session(self.hass) as session:
            metadata = list(
                session.scalars(
                    select(StatesMeta.metadata_id).where(StatesMeta.entity_id.like("update.%"))
                )
            )
            work_checkpoint()
            if not metadata:
                return []
            statement = (
                select(
                    StatesMeta.entity_id,
                    version(old_attrs).label("before"),
                    version(StateAttributes).label("after"),
                )
                .select_from(States)
                .join(StatesMeta, States.metadata_id == StatesMeta.metadata_id)
                .join(old, States.old_state_id == old.state_id)
                .outerjoin(StateAttributes, States.attributes_id == StateAttributes.attributes_id)
                .outerjoin(old_attrs, old.attributes_id == old_attrs.attributes_id)
                .where(
                    States.metadata_id.in_(metadata),
                    States.last_updated_ts >= start.timestamp(),
                    States.last_updated_ts < end.timestamp(),
                    States.state == "off",
                    old.state == "on",
                )
            )
            rows = [(row.entity_id, row.before, row.after) for row in session.execute(statement)]
            work_checkpoint()
        return rows
