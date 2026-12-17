"""Share copy with names hidden: generic headlines and row labels that name nothing."""

from __future__ import annotations

from typing import Any

from .types import Fact

# Insights whose label is fixed text (or only dates, times, months and weekdays).
SAFE_HEADLINES = frozenset(
    {
        "self_sufficiency",
        "temperature_extremes",
        "humidity_range",
        "devices_added",
        "integrations_added",
        "batteries_replaced",
        "backups_taken",
        "total_changes",
        "busiest_day",
        "busiest_hour",
        "most_toggled",
        "doors_opened",
        "media_played",
        "attribution_share",
        "automation_runs",
        "script_runs",
        "core_starts",
        "quietest_day",
        "motion_per_area",
        "media_sources",
        "automation_cadence",
        "automation_steadiest",
        "automation_noisiest",
        "automation_streak",
        "lights_on_hours",
        "utility_totals",
        "areas_created",
        "home_firsts",
        "updates_installed",
        "recording_time",
        "vacuum_runs",
        "doorbell_rings",
        "coffee_cycles",
        "gatekeeper",
        "phantom_load",
        "door_left_open",
        "weekend_house",
        "days_someone_home",
        "all_tracked_away",
        "devices_removed",
        "core_version_changes",
        "indoor_temperature_extremes",
        "outdoor_temperature_extremes",
        "hottest_day",
        "heating_cooling_hours",
        "my_actions",
        "my_favourite_entity",
        "my_room",
        "my_first_action",
        "my_last_action",
        "my_weekday",
        "my_home_time",
        "my_away_time",
        "my_days_home",
        "my_days_away",
        "my_zones",
        "my_longest_away",
        "my_manual_share",
        "my_weekend",
        "my_door_dash",
        "my_checklist_champion",
    }
)

# Insights whose label interpolates an entity, device, room, calendar or list name.
NAMED_HEADLINES = {
    "energy_totals": "A meter's recorded energy",
    "top_consumer": "Your top recorded energy consumer",
    "co2_peak": "Highest recorded CO₂ level",
    "biggest_energy_month": "A meter's biggest observed month",
    "peak_power": "A device's peak power hour",
    "room_temperature_extremes": "A room's recorded temperature extremes",
    "vacuum_area": "A vacuum's recorded cleaning area",
    "my_steps": "Steps reported by your phone",
    "my_phone_activity": "Activity reported by your phone",
    "my_calendar": "Scheduled events on a calendar",
    "my_todos": "Dated completed tasks on a list",
}

# Ranking rows without a subject whose labels are names, and what to call them instead.
NAMED_ROWS = {
    "motion_per_area": "Room",
    "lights_on_hours": "Room",
    "my_room": "Room",
    "my_zones": "Place",
    "top_consumer": "Device",
}
# Ranking rows without a subject whose labels are causes, weekdays or activity kinds.
SAFE_ROWS = frozenset(
    {
        "attribution_share",
        "my_weekday",
        "my_phone_activity",
        "core_version_changes",
        "heating_cooling_hours",
        "home_firsts",
    }
)

NOUNS = {
    "automation": "Automation",
    "binary_sensor": "Sensor",
    "climate": "Thermostat",
    "cover": "Cover",
    "device_tracker": "Tracker",
    "fan": "Fan",
    "light": "Light",
    "lock": "Lock",
    "media_player": "Player",
    "person": "Person",
    "script": "Script",
    "sensor": "Sensor",
    "switch": "Switch",
    "update": "Update",
    "vacuum": "Vacuum",
}

CATEGORY_TITLES = {
    "activity": "An activity insight",
    "automation": "An automation insight",
    "chores": "A chores insight",
    "comfort": "A comfort insight",
    "devices": "A devices insight",
    "energy": "An energy insight",
    "fun": "A fun insight",
    "health": "A health insight",
    "media": "A media insight",
    "presence": "A presence insight",
    "social": "A social insight",
    "system": "A system insight",
}


def headline(fact: Fact, category: str) -> str:
    """Keep fixed labels; replace any label that may carry a name."""
    if fact.insight_id == "energy_totals" and fact.details.get("group") != "meter":
        return fact.label
    if fact.insight_id in SAFE_HEADLINES:
        return fact.label
    return NAMED_HEADLINES.get(fact.insight_id) or CATEGORY_TITLES.get(category, "An insight")


def rows(fact: Fact) -> list[str]:
    """One label per ranking row: numbered nouns for subjects and named places, else kept."""
    ranking = fact.details.get("ranking")
    if not isinstance(ranking, list):
        return []
    counters: dict[str, int] = {}
    result = []
    for row in ranking:
        subject = row.get("subject") if isinstance(row, dict) else None
        if isinstance(subject, str) and subject:
            noun = (
                "Home Assistant"
                if subject == "homeassistant"
                else NOUNS.get(subject.partition(".")[0], "Device")
            )
        elif fact.insight_id in SAFE_ROWS and isinstance(row, dict):
            result.append(str(row.get("label", "")))
            continue
        else:
            noun = NAMED_ROWS.get(fact.insight_id, "Item")
        if noun == "Home Assistant":
            result.append(noun)
            continue
        counters[noun] = counters.get(noun, 0) + 1
        result.append(f"{noun} {counters[noun]}")
    return result


def share(fact: Fact, category: str) -> dict[str, Any]:
    """Return the copy a share image uses while names are hidden; it names nothing."""
    return {"headline": headline(fact, category), "rows": rows(fact)}
