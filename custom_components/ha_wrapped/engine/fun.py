"""Playful one-liners for story cards: exact numbers, honest spans, never a name.

A quip only restates the fact it belongs to (a rate, a unit conversion, a nudge). It
never contains a device, area or person name, so it is safe on share images with names
hidden, and it never claims more history than the fact's coverage actually spans.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta

from .types import Fact

MIN_RATE_SPAN = timedelta(days=1)
SHORT_HISTORY = timedelta(days=7)
MINUTES_PER_DAY = 24 * 60
HOURS_PER_DAY = 24
NIGHT_HOURS = frozenset({22, 23, 0, 1, 2, 3, 4})
MORNING_HOURS = frozenset({5, 6, 7, 8})
LUNCH_HOURS = frozenset({11, 12, 13})
HIGH_CO2_PPM = 1_500
BIG_SPIKE_W = 2_000
BIG_SWING_C = 30
DRY_HUMIDITY = 25
WEEKEND_SWING = 1.3
STEP_METRES = 0.75  # A typical adult stride; the line says "about".


def span(fact: Fact) -> tuple[datetime, datetime] | None:
    """Return the observed window: coverage clipped to the period, never the whole year."""
    start = max(fact.coverage.start or fact.period.start, fact.period.start)
    end = min(fact.coverage.end or fact.period.end, fact.period.end)
    return (start, end) if end - start >= MIN_RATE_SPAN else None


def since(fact: Fact) -> str:
    """Say 'since Oct 20' when the data starts well after the period does."""
    window = span(fact)
    if window is None or window[0] - fact.period.start < SHORT_HISTORY:
        return ""
    return f" since {window[0]:%b} {window[0].day}"


def _per_day(fact: Fact) -> float | None:
    window = span(fact)
    if window is None:
        return None
    return fact.value / ((window[1] - window[0]).total_seconds() / 86400)


def _count(value: float) -> str:
    return f"{value:,.0f}" if value >= 10 else f"{value:,.1f}".removesuffix(".0")  # noqa: PLR2004


def _automations(fact: Fact) -> str | None:
    if (daily := _per_day(fact)) is None:
        return None
    per_minute = daily / MINUTES_PER_DAY
    if per_minute >= 1:
        return f"About {_count(per_minute)} a minute, every minute{since(fact)}. Day and night."
    return f"About {_count(daily)} a day{since(fact)}. Your home never really sleeps."


def _scripts(fact: Fact) -> str | None:
    if (daily := _per_day(fact)) is None:
        return None
    return f"That's about {_count(daily)} script runs a day{since(fact)}."


def _changes(fact: Fact) -> str | None:
    if (daily := _per_day(fact)) is None:
        return None
    per_second = daily / 86400
    if per_second >= 1:
        return f"About {_count(per_second)} things changed every second{since(fact)}."
    return f"About {_count(daily)} changes a day{since(fact)}."


def _media(fact: Fact) -> str | None:
    days = fact.value / HOURS_PER_DAY
    if days >= 1:
        return f"That's {_count(days)} days of screen time, back to back."
    return f"{_count(fact.value)} hours of play. Popcorn optional."


def _vacuum(fact: Fact) -> str | None:
    daily = _per_day(fact)
    if daily is not None and daily >= 1:
        return f"More than one run a day{since(fact)}. The floors never stood a chance."
    return "The floors never stood a chance."


def _busiest_hour(fact: Fact) -> str | None:
    hour = fact.details.get("hour")
    if not isinstance(hour, int):
        return None
    count = f"{_count(fact.value)} changes at {hour:02d}:00."
    if hour in NIGHT_HOURS:
        return f"{count} A true night shift."
    if hour in MORNING_HOURS:
        return f"{count} An early riser."
    if hour in LUNCH_HOURS:
        return f"{count} The midday rush is real."
    return f"{count} Every day, like clockwork."


def _weekday(fact: Fact, key: str) -> str | None:
    day = fact.details.get(key)
    if not isinstance(day, str):
        return None
    try:
        return f"{date.fromisoformat(day):%A}"
    except ValueError:
        return None


def _busiest_day(fact: Fact) -> str | None:
    if (weekday := _weekday(fact, "date")) is None:
        return None
    return f"{_count(fact.value)} changes in one day. A {weekday}. Of course it was."


def _quietest_day(fact: Fact) -> str | None:
    if (weekday := _weekday(fact, "observed_day")) is None:
        return None
    return f"Only {_count(fact.value)} changes all {weekday}. Even the house took a day off."


def _degrees(value: float) -> str:
    return f"{value:,.1f}".removesuffix(".0")


def _temperatures(fact: Fact) -> str | None:
    low = fact.details.get("minimum")
    if not isinstance(low, (int, float)):
        return None
    swing = fact.value - low
    tail = "Layers recommended." if swing >= BIG_SWING_C else "Pretty steady, all told."
    return (
        f"From {_degrees(low)} °C to {_degrees(fact.value)} °C: a {_degrees(swing)}° swing. {tail}"
    )


def _hottest_day(fact: Fact) -> str | None:
    changes = fact.details.get("changes")
    if (weekday := _weekday(fact, "date")) is None or not isinstance(changes, int):
        return None
    if changes == 1:
        return f"A {weekday} at {_degrees(fact.value)} °C, and 1 change at home."
    return f"A {weekday} at {_degrees(fact.value)} °C, and {changes:,} changes at home."


def _humidity(fact: Fact) -> str | None:
    low = fact.details.get("minimum")
    if not isinstance(low, (int, float)):
        return None
    tail = "Static shock season." if low <= DRY_HUMIDITY else "Your hair noticed."
    return f"Anywhere from {_degrees(low)}% to {_degrees(fact.value)}%. {tail}"


def _days_home(fact: Fact) -> str | None:
    return f"Someone was home on {_count(fact.value)} days. The lights were rarely lonely."


def _my_actions(fact: Fact) -> str | None:
    if (daily := _per_day(fact)) is None:
        return None
    return f"{_count(fact.value)} changes with your name on them. About {_count(daily)} a day."


def _my_days_home(fact: Fact) -> str | None:
    return f"{_count(fact.value)} days at home. Home is where the Wi-Fi is."


def _my_days_away(fact: Fact) -> str | None:
    return f"{_count(fact.value)} days out and about. The house kept your seat warm."


def _my_longest_away(fact: Fact) -> str | None:
    days = fact.value / HOURS_PER_DAY
    if days >= 1:
        return f"{_count(days)} days away in one stretch. Hope it was a good one."
    return f"{_count(fact.value)} hours away in one go. Quick trip."


def _my_steps(fact: Fact) -> str | None:
    km = fact.value * STEP_METRES / 1000
    return f"{_count(fact.value)} steps. That's about {_count(km)} km on foot."


def _my_calendar(fact: Fact) -> str | None:
    return f"{_count(fact.value)} events on the calendar. Busy, busy."


def _my_weekend(fact: Fact) -> str | None:
    if fact.value >= 50:  # noqa: PLR2004
        tail = "Weekends are when the real work happens."
    elif fact.value > 100 * 2 / 7:
        tail = "You save a little extra for Saturdays."
    else:
        tail = "Weekdays keep you busy; weekends are for rest."
    return f"{_count(fact.value)}% of your changes landed on a weekend. {tail}"


def _my_door_dash(fact: Fact) -> str | None:
    minutes = fact.details.get("fastest_turnaround_minutes")
    if isinstance(minutes, (int, float)):
        return (
            f"Through the door {_count(fact.value)} times. "
            f"Fastest turnaround: {_count(minutes)} minutes. Forgot your keys?"
        )
    return f"Through the door {_count(fact.value)} times. Welcome home, every time."


def _my_checklist_champion(fact: Fact) -> str | None:
    streak = fact.details.get("longest_streak")
    if isinstance(streak, int) and streak >= 2:  # noqa: PLR2004
        return f"{_count(fact.value)} to-dos ticked off, with a {_count(streak)}-day streak."
    return f"{_count(fact.value)} to-dos ticked off. So satisfying."


def _co2(fact: Fact) -> str | None:
    if fact.value >= HIGH_CO2_PPM:
        return "Maybe crack a window next time."
    return "Fresh air, mostly."


def _power(fact: Fact) -> str | None:
    if fact.value >= BIG_SPIKE_W:
        return f"{_count(fact.value)} watts at once. Something in here means business."
    return f"{_count(fact.value)} watts at its peak."


def _added(noun: str) -> Callable[[Fact], str | None]:
    def quip(fact: Fact) -> str | None:
        if fact.value >= 10:  # noqa: PLR2004
            return f"{_count(fact.value)} new {noun}. Somebody has a hobby."
        return f"{_count(fact.value)} new {noun} joined the house."

    return quip


def _uptime(fact: Fact) -> str | None:
    days = fact.value / HOURS_PER_DAY
    return f"{_count(days)} days of recording, and counting." if days >= 1 else None


def _energy(fact: Fact) -> str | None:
    if fact.details.get("group") != "import" or (daily := _per_day(fact)) is None:
        return None
    return f"About {_count(daily)} kWh a day{since(fact)}."


def _gatekeeper(fact: Fact) -> str | None:
    if fact.details.get("kind") == "garage":
        return f"Up and down {_count(fact.value)} times. The garage door earned its keep."
    if (daily := _per_day(fact)) is None:
        return None
    return f"About {_count(daily)} unlocks a day{since(fact)}. Busy front door."


def _phantom_load(fact: Fact) -> str | None:
    daily = fact.value * HOURS_PER_DAY / 1000
    return f"Even with everything off: about {_count(daily)} kWh a day, just idling."


def _door_left_open(fact: Fact) -> str | None:
    days = fact.value / HOURS_PER_DAY
    if days >= 1:
        return f"Open for {_count(days)} days straight. Were you born in a barn?"
    return f"{_count(fact.value)} hours open in one go. Shut the door, the heating's on!"


def _weekend_house(fact: Fact) -> str | None:
    if fact.value >= WEEKEND_SWING:
        return f"{_count(fact.value)} times as busy at the weekend. Party house?"
    if fact.value <= 1 / WEEKEND_SWING:
        return "Quieter at the weekend. Everyone was out having fun."
    return "Weekend or weekday, the house kept the same pace."


QUIPS: dict[str, Callable[[Fact], str | None]] = {
    "automation_runs": _automations,
    "script_runs": _scripts,
    "total_changes": _changes,
    "media_played": _media,
    "vacuum_runs": _vacuum,
    "busiest_hour": _busiest_hour,
    "co2_peak": _co2,
    "peak_power": _power,
    "devices_added": _added("devices"),
    "integrations_added": _added("integrations"),
    "recording_time": _uptime,
    "energy_totals": _energy,
    "busiest_day": _busiest_day,
    "quietest_day": _quietest_day,
    "days_someone_home": _days_home,
    "temperature_extremes": _temperatures,
    "indoor_temperature_extremes": _temperatures,
    "outdoor_temperature_extremes": _temperatures,
    "humidity_range": _humidity,
    "hottest_day": _hottest_day,
    "my_actions": _my_actions,
    "my_days_home": _my_days_home,
    "my_days_away": _my_days_away,
    "my_longest_away": _my_longest_away,
    "my_steps": _my_steps,
    "my_calendar": _my_calendar,
    "gatekeeper": _gatekeeper,
    "phantom_load": _phantom_load,
    "door_left_open": _door_left_open,
    "weekend_house": _weekend_house,
    "my_weekend": _my_weekend,
    "my_door_dash": _my_door_dash,
    "my_checklist_champion": _my_checklist_champion,
}


def quip(fact: Fact) -> str | None:
    """Return a name-free playful line for this fact, or nothing."""
    builder = QUIPS.get(fact.insight_id)
    return builder(fact) if builder else None
