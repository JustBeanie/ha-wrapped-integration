"""Cumulative cleaning area requires a vacuum device and a real statistics baseline."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import Statistics, StatisticsMeta
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ha_wrapped.insights.catalogue import vacuum_area
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.statistics import StatisticsProvider

from .test_activity import START, activity_context


async def test_cleaning_area_uses_cumulative_deltas_and_ha_area_conversion(
    hass: HomeAssistant, recorder_mock: Recorder, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("fixture", "vacuum")}
    )
    registry = er.async_get(hass)
    vacuum = registry.async_get_or_create(
        "vacuum",
        "fixture",
        "robot",
        suggested_object_id="robot",
        config_entry=config_entry,
        device_id=device.id,
    )
    total = registry.async_get_or_create(
        "sensor",
        "fixture",
        "cleaning_total",
        suggested_object_id="cleaning_total",
        config_entry=config_entry,
        device_id=device.id,
    )

    def insert() -> None:
        assert recorder_mock.engine is not None
        with recorder_mock.engine.begin() as conn:
            for metadata_id, (sid, cumulative) in enumerate(
                (
                    (total.entity_id, True),
                    ("sensor.last_clean_area", False),
                    ("sensor.garden_area", True),
                ),
                9800,
            ):
                data = {
                    "id": metadata_id,
                    "statistic_id": sid,
                    "source": "recorder",
                    "unit_of_measurement": "ft²",
                    "has_sum": cumulative,
                    "has_mean": not cumulative,
                }
                if "mean_type" in StatisticsMeta.__table__.columns:
                    data["mean_type"] = int(not cumulative)
                conn.execute(StatisticsMeta.__table__.insert(), data)
                conn.execute(
                    Statistics.__table__.insert(),
                    [
                        {
                            "metadata_id": metadata_id,
                            "start_ts": (START + timedelta(hours=hour)).timestamp(),
                            "sum": 1000 + 100 * hour if cumulative else None,
                            "mean": 999 if not cumulative else None,
                        }
                        for hour in (-1, 0, 1)
                    ],
                )

    await recorder_mock.async_add_executor_job(insert)
    ctx = activity_context()
    await StatisticsProvider(hass).collect(ctx)
    assert set(ctx.inputs.statistics) == {total.entity_id}
    fact = vacuum_area(ctx)[0]
    assert fact.value == pytest.approx(18.580608)  # 200 ft², not the absolute 1,100 ft² reading.
    assert fact.unit == "m²"
    assert fact.subject == total.entity_id
    excluded = activity_context()
    await StatisticsProvider(hass, SourcePolicy(patterns=(vacuum.entity_id,))).collect(excluded)
    assert not vacuum_area(excluded)
    blocked = activity_context()
    await StatisticsProvider(hass, SourcePolicy(blocked_devices=frozenset({device.id}))).collect(
        blocked
    )
    assert not vacuum_area(blocked)
