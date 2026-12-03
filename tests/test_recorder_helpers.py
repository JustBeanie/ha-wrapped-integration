"""Bounded helper adapters preserve Core behavior, including platform-only statistics."""

from __future__ import annotations

from datetime import timedelta
from functools import partial
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.components.logbook import processor as native_logbook
from homeassistant.components.logbook.processor import EventProcessor
from homeassistant.components.recorder import Recorder, history, statistics
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import DATA_RECORDER
from homeassistant.setup import async_setup_component
import pytest

from custom_components.ha_wrapped.providers import recorder_helpers
from custom_components.ha_wrapped.providers.query_budget import RecorderReadTimeoutError
from custom_components.ha_wrapped.work import async_recorder
from tests.test_activity import START, seed
from tests.test_query_budgets import expensive_query
from tools.fixtures.generate import seed_database


async def test_statistics_helper_matches_core_and_keeps_platform_discovery(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await async_recorder(hass, partial(seed_database, recorder_mock.engine, days=2))
    platform_data = {
        "mean_type": 0,
        "has_sum": True,
        "name": "Platform-only source",
        "source": "budget_fixture",
        "unit_class": "energy",
        "unit_of_measurement": "kWh",
    }
    platform = SimpleNamespace(
        list_statistic_ids=lambda *_args, **_kwargs: {
            "budget_fixture:energy": platform_data,
            "sensor.grid": platform_data,
        }
    )
    platforms = hass.data[DATA_RECORDER].recorder_platforms
    with patch.dict(platforms, {"budget_fixture": platform}):
        expected = await async_recorder(hass, statistics.list_statistic_ids, hass)
        actual = await async_recorder(hass, recorder_helpers.list_statistic_ids, hass)
    assert actual == expected
    assert any(item["statistic_id"] == "budget_fixture:energy" for item in actual)
    assert next(item for item in actual if item["statistic_id"] == "sensor.grid")["source"] != (
        "budget_fixture"
    )
    arguments = (
        hass,
        START,
        START + timedelta(days=2),
        {"sensor.grid", "sensor.temperature"},
        "hour",
        {"energy": "kWh", "temperature": "°C"},
        {"sum", "mean", "min", "max"},
    )
    expected_rows = await async_recorder(hass, statistics.statistics_during_period, *arguments)
    actual_rows = await async_recorder(hass, recorder_helpers.statistics_during_period, *arguments)
    assert actual_rows == expected_rows
    assert actual_rows["sensor.grid"]


async def test_history_and_logbook_helpers_match_core(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    arguments = (
        hass,
        START - timedelta(microseconds=1),
        START + timedelta(hours=8),
        ["light.kitchen"],
    )
    flags = {
        "include_start_time_state": True,
        "significant_changes_only": False,
        "minimal_response": False,
        "no_attributes": True,
    }
    expected = await async_recorder(
        hass, partial(history.get_significant_states, *arguments, **flags)
    )
    actual = await async_recorder(
        hass, partial(recorder_helpers.get_significant_states, *arguments, **flags)
    )
    assert {key: [state.as_dict() for state in values] for key, values in actual.items()} == {
        key: [state.as_dict() for state in values] for key, values in expected.items()
    }
    assert actual["light.kitchen"]
    assert await async_setup_component(hass, "logbook", {})
    await hass.async_block_till_done()
    processor = EventProcessor(hass, ("automation_triggered", "script_started"), timestamp=True)
    left, right = arguments[1:3]
    expected_events = await async_recorder(hass, processor.get_events, left, right)
    actual_events = await async_recorder(hass, recorder_helpers.logbook_events, hass, left, right)
    assert actual_events == expected_events
    assert actual_events


@pytest.mark.parametrize("helper", ["statistics", "history", "logbook"])
async def test_native_helper_uses_a_bounded_session(hass: HomeAssistant, helper: str) -> None:
    def slow_query(_hass, session, *_args, **_kwargs):
        session.scalar(expensive_query())

    with patch("custom_components.ha_wrapped.providers.query_budget.SQL_SECONDS", 0.03):
        if helper == "statistics":
            with (
                patch.object(statistics, "_statistics_during_period_with_session", slow_query),
                pytest.raises(RecorderReadTimeoutError, match="execution budget"),
            ):
                await async_recorder(
                    hass,
                    recorder_helpers.statistics_during_period,
                    hass,
                    START,
                    START + timedelta(days=1),
                    {"sensor.grid"},
                    "hour",
                    {},
                    {"sum"},
                )
        elif helper == "history":
            with (
                patch.object(history, "get_significant_states_with_session", slow_query),
                pytest.raises(RecorderReadTimeoutError, match="execution budget"),
            ):
                await async_recorder(
                    hass,
                    partial(
                        recorder_helpers.get_significant_states,
                        hass,
                        START,
                        START + timedelta(days=1),
                        ["light.kitchen"],
                        include_start_time_state=True,
                        significant_changes_only=False,
                        minimal_response=False,
                        no_attributes=True,
                    ),
                )
        else:

            def slow_logbook(session, *_args, **_kwargs):
                session.scalar(expensive_query())

            assert await async_setup_component(hass, "logbook", {})
            await hass.async_block_till_done()
            with (
                patch.object(native_logbook, "execute_stmt_lambda_element", slow_logbook),
                pytest.raises(RecorderReadTimeoutError, match="execution budget"),
            ):
                await async_recorder(
                    hass, recorder_helpers.logbook_events, hass, START, START + timedelta(days=1)
                )
