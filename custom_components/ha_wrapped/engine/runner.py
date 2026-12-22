"""Collect available sources and generate a reproducible Home story."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, tzinfo
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from sqlalchemy.exc import SQLAlchemyError

from custom_components.ha_wrapped.insights.activity import DETAIL_INSIGHTS
from custom_components.ha_wrapped.insights.catalogue import CATALOGUE_INSIGHTS
from custom_components.ha_wrapped.insights.habits import HABIT_INSIGHTS
from custom_components.ha_wrapped.insights.home import INSIGHTS
from custom_components.ha_wrapped.insights.household import HOUSEHOLD_INSIGHTS
from custom_components.ha_wrapped.insights.observations import OBSERVATION_INSIGHTS
from custom_components.ha_wrapped.insights.personal import PERSONAL_INSIGHTS
from custom_components.ha_wrapped.insights.temperature import TEMPERATURE_INSIGHTS
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.privacy import PersonalSources
from custom_components.ha_wrapped.providers.access import async_source_policy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.home import (
    EnergyProvider,
    RegistryProvider,
    SystemProvider,
    UserProvider,
)
from custom_components.ha_wrapped.providers.household import HouseholdPresenceProvider
from custom_components.ha_wrapped.providers.observations import ObservationProvider
from custom_components.ha_wrapped.providers.personal import (
    ManualShareProvider,
    PersonalInventoryProvider,
    PhoneActivityProvider,
    PresenceProvider,
)
from custom_components.ha_wrapped.providers.rollups import (
    SavedActivityProvider,
    SavedHouseholdProvider,
    SavedPersonalProvider,
)
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider
from custom_components.ha_wrapped.providers.updates import UpdateProvider
from custom_components.ha_wrapped.work import WorkCancelledError, async_worker

from .story import Candidate, assemble
from .types import SKIP_REASONS, Inputs, Insight, Period, PeriodContext, Provider, Skip

if TYPE_CHECKING:
    from custom_components.ha_wrapped.checkpoints import CheckpointSession
    from custom_components.ha_wrapped.observation_storage import ObservationStorage
    from custom_components.ha_wrapped.rollup_storage import RollupStorage

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Story:
    """A generated story and the evidence for skipped insights."""

    cards: tuple[dict[str, Any], ...]
    skipped: dict[str, str]
    capabilities: tuple[str, ...]
    unavailable: dict[str, str]


def year_period(year: int, zone: tzinfo) -> Period:
    """Local calendar years become explicit UTC boundaries, including DST offsets."""
    return Period(
        datetime(year, 1, 1, tzinfo=zone).astimezone(UTC),
        datetime(year + 1, 1, 1, tzinfo=zone).astimezone(UTC),
        zone,
    )


async def generate(
    hass: HomeAssistant,
    scope: str,
    year: int,
    progress: Callable[[float], None],
    *,
    providers: Sequence[Provider] | None = None,
    insights: Sequence[Insight] = (
        *INSIGHTS,
        *DETAIL_INSIGHTS,
        *CATALOGUE_INSIGHTS,
        *HABIT_INSIGHTS,
        *HOUSEHOLD_INSIGHTS,
        *OBSERVATION_INSIGHTS,
        *TEMPERATURE_INSIGHTS,
        *PERSONAL_INSIGHTS,
    ),
    period: Period | None = None,
    excluded_users: frozenset[str] = frozenset(),
    excluded_entities: tuple[str, ...] = (),
    excluded_areas: frozenset[str] = frozenset(),
    user_id: str | None = None,
    personal_sources: PersonalSources | None = None,
    comparison_consent: frozenset[str] = frozenset(),
    rollup_storage: RollupStorage | None = None,
    observation_storage: ObservationStorage | None = None,
    indoor_temperatures: tuple[str, ...] = (),
    outdoor_temperatures: tuple[str, ...] = (),
    checkpoints: CheckpointSession | None = None,
) -> Story:
    """Compute only facts eligible for this scope and the sources actually available."""
    if scope == "user" and not user_id:
        return Story((), {"personal_insights": "A personal recap requires a valid user."}, (), {})
    ctx = PeriodContext(
        period or year_period(year, dt_util.get_default_time_zone()),
        Inputs(),
        "home" if scope == "home" else "user",
        user_id,
    )
    policy = await async_source_policy(
        hass,
        scope,
        user_id,
        excluded_users=excluded_users,
        excluded_entities=excluded_entities,
        excluded_areas=excluded_areas,
    )
    activity: Provider = (
        SavedActivityProvider(hass, policy, rollup_storage, checkpoints=checkpoints)
        if rollup_storage is not None
        else ActivityProvider(hass, policy, checkpoints=checkpoints)
    )
    presence: Provider = (
        SavedPersonalProvider(hass, policy, rollup_storage, "presence", checkpoints)
        if rollup_storage is not None
        else PresenceProvider(hass, policy, checkpoints)
    )
    phone: Provider = (
        SavedPersonalProvider(hass, policy, rollup_storage, "phone", checkpoints)
        if rollup_storage is not None
        else PhoneActivityProvider(hass, policy, checkpoints)
    )
    sources = (
        providers
        if providers is not None
        else (
            RegistryProvider(
                hass,
                policy,
                indoor_temperatures=indoor_temperatures,
                outdoor_temperatures=outdoor_temperatures,
            ),
            EnergyProvider(hass, policy),
            UserProvider(hass, policy),
            SystemProvider(hass),
            StatisticsProvider(hass, policy, checkpoints),
            activity,
            SavedHouseholdProvider(hass, policy, rollup_storage, checkpoints)
            if rollup_storage is not None
            else HouseholdPresenceProvider(hass, policy, checkpoints),
            ObservationProvider(hass, policy, observation_storage),
            UpdateProvider(hass, policy),
        )
        if scope == "home"
        else (
            activity,
            presence,
            StatisticsProvider(hass, policy, checkpoints),
            phone,
            PersonalInventoryProvider(
                hass, policy, personal_sources or PersonalSources(), checkpoints
            ),
            ManualShareProvider(hass, policy, comparison_consent, rollup_storage, checkpoints),
        )
    )
    if scope == "user":
        ctx.inputs.unavailable["S4.assist"] = (
            "Assist/intent events are not retained, and no supported per-user pipeline hook "
            "is available. Assist command counts are not collected."
        )
    for index, provider in enumerate(sources):
        try:
            await provider.collect(ctx)
        except (HomeAssistantError, SQLAlchemyError, TimeoutError):
            ctx.inputs.unavailable[provider.id] = "Source could not be read."
        progress(0.6 * (index + 1) / max(1, len(sources)))
    ctx.inputs.entity_names = _entity_names(hass, ctx.inputs)
    ctx.inputs.entity_groups = _entity_groups(hass, ctx.inputs)
    candidates: list[Candidate] = []
    skipped: dict[str, str] = {}
    for index, insight in enumerate(insights):
        if insight.scope not in {scope, "both"}:
            continue
        missing = insight.requires - ctx.inputs.capabilities
        if missing:
            skipped[insight.id] = "Missing capabilities: " + ", ".join(sorted(missing))
        else:
            found, reason = await _compute(insight, ctx)
            candidates.extend(found)
            if reason is not None:
                skipped[insight.id] = reason
        progress(0.6 + 0.3 * (index + 1) / max(1, len(insights)))
        # Insights compute synchronously; yield so a year of them is many short
        # loop steps rather than one long one (SPEC §9: no call over 50 ms).
        await asyncio.sleep(0)
    return Story(
        await async_worker(hass, assemble, ctx, candidates),
        skipped,
        tuple(sorted(ctx.inputs.capabilities)),
        ctx.inputs.unavailable,
    )


async def _compute(insight: Insight, ctx: PeriodContext) -> tuple[list[Candidate], str | None]:
    """Return one insight's candidates, or why it has none; one card can't cost the whole recap."""
    try:
        facts = await insight.compute(ctx)
    except Skip as skip:
        return [], skip.message
    except (PermissionDeniedError, WorkCancelledError):
        raise
    except Exception as err:  # noqa: BLE001 -- unexpected data in one source; log no payload
        _LOGGER.warning("Insight %s failed (%s)", insight.id, type(err).__name__)
        return [], "This insight could not be worked out."
    if not facts:
        return [], SKIP_REASONS["insufficient_data"]
    return [Candidate(insight, fact) for fact in facts], None


def _entity_names(hass: HomeAssistant, inputs: Inputs) -> dict[str, str]:
    """Name only entities the providers already admitted; saved roll-ups store bare IDs."""
    wanted = set(inputs.activity) | {
        entity_id for counts in inputs.events.values() for entity_id in counts
    }
    registry = er.async_get(hass)
    names: dict[str, str] = {}
    for entity_id in wanted:
        if (state := hass.states.get(entity_id)) is not None and state.name != entity_id:
            names[entity_id] = state.name
        elif (entry := registry.async_get(entity_id)) and (entry.name or entry.original_name):
            names[entity_id] = str(entry.name or entry.original_name)
    return names


def _same_name(name: str) -> str:
    """Living Room TV, living_room_tv_2 and "Living Room TV 2" are one name."""
    words = name.casefold().replace("_", " ").split()
    while words and words[-1].isdigit():
        words.pop()
    return " ".join(words)


def _entity_groups(hass: HomeAssistant, inputs: Inputs) -> dict[str, tuple[str, str | None]]:
    """Group admitted entities by device, then by area and name, for rankings."""
    entities, devices = er.async_get(hass), dr.async_get(hass)
    groups: dict[str, tuple[str, str | None]] = {}
    for entity_id in inputs.activity:
        entry = entities.async_get(entity_id)
        device = devices.async_get(entry.device_id) if entry and entry.device_id else None
        if device is not None:
            groups[entity_id] = (f"device:{device.id}", device.name_by_user or device.name)
            continue
        area = (entry.area_id if entry else None) or ""
        name = inputs.entity_names.get(entity_id) or entity_id.partition(".")[2]
        groups[entity_id] = (f"name:{area}:{_same_name(name)}", None)
    return groups
