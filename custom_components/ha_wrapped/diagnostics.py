"""Diagnostics for HA Wrapped. User ids are redacted."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import (
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_PATTERNS,
    CONF_EXCLUDED_USERS,
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
)
from .models import WrappedConfigEntry

TO_REDACT = {
    CONF_EXCLUDED_USERS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_PATTERNS,
    "user_id",
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WrappedConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for the config entry."""
    data = entry.runtime_data
    return {
        "options": async_redact_data(dict(entry.options), TO_REDACT),
        "recorder": {
            "dialect": data.dialect,
            "schema_version": data.schema_version,
            "schema_supported": data.schema_supported,
        },
        "jobs": [async_redact_data(job.as_dict(), TO_REDACT) for job in data.jobs.jobs.values()],
        "recap_count": len(data.jobs.recaps),
        "recovery": data.jobs.recovery_status,
        "rollups": data.rollups.status if data.rollups is not None else None,
        "observations": data.observations.status if data.observations is not None else None,
    }
