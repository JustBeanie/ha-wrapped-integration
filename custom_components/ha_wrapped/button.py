"""Native Home Wrapped generation button."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ATTR_SCOPE, DOMAIN, SCOPE_HOME, SERVICE_GENERATE
from .entity import WrappedEntity
from .models import WrappedConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WrappedConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the generate button."""
    async_add_entities([WrappedGenerateButton(entry, "generate")])


class WrappedGenerateButton(WrappedEntity, ButtonEntity):
    """Use the same authenticated action as callers of ha_wrapped.generate."""

    async def async_press(self) -> None:
        """Generate the default period, retaining the pressing user's context."""
        await self.hass.services.async_call(
            DOMAIN,
            SERVICE_GENERATE,
            {ATTR_SCOPE: SCOPE_HOME},
            blocking=True,
            context=self._context,
        )
