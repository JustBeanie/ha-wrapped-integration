"""The ha_wrapped.generate action."""

from __future__ import annotations

from homeassistant.core import (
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
from .models import AlreadyRunningError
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


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def _async_generate(call: ServiceCall) -> ServiceResponse:
        entry = loaded_entry(hass)
        if entry is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
        caller = None
        if call.context.user_id is not None:
            caller = await hass.auth.async_get_user(call.context.user_id)
            if caller is None or not caller.is_active:
                raise Unauthorized(context=call.context)
        try:
            key = await async_resolve_key(
                hass,
                call.data[ATTR_SCOPE],
                call.data.get(ATTR_YEAR),
                call.data.get(ATTR_USER_ID),
                caller.id if caller else None,
                month=call.data.get("month"),
                start=call.data.get("start"),
                end=call.data.get("end"),
            )
            check_generate(caller, entry.runtime_data.settings, key)
            job = entry.runtime_data.jobs.async_start(key, actor_id=call.context.user_id)
        except InvalidRequestError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=err.reason
            ) from err
        except PermissionDeniedError as err:
            raise Unauthorized(context=call.context) from err
        except AlreadyRunningError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="already_running"
            ) from err
        return {"job": job.as_dict()}

    hass.services.async_register(
        DOMAIN,
        SERVICE_GENERATE,
        _async_generate,
        schema=GENERATE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
