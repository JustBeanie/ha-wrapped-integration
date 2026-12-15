"""Ready events for completed, durably saved recaps."""

from __future__ import annotations

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .entity import WrappedEntity
from .models import Job, JobState, WrappedConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WrappedConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one ready-event entity for user automations."""
    async_add_entities([WrappedReadyEvent(entry, "recap")])


class WrappedReadyEvent(WrappedEntity, EventEntity):
    """Expose scope and period, never owner IDs, source IDs or story content."""

    entity_description = EventEntityDescription(
        key="recap", translation_key="recap", name=None, event_types=["recap_ready"]
    )

    async def async_added_to_hass(self) -> None:
        """Listen for new completions; do not replay old jobs on enable or reload."""
        await super().async_added_to_hass()
        self._last_job_id: str | None = None
        self.async_on_remove(self.jobs.async_subscribe(self._async_job_updated))

    @callback
    def _async_job_updated(self, job: Job) -> None:
        """Trigger once, after the runner has committed the recap."""
        if job.state is not JobState.READY or job.finished is None or job.id == self._last_job_id:
            return
        self._last_job_id = job.id
        period = job.key.period(dt_util.get_default_time_zone())
        self._trigger_event(
            "recap_ready",
            {
                "scope": job.key.scope,
                "period": period.as_dict(),
            },
        )
        self.async_write_ha_state()
