"""HA's native reductions on leased, bounded read sessions.

The session-taking helpers and metadata formatting are compatibility-tested on the
minimum and newer HA releases. No recorder factory or engine is monkey-patched.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from homeassistant.components.recorder import (
    get_instance,
    history as native_history,
    statistics as native_statistics,
)
from homeassistant.components.recorder.const import INTEGRATION_PLATFORM_LIST_STATISTIC_IDS
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers.recorder import DATA_RECORDER

from custom_components.ha_wrapped.work import work_checkpoint

from .query_budget import read_session

StatisticType = Literal["change", "last_reset", "max", "mean", "min", "state", "sum"]


def list_statistic_ids(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Retain native display units, stored metadata priority and platform-only source discovery."""
    instance = get_instance(hass)
    with read_session(hass) as session:
        metadata = native_statistics.get_metadata_with_session(instance, session)
        result = native_statistics._statistic_by_id_from_metadata(hass, metadata)  # noqa: SLF001
    for platform in hass.data[DATA_RECORDER].recorder_platforms.values():
        work_checkpoint()
        if not (discover := getattr(platform, INTEGRATION_PLATFORM_LIST_STATISTIC_IDS, None)):
            continue
        for key, item in discover(hass, statistic_ids=None, statistic_type=None).items():
            if key not in result:
                result[key] = {
                    "display_unit_of_measurement": item["unit_of_measurement"],
                    "mean_type": item["mean_type"],
                    "has_sum": item["has_sum"],
                    "name": item["name"],
                    "source": item["source"],
                    "unit_class": item["unit_class"],
                    "unit_of_measurement": item["unit_of_measurement"],
                }
    return native_statistics._flatten_list_statistic_ids_metadata_result(result)  # noqa: SLF001


def statistics_during_period(  # noqa: PLR0917 -- mirrors the native statistics helper
    hass: HomeAssistant,
    start: datetime,
    end: datetime,
    ids: set[str],
    period: Literal["hour"],
    units: dict[str, str],
    types: set[StatisticType],
) -> dict[str, list[native_statistics.StatisticsRow]]:
    """Keep HA's counter/reset, metadata and unit-conversion behavior unchanged."""
    with read_session(hass) as session:
        return native_statistics._statistics_during_period_with_session(  # noqa: SLF001
            hass, session, start, end, ids, period, units, types
        )


def get_significant_states(
    hass: HomeAssistant,
    start: datetime,
    end: datetime,
    ids: list[str],
    *,
    include_start_time_state: bool,
    significant_changes_only: bool,
    minimal_response: bool,
    no_attributes: bool,
) -> dict[str, list[State | dict[str, Any]]]:
    """Use the native history helper with the same boundary and redaction flags."""
    with read_session(hass) as session:
        return native_history.get_significant_states_with_session(
            hass,
            session,
            start,
            end,
            ids,
            include_start_time_state=include_start_time_state,
            significant_changes_only=significant_changes_only,
            minimal_response=minimal_response,
            no_attributes=no_attributes,
        )


def logbook_events(hass: HomeAssistant, start: datetime, end: datetime) -> list[dict[str, Any]]:
    """Use HA's query, configured filters and humanifier for the existing unfiltered fallback."""
    from homeassistant.components.logbook import processor as native  # noqa: PLC0415

    processor = native.EventProcessor(
        hass, ("automation_triggered", "script_started"), timestamp=True
    )
    instance = get_instance(hass)
    with read_session(hass) as session:
        event_ids = tuple(
            native.extract_event_type_ids(
                instance.event_type_manager.get_many(processor.event_types, session)
            )
        )
        statement = native.statement_for_request(
            start, end, event_ids, None, None, None, processor.filters, None
        )
        return processor.humanify(
            native.execute_stmt_lambda_element(session, statement, orm_rows=False)
        )
