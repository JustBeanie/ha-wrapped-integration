"""HA Wrapped: a year-in-review story for your home and for each user."""

from __future__ import annotations

import asyncio
from functools import partial
import logging

from homeassistant.components.recorder import get_instance
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from .checkpoints import CheckpointStorage
from .const import (
    DOMAIN,
    ISSUE_AI_ENTITY_MISSING,
    ISSUE_STALE_ROLLUPS,
    ISSUE_UNSUPPORTED_SCHEMA,
    SUPPORTED_SCHEMA_VERSIONS,
)
from .media_http import async_register_views
from .media_library import MediaLibrary
from .models import JobManager, WrappedConfigEntry, WrappedData
from .narration import async_check_entity as async_check_ai_entity
from .notifications import NotificationCoordinator, NotificationPreferences
from .observation_storage import ObservationStorage
from .observations import ObservationCoordinator
from .panel import async_register_frontend, async_register_static, async_unregister_frontend
from .privacy import SIGNAL_PRIVACY_CHANGED, PrivacyPreferences
from .recovery import RecoveryStorage
from .rollup import RollupCoordinator
from .rollup_storage import RollupStorage
from .schedule import ScheduleCoordinator, ScheduleStorage
from .services import async_setup_services
from .storage import RecapStorage
from .websocket_api import async_register as async_register_websocket

_LOGGER = logging.getLogger(__name__)
PLATFORMS = (Platform.SENSOR, Platform.BUTTON, Platform.EVENT)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register WebSocket commands and actions once per run."""
    async_register_websocket(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WrappedConfigEntry) -> bool:
    """Set up HA Wrapped from a config entry."""
    recorder = get_instance(hass)
    ready = recorder.async_db_ready
    if not ready.done() or not ready.result():
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="recorder_not_ready")

    schema_version = recorder.schema_version
    supported = schema_version in SUPPORTED_SCHEMA_VERSIONS
    if supported:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_UNSUPPORTED_SCHEMA)
    else:
        _LOGGER.warning(
            "Recorder schema %s has not been tested with HA Wrapped; using history helper fallback",
            schema_version,
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_UNSUPPORTED_SCHEMA,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_UNSUPPORTED_SCHEMA,
            translation_placeholders={
                "version": str(schema_version),
                "supported": ", ".join(str(v) for v in sorted(SUPPORTED_SCHEMA_VERSIONS)),
            },
        )

    jobs = JobManager(hass, entry)
    # Independent startup reads run together; the bundle is hashed once per HA run.
    bundle_url, *loaded = await asyncio.gather(
        async_register_static(hass),
        jobs.privacy.async_load(),
        _async_load_recovery(jobs),
        return_exceptions=True,
    )
    for result in loaded:
        if isinstance(result, BaseException):
            raise result
    if isinstance(bundle_url, BaseException):
        raise bundle_url
    dialect = recorder.dialect_name
    entry.runtime_data = WrappedData(
        entry=entry,
        jobs=jobs,
        schema_version=schema_version,
        schema_supported=supported,
        dialect=dialect.value if dialect else None,
        bundle_url=bundle_url,
    )
    rollups = RollupCoordinator(hass, entry, entry.runtime_data.jobs)
    entry.runtime_data.rollups = rollups
    observations = ObservationCoordinator(hass, entry, entry.runtime_data.jobs)
    entry.runtime_data.observations = observations
    entry.async_on_unload(observations.async_stop)
    entry.async_on_unload(rollups.async_stop)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await async_register_frontend(hass, bundle_url)
    # Also runs when a later setup step fails, so a failed entry leaves no panel behind.
    entry.async_on_unload(partial(async_unregister_frontend, hass, bundle_url))
    async_register_views(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Loading the journal and scanning every device must not hold up setup (#108).
    observations.async_start()
    rollups.async_configure()
    entry.async_on_unload(async_at_started(hass, entry.runtime_data.jobs.async_restore))
    notifications = NotificationCoordinator(hass, entry, entry.runtime_data.jobs)
    entry.runtime_data.notifications = notifications
    schedule = ScheduleCoordinator(hass, entry, entry.runtime_data.jobs)
    entry.runtime_data.schedule = schedule
    entry.async_on_unload(notifications.async_stop)
    entry.async_on_unload(schedule.async_stop)
    schedule.async_configure()
    async_check_ai_entity(hass, entry.runtime_data.settings.ai_task_entity)
    runtime = entry.runtime_data

    async def _async_shutdown(_event: Event) -> None:
        await _async_stop_runtime(runtime)

    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, _async_shutdown))
    return True


async def _async_load_recovery(jobs: JobManager) -> None:
    """Retry setup later when interrupted-generation metadata can't be read yet."""
    try:
        await jobs.async_load_recovery()
    except (OSError, HomeAssistantError):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN, translation_key="recovery_not_ready"
        ) from None


async def _async_options_updated(hass: HomeAssistant, entry: WrappedConfigEntry) -> None:
    """Refresh connected clients without restarting or losing their running job."""
    entry.runtime_data.jobs.recaps.clear()
    if entry.runtime_data.rollups is not None:
        entry.runtime_data.rollups.async_configure()
    if entry.runtime_data.observations is not None:
        await entry.runtime_data.observations.async_configure()
    if entry.runtime_data.schedule is not None:
        entry.runtime_data.schedule.async_configure()
    async_check_ai_entity(hass, entry.runtime_data.settings.ai_task_entity)
    async_dispatcher_send(hass, SIGNAL_PRIVACY_CHANGED)


async def async_unload_entry(hass: HomeAssistant, entry: WrappedConfigEntry) -> bool:
    """Unload a config entry: stop the job and remove the panel."""
    runtime = entry.runtime_data
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await _async_stop_runtime(runtime)
    return True


async def _async_stop_runtime(runtime: WrappedData) -> None:
    runtime.jobs.async_prepare_stop()
    if runtime.schedule is not None:
        runtime.schedule.async_stop()
    if runtime.notifications is not None:
        runtime.notifications.async_stop()
    if runtime.rollups is not None:
        runtime.rollups.async_stop()
    if runtime.observations is not None:
        runtime.observations.async_stop()
    await runtime.jobs.async_wait_stopped()
    if runtime.schedule is not None:
        await runtime.schedule.async_wait_stopped()
    if runtime.notifications is not None:
        await runtime.notifications.async_wait_stopped()
    if runtime.rollups is not None:
        await runtime.rollups.async_wait_stopped()
    if runtime.observations is not None:
        await runtime.observations.async_flush()


async def async_remove_entry(hass: HomeAssistant, entry: WrappedConfigEntry) -> None:
    """Clean up when the integration is removed."""
    ir.async_delete_issue(hass, DOMAIN, ISSUE_UNSUPPORTED_SCHEMA)
    ir.async_delete_issue(hass, DOMAIN, ISSUE_STALE_ROLLUPS)
    ir.async_delete_issue(hass, DOMAIN, ISSUE_AI_ENTITY_MISSING)
    await RecapStorage(hass, entry.entry_id).remove()
    await PrivacyPreferences(hass, entry.entry_id).async_remove()
    await RollupStorage(hass, entry.entry_id).remove()
    await ObservationStorage(hass, entry.entry_id).remove()
    await CheckpointStorage(hass, entry.entry_id).remove()
    await RecoveryStorage(hass, entry.entry_id).remove()
    await ScheduleStorage(hass, entry.entry_id).remove()
    await NotificationPreferences(hass, entry.entry_id).remove()
    await MediaLibrary(hass, entry.entry_id).async_remove()
