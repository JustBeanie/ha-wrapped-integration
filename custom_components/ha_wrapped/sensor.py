"""Operational generation status, without recap contents or user identities."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .entity import WrappedEntity
from .models import Job, JobState, WrappedConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WrappedConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the diagnostic status sensor."""
    async_add_entities([WrappedStatusSensor(entry, "status")])


class WrappedStatusSensor(WrappedEntity, SensorEntity, RestoreEntity):
    """Mirror job progress and restore only the last successful completion time."""

    entity_description = SensorEntityDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=["idle", "generating", "ready", "error"],
    )
    _attr_native_value = "idle"
    _unrecorded_attributes = frozenset({"progress"})

    async def async_added_to_hass(self) -> None:
        """Attach updates only while the entity is enabled and loaded."""
        await super().async_added_to_hass()
        self._attr_extra_state_attributes = {"progress": 0.0, "last_generated": None}
        if (state := await self.async_get_last_state()) is not None:
            restored = state.attributes.get("last_generated")
            if isinstance(restored, str) and dt_util.parse_datetime(restored) is not None:
                self._attr_extra_state_attributes["last_generated"] = restored
        self.async_on_remove(self.jobs.async_subscribe(self._async_job_updated))
        if self.jobs.jobs:
            self._async_job_updated(max(self.jobs.jobs.values(), key=lambda job: job.started))

    @callback
    def _async_job_updated(self, job: Job) -> None:
        """Publish operational fields only; cancellation returns to idle."""
        self._attr_native_value = "idle" if job.state is JobState.CANCELLED else job.state.value
        attributes: dict[str, Any] = self._attr_extra_state_attributes
        attributes["progress"] = job.progress
        if job.state is JobState.READY and job.finished is not None:
            attributes["last_generated"] = job.finished.isoformat()
        self.async_write_ha_state()
