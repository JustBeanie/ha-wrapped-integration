"""Tests for the ha_wrapped.generate action."""

from __future__ import annotations

import asyncio

from homeassistant.auth.models import User
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.const import (
    CONF_EXCLUDED_USERS,
    DEFAULT_OPTIONS,
    DOMAIN,
    SERVICE_GENERATE,
)


async def _generate(hass: HomeAssistant, context: Context | None = None, **data: object) -> object:
    return await hass.services.async_call(
        DOMAIN, SERVICE_GENERATE, data, blocking=True, return_response=True, context=context
    )


async def test_generate_from_automation(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """An automation (no user) can generate Home Wrapped."""
    response = await _generate(hass, scope="home", year=2025)
    assert response["job"]["scope"] == "home"  # type: ignore[index]
    await hass.async_block_till_done(wait_background_tasks=True)
    assert setup_integration.runtime_data.jobs.recaps


async def test_user_scope_needs_user_without_context(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """With no user behind the call, a user recap needs user_id."""
    with pytest.raises(ServiceValidationError) as err:
        await _generate(hass, scope="user")
    assert err.value.translation_key == "user_required"


async def test_user_scope_for_named_user(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    """An automation can generate a named user's recap."""
    response = await _generate(hass, scope="user", user_id=hass_read_only_user.id)
    assert response["job"]["user_id"] == hass_read_only_user.id  # type: ignore[index]


async def test_non_admin_cannot_generate_home(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    """A non-admin running the action can't generate Home Wrapped."""
    with pytest.raises(Unauthorized):
        await _generate(hass, Context(user_id=hass_read_only_user.id), scope="home")


async def test_non_admin_generates_own(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    """A non-admin running the action gets their own recap by default."""
    response = await _generate(hass, Context(user_id=hass_read_only_user.id), scope="user")
    assert response["job"]["user_id"] == hass_read_only_user.id  # type: ignore[index]


async def test_unknown_context_user(
    hass: HomeAssistant, setup_integration: MockConfigEntry
) -> None:
    """A context naming a user that doesn't exist is refused."""
    with pytest.raises(Unauthorized):
        await _generate(hass, Context(user_id="ghost"), scope="home")


@pytest.mark.parametrize("year", [1999, 3000])
async def test_invalid_year(
    hass: HomeAssistant, setup_integration: MockConfigEntry, year: int
) -> None:
    """Years outside the range are refused."""
    with pytest.raises(ServiceValidationError) as err:
        await _generate(hass, scope="home", year=year)
    assert err.value.translation_key == "invalid_year"


async def test_excluded_user(
    hass: HomeAssistant, setup_integration: MockConfigEntry, hass_read_only_user: User
) -> None:
    """Excluded users get no recap, even from an automation."""
    hass.config_entries.async_update_entry(
        setup_integration,
        options={**DEFAULT_OPTIONS, CONF_EXCLUDED_USERS: [hass_read_only_user.id]},
    )
    await hass.async_block_till_done()
    with pytest.raises(Unauthorized):
        await _generate(hass, scope="user", user_id=hass_read_only_user.id)


async def test_already_running(
    hass: HomeAssistant, setup_integration: MockConfigEntry, blocked_job: asyncio.Event
) -> None:
    """A second job while one runs raises a translated error."""
    await _generate(hass, scope="home")
    with pytest.raises(HomeAssistantError) as err:
        await _generate(hass, scope="home")
    assert err.value.translation_key == "already_running"
    blocked_job.set()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_not_loaded(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    """The action raises while the entry is unloaded."""
    await hass.config_entries.async_unload(setup_integration.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await _generate(hass, scope="home")
    assert err.value.translation_key == "not_loaded"
