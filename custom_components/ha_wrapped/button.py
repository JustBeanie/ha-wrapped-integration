"""Native Home Wrapped generation button."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ATTR_SCOPE, SCOPE_HOME
from .entity import WrappedEntity
from .models import WrappedConfigEntry
from .services import async_start_generate

PARALLEL_UPDATES = 0

GENERATE_DESCRIPTION = ButtonEntityDescription(key="generate", translation_key="generate")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WrappedConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the generate button."""
    async_add_entities([WrappedGenerateButton(entry, GENERATE_DESCRIPTION)])


class WrappedGenerateButton(WrappedEntity, ButtonEntity):
    """Start the same authenticated job as callers of ha_wrapped.generate."""

    async def async_press(self) -> None:
        """Generate the default period, retaining the pressing user's context."""
        await async_start_generate(self.hass, self._context or Context(), {ATTR_SCOPE: SCOPE_HOME})
