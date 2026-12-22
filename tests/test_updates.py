"""Home firsts and installed updates: placeholders, exclusions, skips and the purge window."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import partial
import json
from unittest.mock import patch
from zoneinfo import ZoneInfo

from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.db_schema import StateAttributes, States, StatesMeta
from homeassistant.components.recorder.util import session_scope
from homeassistant.core import HomeAssistant
import pytest
from sqlalchemy.engine import Engine

from custom_components.ha_wrapped.engine import redact
from custom_components.ha_wrapped.engine.types import (
    Capability,
    Coverage,
    Inputs,
    Period,
    PeriodContext,
)
from custom_components.ha_wrapped.insights.catalogue import (
    CATALOGUE_INSIGHTS,
    home_firsts,
    updates_installed,
)
from custom_components.ha_wrapped.permissions import PermissionDeniedError
from custom_components.ha_wrapped.providers.access import SourcePolicy
from custom_components.ha_wrapped.providers.updates import UpdateProvider

START = datetime(2025, 1, 1, tzinfo=UTC)
YEAR = Period(START, datetime(2026, 1, 1, tzinfo=UTC))


def year_context() -> PeriodContext:
    return PeriodContext(YEAR, Inputs())


def test_firsts_ignore_placeholders_other_years_and_report_local_dates() -> None:
    ctx = PeriodContext(Period(YEAR.start, YEAR.end, ZoneInfo("Pacific/Auckland")), Inputs())
    placeholder = datetime(1970, 1, 1, tzinfo=UTC)
    ctx.inputs.devices = (
        placeholder,
        datetime(2024, 6, 1, tzinfo=UTC),
        datetime(2025, 3, 9, tzinfo=UTC),
        datetime(2025, 2, 3, 20, tzinfo=UTC),  # 4 February in Auckland.
    )
    ctx.inputs.integrations = (placeholder, datetime(2026, 1, 2, tzinfo=UTC))
    ctx.inputs.areas = (datetime(2025, 7, 1, tzinfo=UTC),)
    [fact] = home_firsts(ctx)
    assert fact.value == 3
    assert fact.unit == "added"
    assert fact.label == "Your home's firsts"  # Also months and custom periods, not "this year".
    assert fact.sources == ("S5",)
    assert fact.details["ranking"] == [
        {
            "label": "Devices: first added February 4",
            "value": 2,
            "kind": "devices",
            "date": "2025-02-04",
        },
        {"label": "Areas: first created July 1", "value": 1, "kind": "areas", "date": "2025-07-01"},
    ]
    assert fact.coverage.start == datetime(2025, 2, 3, 20, tzinfo=UTC)
    card = next(item for item in CATALOGUE_INSIGHTS if item.id == "home_firsts").render(fact)
    assert card["visual"] == "ranked_list"
    assert card["share"]["rows"] == [row["label"] for row in fact.details["ranking"]]


def test_firsts_skip_without_any_dated_first() -> None:
    ctx = year_context()
    assert home_firsts(ctx) == []
    ctx.inputs.devices = (datetime(1970, 1, 1, tzinfo=UTC), datetime(2024, 1, 1, tzinfo=UTC))
    assert home_firsts(ctx) == []


def test_updates_card_ranks_entities_and_skips_without_history() -> None:
    ctx = year_context()
    assert updates_installed(ctx) == []
    ctx.inputs.updates_installed = {"update.core": 2}
    assert updates_installed(ctx) == []  # No retained window: nothing can be claimed.
    ctx.inputs.updates_coverage = Coverage(START, YEAR.end, None, "Retained")
    ctx.inputs.updates_installed = {"update.core": 2, "update.zigbee": 3, "update.idle": 0}
    [fact] = updates_installed(ctx)
    assert fact.value == 5
    assert [row["subject"] for row in fact.details["ranking"]] == ["update.zigbee", "update.core"]
    card = next(item for item in CATALOGUE_INSIGHTS if item.id == "updates_installed").render(fact)
    assert card["share"] == {"headline": "Updates installed", "rows": ["Update 1", "Update 2"]}
    assert redact.headline(fact, "system") == "Updates installed"


def seed_updates(engine: Engine) -> None:
    """One install, one skip, one install through unavailable, and an excluded install."""
    with engine.begin() as conn:
        attrs: dict[tuple[str, str | None], int] = {}

        def attributes(version: str | None, skipped: str | None = None) -> int:
            key = (str(version), skipped)
            if key not in attrs:
                attrs[key] = 9100 + len(attrs)
                conn.execute(
                    StateAttributes.__table__.insert(),
                    {
                        "attributes_id": attrs[key],
                        "shared_attrs": json.dumps(
                            {"installed_version": version, "skipped_version": skipped}
                        ),
                    },
                )
            return attrs[key]

        timelines = {
            "update.core": [
                ("off", "1.0", None),
                ("on", "1.0", None),
                ("off", "1.1", None),  # Installed.
                ("on", "1.1", None),
                ("off", "1.1", "1.2"),  # Skipped: the installed version did not change.
            ],
            "update.zigbee": [
                ("on", "2.0", None),
                ("unavailable", None, None),
                ("off", "2.1", None),  # Not proven: no direct on→off transition.
                ("on", "2.1", None),
                ("off", "", None),  # An empty version proves nothing.
            ],
            "update.private": [("on", "3.0", None), ("off", "3.1", None)],
            "light.kitchen": [("on", "1.0", None), ("off", "2.0", None)],
        }
        row_id = 9100
        for metadata_id, (entity_id, timeline) in enumerate(timelines.items(), 9100):
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": metadata_id, "entity_id": entity_id}
            )
            previous = None
            for hour, (state, version, skipped) in enumerate(timeline):
                conn.execute(
                    States.__table__.insert(),
                    {
                        "state_id": row_id,
                        "metadata_id": metadata_id,
                        "state": state,
                        "old_state_id": previous,
                        "attributes_id": attributes(version, skipped),
                        "last_updated_ts": START.timestamp() + hour * 3600,
                    },
                )
                previous, row_id = row_id, row_id + 1


async def seed(recorder: Recorder, hass: HomeAssistant) -> None:
    assert recorder.engine is not None
    await recorder.async_add_executor_job(partial(seed_updates, recorder.engine))

    def load() -> None:
        with session_scope(hass=hass, read_only=True) as session:
            recorder.states_manager.load_from_db(session)

    await recorder.async_add_executor_job(load)


async def test_provider_counts_only_changed_installed_versions(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    # Short windows split the seeded day so transitions on a window edge count once.
    ctx = PeriodContext(Period(START, START + timedelta(hours=6)), Inputs())
    with patch("custom_components.ha_wrapped.providers.updates.WINDOW", timedelta(hours=2)):
        await UpdateProvider(hass, SourcePolicy(blocked=frozenset({"update.private"}))).collect(ctx)
    assert ctx.inputs.updates_installed == {"update.core": 1}
    assert Capability.UPDATES in ctx.inputs.capabilities
    assert ctx.inputs.updates_coverage is not None
    assert ctx.inputs.updates_coverage.start == START
    everyone = year_context()
    await UpdateProvider(hass).collect(everyone)
    assert everyone.inputs.updates_installed == {"update.core": 1, "update.private": 1}


async def test_provider_skips_outside_the_purge_window(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    await seed(recorder_mock, hass)
    ctx = PeriodContext(Period(datetime(2024, 1, 1, tzinfo=UTC), START), Inputs())
    await UpdateProvider(hass).collect(ctx)
    assert "purge window" in ctx.inputs.unavailable["S9"]
    assert Capability.UPDATES not in ctx.inputs.capabilities
    assert updates_installed(ctx) == []


async def test_provider_without_update_history_or_supported_schema(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    ctx = year_context()
    await UpdateProvider(hass).collect(ctx)
    assert "purge window" in ctx.inputs.unavailable["S9"]  # Nothing retained at all.
    await seed(recorder_mock, hass)
    with patch.object(recorder_mock, "schema_version", 999):
        gated = year_context()
        await UpdateProvider(hass).collect(gated)
    assert "schema" in gated.inputs.unavailable["S9"]
    with patch(
        "custom_components.ha_wrapped.providers.updates.UpdateProvider._sql_installs",
        return_value=[],
    ):
        empty = year_context()
        await UpdateProvider(hass).collect(empty)
    assert empty.inputs.updates_installed == {}
    assert updates_installed(empty) == []


async def test_provider_without_update_entities(
    hass: HomeAssistant, recorder_mock: Recorder
) -> None:
    def seed_light(engine: Engine) -> None:
        with engine.begin() as conn:
            conn.execute(
                StatesMeta.__table__.insert(), {"metadata_id": 9200, "entity_id": "light.x"}
            )
            conn.execute(
                States.__table__.insert(),
                {"state_id": 9200, "metadata_id": 9200, "state": "on", "last_updated_ts": 1.7e9},
            )

    assert recorder_mock.engine is not None
    await recorder_mock.async_add_executor_job(partial(seed_light, recorder_mock.engine))
    provider = UpdateProvider(hass)
    assert await recorder_mock.async_add_executor_job(provider._sql_installs, START, YEAR.end) == []


async def test_provider_is_home_only(hass: HomeAssistant) -> None:
    with pytest.raises(PermissionDeniedError):
        await UpdateProvider(hass).collect(PeriodContext(YEAR, Inputs(), "user", "01" * 16))
