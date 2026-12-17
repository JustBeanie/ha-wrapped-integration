"""Statistics checkpoint encoding preserves cumulative and adjacent-hour boundaries."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
import math
import re
from typing import Any

from homeassistant.util import dt as dt_util

from custom_components.ha_wrapped.engine.types import Period, Statistic

DATES = ("first", "last", "minimum_at", "maximum_at", "previous_at", "floor_at", "sum_at")
NUMBERS = ("total", "previous_sum", "minimum", "maximum", "previous_mean", "floor")
COUNTS = ("samples", "battery_rises")
MONTHS_IN_YEAR = 12
MAX_MONTHS = 13
MAX_DAYS = MAX_MONTHS * 31
HOURS_PER_LOCAL_DAY = 25


def months(period: Period) -> Iterator[tuple[str, datetime, datetime]]:
    """Yield disjoint requested local months, including partial months and DST offsets."""
    cursor = period.start
    zone = period.zone
    while cursor < period.end:
        local = cursor.astimezone(zone)
        following = datetime(
            local.year + int(local.month == MONTHS_IN_YEAR),
            local.month % MONTHS_IN_YEAR + 1,
            1,
            tzinfo=zone,
        ).astimezone(cursor.tzinfo)
        end = min(following, period.end)
        yield local.strftime("%Y-%m"), cursor, end
        cursor = end


def encode(stat: Statistic) -> dict[str, Any]:
    """Keep only arithmetic state; current names, units and source metadata are reprobed."""
    return {
        **{key: value.isoformat() if (value := getattr(stat, key)) else None for key in DATES},
        **{key: getattr(stat, key) for key in (*NUMBERS, *COUNTS)},
        "months": dict(stat.months),
        "days": {day: [total, hours] for day, (total, hours) in stat.days.items()},
    }


def restore(stat: Statistic, raw: Any) -> Statistic | None:
    """Corrupt reductions are cache misses, never partially applied or published facts."""
    if not isinstance(raw, dict) or set(raw) != {*DATES, *NUMBERS, *COUNTS, "months", "days"}:
        return None
    values = _dates(raw)
    if values is None or not _valid_months(raw["months"]) or not _valid_days(raw["days"]):
        return None
    for key in NUMBERS:
        value = raw[key]
        if value is None and key != "total":
            values[key] = None
        elif type(value) in (int, float) and math.isfinite(value):
            values[key] = value
        else:
            return None
    for key in COUNTS:
        if type(raw[key]) is not int or raw[key] < 0:
            return None
        values[key] = raw[key]
    return replace(
        stat,
        **values,
        months=dict(raw["months"]),
        days={day: (float(total), hours) for day, (total, hours) in raw["days"].items()},
    )


def _dates(raw: dict[str, Any]) -> dict[str, Any] | None:
    values: dict[str, Any] = {}
    for key in DATES:
        if raw[key] is None:
            values[key] = None
        elif (
            isinstance(raw[key], str)
            and (parsed := dt_util.parse_datetime(raw[key])) is not None
            and parsed.tzinfo is not None
        ):
            values[key] = parsed
        else:
            return None
    return values


def _valid_months(monthly: Any) -> bool:
    return (
        isinstance(monthly, dict)
        and len(monthly) <= MAX_MONTHS
        and all(
            isinstance(key, str)
            and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", key)
            and type(value) in (int, float)
            and math.isfinite(value)
            and value >= 0
            for key, value in monthly.items()
        )
    )


def _valid_days(daily: Any) -> bool:
    return (
        isinstance(daily, dict)
        and len(daily) <= MAX_DAYS
        and all(
            isinstance(key, str)
            and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])", key)
            and isinstance(value, list)
            and len(value) == 2  # noqa: PLR2004 -- [sum of hourly means, hours]
            and type(value[0]) in (int, float)
            and math.isfinite(value[0])
            and type(value[1]) is int
            and 0 < value[1] <= HOURS_PER_LOCAL_DAY
            for key, value in daily.items()
        )
    )
