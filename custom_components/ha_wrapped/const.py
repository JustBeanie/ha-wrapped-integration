"""Constants for HA Wrapped."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ha_wrapped"
TITLE: Final = "HA Wrapped"

# Frontend
PANEL_URL_PATH: Final = "wrapped"
PANEL_TITLE: Final = "Wrapped"
PANEL_ICON: Final = "mdi:gift-outline"
PANEL_ELEMENT: Final = "ha-wrapped-panel"
STATIC_URL: Final = "/ha_wrapped_static"
BUNDLE_FILE: Final = "ha-wrapped.js"

# Bump when cards gain copy or fields that saved recaps lack (fun lines, grouping…), so
# the frontend can suggest regenerating an older recap. Recaps without it are revision 0.
ENGINE_REVISION: Final = 2

# Recorder schema versions this release has been tested against (docs/M0-FINDINGS.md §6).
SUPPORTED_SCHEMA_VERSIONS: Final = frozenset({53})

# Options
CONF_HOME_VISIBILITY: Final = "home_wrapped_visibility"
CONF_ADMINS_VIEW_USERS: Final = "admins_can_view_user_wrapped"
CONF_EXCLUDED_USERS: Final = "excluded_users"
CONF_EXCLUDED_ENTITIES: Final = "excluded_entities"
CONF_EXCLUDED_AREAS: Final = "excluded_areas"
CONF_EXCLUDED_PATTERNS: Final = "excluded_entity_patterns"
CONF_ROLLUPS: Final = "rollups"
CONF_AUTO_GENERATE: Final = "auto_generate"
CONF_AUTO_GENERATE_MONTHLY: Final = "auto_generate_monthly"
CONF_INDOOR_TEMPERATURES: Final = "indoor_temperature_sensors"
CONF_OUTDOOR_TEMPERATURES: Final = "outdoor_temperature_sensors"
# Absent (not None) when narration is off: the entity selector rejects None.
CONF_AI_TASK_ENTITY: Final = "ai_task_entity"
CONF_AI_TONE: Final = "ai_tone"
CONF_AI_INCLUDE_NAMES: Final = "ai_include_names"

AI_TONES: Final = ("friendly", "playful", "plain")

VISIBILITY_ADMINS: Final = "admins"
VISIBILITY_EVERYONE: Final = "everyone"

DEFAULT_OPTIONS: Final[dict[str, object]] = {
    CONF_HOME_VISIBILITY: VISIBILITY_ADMINS,
    CONF_ADMINS_VIEW_USERS: False,
    CONF_EXCLUDED_USERS: [],
    CONF_EXCLUDED_ENTITIES: [],
    CONF_EXCLUDED_AREAS: [],
    CONF_EXCLUDED_PATTERNS: [],
    CONF_ROLLUPS: True,
    CONF_AUTO_GENERATE: True,
    CONF_AUTO_GENERATE_MONTHLY: False,
    CONF_INDOOR_TEMPERATURES: [],
    CONF_OUTDOOR_TEMPERATURES: [],
    CONF_AI_TONE: "friendly",
    CONF_AI_INCLUDE_NAMES: False,
}

# Recap scopes
SCOPE_HOME: Final = "home"
SCOPE_USER: Final = "user"
SCOPES: Final = (SCOPE_HOME, SCOPE_USER)

FIRST_YEAR: Final = 2000

# Repair issue ids
ISSUE_UNSUPPORTED_SCHEMA: Final = "unsupported_recorder_schema"
ISSUE_STALE_ROLLUPS: Final = "stale_rollups"
ISSUE_AI_ENTITY_MISSING: Final = "ai_task_entity_missing"

# Action
SERVICE_GENERATE: Final = "generate"
ATTR_SCOPE: Final = "scope"
ATTR_YEAR: Final = "year"
ATTR_USER_ID: Final = "user_id"
