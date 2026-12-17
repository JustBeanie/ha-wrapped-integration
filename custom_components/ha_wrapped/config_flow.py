"""Config and options flow for HA Wrapped."""

from __future__ import annotations

from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    AreaSelector,
    AreaSelectorConfig,
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from ._compat import vol
from .const import (
    AI_TONES,
    CONF_ADMINS_VIEW_USERS,
    CONF_AI_INCLUDE_NAMES,
    CONF_AI_TASK_ENTITY,
    CONF_AI_TONE,
    CONF_AUTO_GENERATE,
    CONF_AUTO_GENERATE_MONTHLY,
    CONF_EXCLUDED_AREAS,
    CONF_EXCLUDED_ENTITIES,
    CONF_EXCLUDED_PATTERNS,
    CONF_EXCLUDED_USERS,
    CONF_HOME_VISIBILITY,
    CONF_INDOOR_TEMPERATURES,
    CONF_OUTDOOR_TEMPERATURES,
    CONF_ROLLUPS,
    DEFAULT_OPTIONS,
    DOMAIN,
    TITLE,
    VISIBILITY_ADMINS,
    VISIBILITY_EVERYONE,
)
from .models import WrappedConfigEntry
from .permissions import eligible_user


class WrappedConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up HA Wrapped. There is nothing to enter; the flow checks the recorder."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm setup after checking the recorder is running."""
        ready = get_instance(self.hass).async_db_ready
        if not ready.done() or not ready.result():
            return self.async_abort(reason="recorder_not_ready")
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={}, options=dict(DEFAULT_OPTIONS))
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: WrappedConfigEntry) -> WrappedOptionsFlow:
        """Return the options flow."""
        return WrappedOptionsFlow()


class WrappedOptionsFlow(OptionsFlow):
    """Who may see what, and who is left out."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show and save the options."""
        errors = {}
        if user_input is not None:
            overlap = set(user_input.get(CONF_INDOOR_TEMPERATURES, ())) & set(
                user_input.get(CONF_OUTDOOR_TEMPERATURES, ())
            )
            if not overlap:
                return self.async_create_entry(data=user_input)
            errors[CONF_OUTDOOR_TEMPERATURES] = "temperature_overlap"

        users = [u for u in await self.hass.auth.async_get_users() if eligible_user(u)]
        user_options = [SelectOptionDict(value=u.id, label=u.name or u.id) for u in users]
        current = {**DEFAULT_OPTIONS, **self.config_entry.options, **(user_input or {})}
        known_ids = {u.id for u in users}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOME_VISIBILITY, default=current[CONF_HOME_VISIBILITY]
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[VISIBILITY_ADMINS, VISIBILITY_EVERYONE],
                        translation_key=CONF_HOME_VISIBILITY,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_ADMINS_VIEW_USERS, default=current[CONF_ADMINS_VIEW_USERS]
                ): BooleanSelector(),
                vol.Optional(
                    CONF_EXCLUDED_USERS,
                    default=[u for u in current[CONF_EXCLUDED_USERS] if u in known_ids],
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=user_options, multiple=True, mode=SelectSelectorMode.DROPDOWN
                    )
                ),
                vol.Optional(
                    CONF_EXCLUDED_ENTITIES, default=current[CONF_EXCLUDED_ENTITIES]
                ): EntitySelector(EntitySelectorConfig(multiple=True)),
                vol.Optional(
                    CONF_EXCLUDED_AREAS, default=current[CONF_EXCLUDED_AREAS]
                ): AreaSelector(AreaSelectorConfig(multiple=True)),
                vol.Optional(
                    CONF_EXCLUDED_PATTERNS, default=current[CONF_EXCLUDED_PATTERNS]
                ): TextSelector(TextSelectorConfig(multiple=True)),
                vol.Required(CONF_ROLLUPS, default=current[CONF_ROLLUPS]): BooleanSelector(),
                vol.Required(
                    CONF_AUTO_GENERATE, default=current[CONF_AUTO_GENERATE]
                ): BooleanSelector(),
                vol.Required(
                    CONF_AUTO_GENERATE_MONTHLY, default=current[CONF_AUTO_GENERATE_MONTHLY]
                ): BooleanSelector(),
                vol.Optional(
                    CONF_INDOOR_TEMPERATURES, default=current[CONF_INDOOR_TEMPERATURES]
                ): EntitySelector(
                    EntitySelectorConfig(domain="sensor", device_class="temperature", multiple=True)
                ),
                vol.Optional(
                    CONF_OUTDOOR_TEMPERATURES, default=current[CONF_OUTDOOR_TEMPERATURES]
                ): EntitySelector(
                    EntitySelectorConfig(domain="sensor", device_class="temperature", multiple=True)
                ),
                # Off until an AI Task entity is chosen; clearing the field turns AI off again.
                vol.Optional(
                    CONF_AI_TASK_ENTITY,
                    description={"suggested_value": current.get(CONF_AI_TASK_ENTITY)},
                ): EntitySelector(EntitySelectorConfig(domain="ai_task")),
                vol.Required(CONF_AI_TONE, default=current[CONF_AI_TONE]): SelectSelector(
                    SelectSelectorConfig(
                        options=list(AI_TONES),
                        translation_key=CONF_AI_TONE,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(
                    CONF_AI_INCLUDE_NAMES, default=current[CONF_AI_INCLUDE_NAMES]
                ): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
