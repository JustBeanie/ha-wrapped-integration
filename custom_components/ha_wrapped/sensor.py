"""Operational generation status, without recap contents or user identities."""

from __future__ import annotations

from abc import abstractmethod
from datetime import datetime

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import WrappedEntity
from .models import Job, JobState, WrappedConfigEntry

PARALLEL_UPDATES = 0

STATUS_DESCRIPTION = SensorEntityDescription(
    key="status",
    translation_key="status",
    device_class=SensorDeviceClass.ENUM,
    entity_category=EntityCategory.DIAGNOSTIC,
    options=["idle", "generating", "ready", "error"],
)
LAST_GENERATED_DESCRIPTION = SensorEntityDescription(
    key="last_generated",
    translation_key="last_generated",
    device_class=SensorDeviceClass.TIMESTAMP,
    entity_category=EntityCategory.DIAGNOSTIC,
)
PROGRESS_DESCRIPTION = SensorEntityDescription(
    key="progress",
    translation_key="progress",
    native_unit_of_measurement=PERCENTAGE,
    entity_category=EntityCategory.DIAGNOSTIC,
    entity_registry_enabled_default=False,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WrappedConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the diagnostic generation sensors."""
    async_add_entities(
        [
            WrappedStatusSensor(entry, STATUS_DESCRIPTION),
            WrappedLastGeneratedSensor(entry, LAST_GENERATED_DESCRIPTION),
            WrappedProgressSensor(entry, PROGRESS_DESCRIPTION),
        ]
    )


class WrappedJobSensor(WrappedEntity, SensorEntity):
    """Follow the runner's push updates, starting from the latest known job."""

    async def async_added_to_hass(self) -> None:
        """Attach updates only while the entity is enabled and loaded."""
        await super().async_added_to_hass()
        self.async_on_remove(self.jobs.async_subscribe(self._async_job_updated))
        if self.jobs.jobs:
            self._async_job_updated(max(self.jobs.jobs.values(), key=lambda job: job.started))

    @abstractmethod
    @callback
    def _async_job_updated(self, job: Job) -> None:
        """Update from one job notification."""


class WrappedStatusSensor(WrappedJobSensor):
    """Mirror the runner state; a restart never restores a stale running state."""

    _attr_native_value = "idle"

    @callback
    def _async_job_updated(self, job: Job) -> None:
        """Publish the job state; cancellation returns to idle."""
        self._attr_native_value = "idle" if job.state is JobState.CANCELLED else job.state.value
        self.async_write_ha_state()


class WrappedProgressSensor(WrappedJobSensor):
    """Show the current job's progress as a percentage."""

    _attr_native_value = 0

    @callback
    def _async_job_updated(self, job: Job) -> None:
        """Publish progress; cancellation returns to zero."""
        progress = 0.0 if job.state is JobState.CANCELLED else job.progress
        self._attr_native_value = round(progress * 100)
        self.async_write_ha_state()


class WrappedLastGeneratedSensor(WrappedJobSensor, RestoreSensor):
    """Keep the last successful completion time across restarts."""

    async def async_added_to_hass(self) -> None:
        """Restore the last completion time before following new jobs."""
        if (data := await self.async_get_last_sensor_data()) is not None and isinstance(
            data.native_value, datetime
        ):
            self._attr_native_value = data.native_value
        await super().async_added_to_hass()

    @callback
    def _async_job_updated(self, job: Job) -> None:
        """Advance only when a recap has been saved; failures keep the previous time."""
        if job.state is not JobState.READY or job.finished is None:
            return
        self._attr_native_value = job.finished
        self.async_write_ha_state()
