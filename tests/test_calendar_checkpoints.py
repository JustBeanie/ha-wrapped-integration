"""Selected calendars resume from completed months without saving event payloads."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.components import calendar
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest

from custom_components.ha_wrapped import work
from custom_components.ha_wrapped.checkpoints import CheckpointSession, CheckpointStorage, digest
from custom_components.ha_wrapped.engine.types import Inputs, Period, PeriodContext
from custom_components.ha_wrapped.models import RecapKey
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.calendar_checkpoints import encode, restore
from custom_components.ha_wrapped.providers.personal import PersonalInventoryProvider
from tests.test_activity import USER
from tests.test_personal import Calendar

JANUARY = datetime(2025, 1, 1, tzinfo=UTC)
MARCH = datetime(2025, 3, 1, tzinfo=UTC)
REVISION = "policy"
SOURCES = PersonalSources(("calendar.mine",))


def context(start: datetime = JANUARY, end: datetime = MARCH) -> PeriodContext:
    return PeriodContext(Period(start, end), Inputs(), "user", USER)


def session(storage: CheckpointStorage, *, version: int = 1) -> CheckpointSession:
    return CheckpointSession(
        storage=storage,
        key=RecapKey("user", 2025, USER).as_dict(),
        privacy_token=REVISION,
        version=version,
        publication_lock=asyncio.Lock(),
        guard=AsyncMock(),
    )


def entity_with_events(hass: HomeAssistant) -> Calendar:
    """One private event in each month; every window returns them all."""
    entity = Calendar(
        [
            calendar.CalendarEvent(
                start, start + timedelta(hours=1), "private title", location="private address"
            )
            for start in (JANUARY + timedelta(days=3), JANUARY + timedelta(days=40))
        ]
    )
    hass.data[calendar.DATA_COMPONENT] = SimpleNamespace(get_entity=lambda _: entity)
    return entity


async def collect(
    hass: HomeAssistant, checkpoints: CheckpointSession | None, ctx: PeriodContext | None = None
) -> PeriodContext:
    ctx = ctx or context()
    await PersonalInventoryProvider(
        hass, SourcePolicy(scope="user", user_id=USER), SOURCES, checkpoints
    ).collect(ctx)
    return ctx


async def test_completed_months_resume_without_payloads(hass: HomeAssistant) -> None:
    storage = CheckpointStorage(hass, "calendar-resume")
    entity = entity_with_events(hass)
    first = await collect(hass, session(storage))
    assert first.inputs.calendars["calendar.mine"].count == 2
    assert entity.windows[0] == (JANUARY, JANUARY + timedelta(days=7))
    # Windows never cross a month boundary, so start partitioning stays exact.
    assert (JANUARY + timedelta(days=28), datetime(2025, 2, 1, tzinfo=UTC)) in entity.windows
    saved = await session(storage).get("S11", "2025-01")
    assert saved["calendar:calendar.mine"]["data"] == {"count": 1, "ambiguous": 0}
    assert "private" not in json.dumps(saved)

    entity.windows.clear()
    resumed = await collect(hass, session(storage))
    assert resumed.inputs.calendars["calendar.mine"].count == 2
    assert entity.windows == []
    # A committed regeneration advances the version namespace and reads again.
    await collect(hass, session(storage, version=2))
    assert entity.windows


async def test_live_month_is_read_again(hass: HomeAssistant) -> None:
    storage = CheckpointStorage(hass, "calendar-live")
    entity = entity_with_events(hass)
    now = dt_util.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    # The window must reach now, or after the 10th the month is complete and gets cached.
    live_end = now + timedelta(minutes=1)
    ctx = context(month_start, live_end)
    await collect(hass, session(storage), ctx)
    calls = len(entity.windows)
    await collect(hass, session(storage), context(month_start, live_end))
    assert len(entity.windows) == 2 * calls
    assert await session(storage).get("S11", month_start.strftime("%Y-%m")) == {}


async def test_corrupt_and_mismatched_records_are_reread(hass: HomeAssistant) -> None:
    storage = CheckpointStorage(hass, "calendar-corrupt")
    entity = entity_with_events(hass)
    await collect(hass, session(storage))
    writer = session(storage)
    saved = await writer.get("S11", "2025-01")
    bad = {"count": -1, "ambiguous": 0}
    saved["calendar:calendar.mine"] = {
        **saved["calendar:calendar.mine"],
        "data": bad,
        "output": digest(bad),
    }
    await writer.put("S11", "2025-01", saved)
    entity.windows.clear()
    ctx = await collect(hass, session(storage))
    assert ctx.inputs.calendars["calendar.mine"].count == 2
    assert all(stop <= datetime(2025, 2, 1, tzinfo=UTC) for _, stop in entity.windows)
    assert entity.windows

    # Another period's fingerprint never matches this one's months.
    entity.windows.clear()
    await collect(hass, session(storage), context(JANUARY, MARCH + timedelta(days=1)))
    assert entity.windows


async def test_failed_month_keeps_completed_checkpoints(hass: HomeAssistant) -> None:
    storage = CheckpointStorage(hass, "calendar-timeout")
    entity = entity_with_events(hass)
    original = entity.async_get_events

    async def fail_in_february(
        hass: HomeAssistant, start: datetime, end: datetime
    ) -> list[calendar.CalendarEvent]:
        if start >= datetime(2025, 2, 1, tzinfo=UTC):
            raise TimeoutError
        return await original(hass, start, end)

    with patch.object(entity, "async_get_events", side_effect=fail_in_february):
        ctx = await collect(hass, session(storage))
    assert "calendar.mine" not in ctx.inputs.calendars
    assert ctx.inputs.unavailable["S11.calendar.mine"] == "Selected calendar could not be read."
    entity.windows.clear()
    retried = await collect(hass, session(storage))
    assert retried.inputs.calendars["calendar.mine"].count == 2
    assert all(start >= datetime(2025, 2, 1, tzinfo=UTC) for start, _ in entity.windows)


async def test_checkpoint_failure_falls_back_to_reading(hass: HomeAssistant) -> None:
    storage = CheckpointStorage(hass, "calendar-failed")
    entity_with_events(hass)
    with patch.object(storage, "put", side_effect=OSError):
        ctx = await collect(hass, session(storage))
    assert ctx.inputs.calendars["calendar.mine"].count == 2
    assert "S11.checkpoints" in ctx.inputs.unavailable
    without = await collect(hass, None)
    assert "S11.checkpoints" not in without.inputs.unavailable


def test_restore_rejects_invalid_snapshots() -> None:
    assert restore(encode(3, 1)) == (3, 1)
    for raw in (
        None,
        [],
        {"count": 1},
        {"count": 1, "ambiguous": 0, "title": "x"},
        {"count": True, "ambiguous": 0},
        {"count": 1.0, "ambiguous": 0},
        {"count": -1, "ambiguous": 0},
        {"count": 2**31, "ambiguous": 0},
    ):
        assert restore(raw) is None


async def test_pace_pauses_between_recorder_chunks() -> None:
    with (
        patch.object(work, "CHUNK_PAUSE", 0.25),
        patch("custom_components.ha_wrapped.work.asyncio.sleep") as sleep,
    ):
        await work.async_pace()
    sleep.assert_awaited_once_with(0.25)


@pytest.mark.parametrize("pause", [work.CHUNK_PAUSE])
def test_default_pause_is_short(pause: float) -> None:
    # Long enough to let recorder commits interleave, short enough for the §9 time budget.
    assert 0 < pause <= 0.05
