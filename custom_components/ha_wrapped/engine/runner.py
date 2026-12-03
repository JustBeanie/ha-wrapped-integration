"""Collect available sources and generate a reproducible Home story."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from sqlalchemy.exc import SQLAlchemyError

from custom_components.ha_wrapped.insights.activity import DETAIL_INSIGHTS
from custom_components.ha_wrapped.insights.home import INSIGHTS
from custom_components.ha_wrapped.providers.access import async_source_policy
from custom_components.ha_wrapped.providers.activity import ActivityProvider
from custom_components.ha_wrapped.providers.home import (
    EnergyProvider,
    RegistryProvider,
    SystemProvider,
    UserProvider,
)
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider

from .story import Candidate, assemble
from .types import Inputs, Insight, Period, PeriodContext, Provider


@dataclass(frozen=True, slots=True)
class Story:
    """A generated story and the evidence for skipped insights."""

    cards: tuple[dict[str, Any], ...]
    skipped: dict[str, str]
    capabilities: tuple[str, ...]
    unavailable: dict[str, str]


def year_period(year: int, timezone: str) -> Period:
    """Local calendar years become explicit UTC boundaries, including DST offsets."""
    zone = ZoneInfo(timezone)
    return Period(
        datetime(year, 1, 1, tzinfo=zone).astimezone(UTC),
        datetime(year + 1, 1, 1, tzinfo=zone).astimezone(UTC),
        timezone,
    )


async def generate(
    hass: HomeAssistant,
    scope: str,
    year: int,
    progress: Callable[[float], None],
    *,
    providers: Sequence[Provider] | None = None,
    insights: Sequence[Insight] = (*INSIGHTS, *DETAIL_INSIGHTS),
    period: Period | None = None,
    excluded_users: frozenset[str] = frozenset(),
    excluded_entities: tuple[str, ...] = (),
    excluded_areas: frozenset[str] = frozenset(),
) -> Story:
    """Compute only facts eligible for this scope and the sources actually available."""
    # M4 adds personal providers. Household data must never enter a personal recap.
    if scope != "home":
        return Story((), {"personal_insights": "Personal insights arrive with M4."}, (), {})
    ctx = PeriodContext(period or year_period(year, hass.config.time_zone), Inputs())
    policy = await async_source_policy(
        hass,
        scope,
        None,
        excluded_users=excluded_users,
        excluded_entities=excluded_entities,
        excluded_areas=excluded_areas,
    )
    sources = (
        providers
        if providers is not None
        else (
            RegistryProvider(hass, policy),
            EnergyProvider(hass, policy),
            UserProvider(hass, policy),
            SystemProvider(hass),
            StatisticsProvider(hass, policy),
            ActivityProvider(hass, policy),
        )
    )
    for index, provider in enumerate(sources):
        try:
            await provider.collect(ctx)
        except (HomeAssistantError, SQLAlchemyError, TimeoutError):
            ctx.inputs.unavailable[provider.id] = "Source could not be read."
        progress(0.6 * (index + 1) / max(1, len(sources)))
    candidates: list[Candidate] = []
    skipped: dict[str, str] = {}
    for index, insight in enumerate(insights):
        if insight.scope not in {"home", "both"}:
            continue
        missing = insight.requires - ctx.inputs.capabilities
        if missing:
            skipped[insight.id] = "Missing capabilities: " + ", ".join(sorted(missing))
        elif facts := await insight.compute(ctx):
            candidates.extend(Candidate(insight, fact) for fact in facts)
        else:
            skipped[insight.id] = "Insufficient matching data or coverage for this period."
        progress(0.6 + 0.3 * (index + 1) / max(1, len(insights)))
    return Story(
        await hass.async_add_executor_job(assemble, ctx, candidates),
        skipped,
        tuple(sorted(ctx.inputs.capabilities)),
        ctx.inputs.unavailable,
    )
