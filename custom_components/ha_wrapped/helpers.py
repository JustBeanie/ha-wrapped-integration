"""Shared helpers: finding the loaded entry and resolving recap keys."""

from __future__ import annotations

from datetime import date, timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN, FIRST_YEAR, SCOPE_HOME
from .models import RecapKey, WrappedConfigEntry
from .permissions import eligible_user

DECEMBER = 12
MAX_CUSTOM_DAYS = 366


class InvalidRequestError(Exception):
    """The request is malformed. `reason` is a translation key."""

    def __init__(self, reason: str) -> None:
        """Store the reason."""
        super().__init__(reason)
        self.reason = reason


def loaded_entry(hass: HomeAssistant) -> WrappedConfigEntry | None:
    """Return the loaded config entry, or None."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry
    return None


def default_year() -> int:
    """Return the year a recap covers by default.

    December previews the current year; the rest of the year shows last year.
    """
    now = dt_util.now()
    return now.year if now.month == DECEMBER else now.year - 1


async def async_resolve_key(
    hass: HomeAssistant,
    scope: str,
    year: int | None,
    user_id: str | None,
    caller_id: str | None,
    *,
    month: int | None = None,
    start: str | None = None,
    end: str | None = None,
) -> RecapKey:
    """Validate a request and return its RecapKey.

    For user recaps `user_id` defaults to the caller. Raises InvalidRequestError.
    """
    if start is not None or end is not None:
        try:
            first, last = date.fromisoformat(start or ""), date.fromisoformat(end or "")
        except ValueError as err:
            raise InvalidRequestError("invalid_period") from err
        if month is not None or not first < last or (year is not None and year != first.year):
            raise InvalidRequestError("invalid_period")
        if (last - first).days > MAX_CUSTOM_DAYS or last > dt_util.now().date() + timedelta(days=1):
            raise InvalidRequestError("invalid_period")
        year = first.year
        start, end = first.isoformat(), last.isoformat()
    if month is not None and not 1 <= month <= DECEMBER:
        raise InvalidRequestError("invalid_period")
    if year is None:
        year = default_year()
    if not FIRST_YEAR <= year <= dt_util.now().year:
        raise InvalidRequestError("invalid_year")
    if scope == SCOPE_HOME:
        return RecapKey(scope=scope, year=year, month=month, start=start, end=end)
    target = user_id or caller_id
    if target is None:
        raise InvalidRequestError("user_required")
    user = await hass.auth.async_get_user(target)
    if user is None or not eligible_user(user):
        raise InvalidRequestError("unknown_user")
    return RecapKey(scope=scope, year=year, user_id=target, month=month, start=start, end=end)
