"""Diagnostics for HA Wrapped. User ids are redacted."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import (
    CONF_AI_TASK_ENTITY,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_PATTERNS,
    CONF_EXCLUDED_USERS,
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    DEFAULT_OPTIONS,
)
from .engine.types import Capability
from .models import WrappedConfigEntry

TO_REDACT = {
    CONF_EXCLUDED_USERS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_PATTERNS,
    "user_id",
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    CONF_AI_TASK_ENTITY,
}


def _generation_summary(entry: WrappedConfigEntry) -> dict[str, Any]:
    """Summarize cached publications without exporting any fact or private source metadata."""
    recaps = tuple(entry.runtime_data.jobs.recaps.values())
    known = {capability.value for capability in Capability}
    capabilities = sorted(
        {item for recap in recaps for item in recap.capabilities if item in known}
    )
    fractions: list[float] = []
    facts = 0
    for recap in recaps:
        for card in recap.cards:
            if not isinstance(fact := card.get("fact"), dict):
                continue
            facts += 1
            coverage = fact.get("coverage")
            value = coverage.get("fraction") if isinstance(coverage, dict) else None
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and 0 <= value <= 1
            ):
                fractions.append(float(value))
    latest = max((recap.generated for recap in recaps), default=None)
    return {
        "basis": "completed_recaps_cached_this_run",
        "recaps": len(recaps),
        "latest_generated": latest.isoformat() if latest else None,
        "capabilities": capabilities,
        "coverage": {
            "facts": facts,
            "reported": len(fractions),
            "unknown": facts - len(fractions),
            "minimum_fraction": min(fractions, default=None),
            "maximum_fraction": max(fractions, default=None),
        },
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WrappedConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for the config entry."""
    data = entry.runtime_data
    now = dt_util.utcnow()
    jobs = []
    for job in data.jobs.jobs.values():
        report = async_redact_data(job.as_dict(), TO_REDACT)
        report["elapsed_seconds"] = max(0, ((job.finished or now) - job.started).total_seconds())
        jobs.append(report)
    return {
        "options": async_redact_data(
            {
                key: value
                for key, value in entry.options.items()
                if key in DEFAULT_OPTIONS or key == CONF_AI_TASK_ENTITY
            },
            TO_REDACT,
        ),
        "recorder": {
            "dialect": data.dialect,
            "schema_version": data.schema_version,
            "schema_supported": data.schema_supported,
        },
        "jobs": jobs,
        "generation": _generation_summary(entry),
        "recap_count": len(data.jobs.recaps),
        "recovery": data.jobs.recovery_status,
        "rollups": data.rollups.status if data.rollups is not None else None,
        "observations": data.observations.status if data.observations is not None else None,
        "schedule": data.schedule.status if data.schedule is not None else None,
    }
