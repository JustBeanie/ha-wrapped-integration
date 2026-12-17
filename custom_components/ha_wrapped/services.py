"""The ha_wrapped.generate action."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import (
    Context,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized

from ._compat import vol
from .const import ATTR_SCOPE, ATTR_USER_ID, ATTR_YEAR, DOMAIN, SCOPES, SERVICE_GENERATE
from .helpers import InvalidRequestError, async_resolve_key, loaded_entry
from .models import AlreadyRunningError, Job
from .permissions import PermissionDeniedError, check_generate

GENERATE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_SCOPE): vol.In(SCOPES),
        vol.Optional(ATTR_YEAR): vol.Coerce(int),
        vol.Optional(ATTR_USER_ID): str,
        vol.Optional("month"): vol.Coerce(int),
        vol.Optional("start"): str,
        vol.Optional("end"): str,
    }
)


async def async_start_generate(
    hass: HomeAssistant, context: Context, data: Mapping[str, Any]
) -> Job:
    """Start a recap job for the caller in context, enforcing the action's checks."""
    entry = loaded_entry(hass)
    if entry is None:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
    caller = None
    if context.user_id is not None:
        caller = await hass.auth.async_get_user(context.user_id)
        if caller is None or not caller.is_active:
            raise Unauthorized(context=context)
    try:
        key = await async_resolve_key(
            hass,
            data[ATTR_SCOPE],
            data.get(ATTR_YEAR),
            data.get(ATTR_USER_ID),
            caller.id if caller else None,
            month=data.get("month"),
            start=data.get("start"),
            end=data.get("end"),
        )
        check_generate(caller, entry.runtime_data.settings, key)
        return entry.runtime_data.jobs.async_start(key, actor_id=context.user_id)
    except InvalidRequestError as err:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key=err.reason) from err
    except PermissionDeniedError as err:
        raise Unauthorized(context=context) from err
    except AlreadyRunningError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="already_running"
        ) from err


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def _async_generate(call: ServiceCall) -> ServiceResponse:
        job = await async_start_generate(hass, call.context, call.data)
        return {"job": job.as_dict()}

    hass.services.async_register(
        DOMAIN,
        SERVICE_GENERATE,
        _async_generate,
        schema=GENERATE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
