"""Calendar boundaries, request validation and period/owner cache separation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped.helpers import InvalidRequestError, async_resolve_key
from custom_components.ha_wrapped.models import Recap, RecapKey
from custom_components.ha_wrapped.storage import RecapStorage


@pytest.mark.parametrize(
    "period_request",
    [
        {"month": 0},
        {"month": 13},
        {"start": "bad", "end": "2025-01-02"},
        {"start": "2025-01-01"},
        {"end": "2025-01-01"},
        {"start": "2025-01-02", "end": "2025-01-01"},
        {"start": "2024-01-01", "end": "2025-02-01"},
        {"start": "2090-01-01", "end": "2090-02-01"},
        {"start": "2025-01-01", "end": "2025-02-01", "month": 1},
    ],
)
async def test_invalid_periods(hass: HomeAssistant, period_request: dict[str, Any]) -> None:
    """Reject malformed, mixed, reversed, excessive and future custom windows."""
    with pytest.raises(InvalidRequestError, match="invalid_period"):
        await async_resolve_key(hass, "home", None, None, None, **period_request)


async def test_period_boundaries(hass: HomeAssistant) -> None:
    """Month boundaries account for leap days, local DST and the December rollover."""
    march = await async_resolve_key(hass, "home", 2025, None, None, month=3)
    assert (
        march.period(ZoneInfo("America/Denver")).end
        - march.period(ZoneInfo("America/Denver")).start
    ).total_seconds() == 743 * 3600
    february = RecapKey("home", 2024, month=2).period(ZoneInfo("UTC"))
    assert (february.end - february.start).days == 29
    assert RecapKey("home", 2025, month=12).period(ZoneInfo("UTC")).end == datetime(
        2026, 1, 1, tzinfo=UTC
    )
    custom = await async_resolve_key(
        hass, "home", None, None, None, start="20250101", end="20250201"
    )
    assert custom.year == 2025
    assert custom.start == "2025-01-01"
    assert custom.period(ZoneInfo("UTC")).end == datetime(2025, 2, 1, tzinfo=UTC)
    with pytest.raises(InvalidRequestError, match="invalid_period"):
        await async_resolve_key(
            hass, "home", 2024, None, None, start="2025-01-01", end="2025-02-01"
        )


async def test_period_storage_does_not_alias_year_or_owner(hass: HomeAssistant) -> None:
    """Year, month, custom and personal entries must remain independently addressable."""
    storage = RecapStorage(hass, "fixture")
    keys = [
        RecapKey("home", 2025),
        RecapKey("home", 2025, month=1),
        RecapKey("home", 2025, start="2025-01-01", end="2025-02-01"),
        RecapKey("user", 2025, "one", month=1),
        RecapKey("user", 2025, "two", month=1),
    ]
    for index, key in enumerate(keys):
        await storage.save(Recap(key, datetime(2026, 1, 1, tzinfo=UTC), 1, ({"id": str(index)},)))
    reloaded = RecapStorage(hass, "fixture")
    for index, key in enumerate(keys):
        recap = await reloaded.get(key)
        assert recap is not None
        assert recap.cards == ({"id": str(index)},)


@pytest.mark.usefixtures("setup_integration")
@pytest.mark.parametrize("period", [{"month": 1}, {"start": "2025-01-01", "end": "2025-02-01"}])
async def test_period_websocket_authorization(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    period: dict[str, Any],
) -> None:
    """Extending the period contract must preserve server-side home permissions."""
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id(
        {"type": "ha_wrapped/recap/get", "scope": "home", "year": 2025, **period}
    )
    response = await client.receive_json()
    assert response["error"]["code"] == "unauthorized"
