"""AI narration: redacted fact sheet, ai_task call, number and placeholder guardrails (SPEC §7)."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from unittest.mock import patch

from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.ha_wrapped import narration
from custom_components.ha_wrapped.const import (
    CONF_AI_INCLUDE_NAMES,
    CONF_AI_TASK_ENTITY,
    CONF_AI_TONE,
    DOMAIN,
    ISSUE_AI_ENTITY_MISSING,
)
from custom_components.ha_wrapped.engine.runner import Story

AI_ENTITY = "ai_task.helper"
PERIOD = {"start": "2025-01-01T00:00:00+00:00", "end": "2026-01-01T00:00:00+00:00"}


def _fact(insight_id: str, value: float, unit: str, label: str, **details: Any) -> dict[str, Any]:
    return {
        "insight_id": insight_id,
        "value": value,
        "unit": unit,
        "subject": None,
        "label": label,
        "coverage": {"fraction": 0.5},
        "details": details,
    }


def cards() -> tuple[dict[str, Any], ...]:
    """Return an intro, three insight cards and an outro.

    The cards cover a named ranking, a fixed label and an entity-id label.
    """
    ranking = [
        {"label": "Workshop Heater", "value": 812, "subject": "switch.heater"},
        {"label": "Josh's Office", "value": 300},
    ]
    return (
        {"id": "intro", "visual": "intro", "headline": "Your Home Wrapped", "period": PERIOD},
        {
            "id": "top",
            "insight_id": "top_consumer",
            "category": "energy",
            "headline": "Your biggest energy users",
            "subline": "812 kWh",
            "fact": _fact("top_consumer", 812.0, "kWh", "Workshop Heater", ranking=ranking),
            "share": {
                "headline": "Your top recorded energy consumer",
                "rows": ["Switch 1", "Device 1"],
            },
        },
        {
            "id": "humid",
            "insight_id": "humidity_range",
            "category": "comfort",
            "headline": "Recorded humidity range",
            "subline": "61.00 %",
            "fact": _fact("humidity_range", 60.997991, "%", "Recorded humidity range"),
            "share": {"headline": "Recorded humidity range", "rows": []},
        },
        {
            "id": "solar",
            "insight_id": "energy_totals",
            "category": "energy",
            "headline": "sensor.solar",
            "subline": "672.00 kWh",
            "fact": _fact("energy_totals", 672.0, "kWh", "sensor.solar", group="meter"),
            "share": {"headline": "A meter's recorded energy", "rows": []},
        },
        {"id": "summary", "visual": "summary_grid", "card_ids": ["top", "humid", "solar"]},
        {"id": "outro", "visual": "outro", "headline": "That's your Home Wrapped"},
    )


GOOD = {
    "c1_headline": "<Switch 1> led the year",
    "c1_subline": "812 kWh, well ahead of <Device 1> at 300",
    "c2_headline": "Humidity swung by 61 %",
    "c2_subline": "Measured over 50 % of 2025",
    "c3_headline": "<Subject> logged 672 kWh",
    "c3_subline": "Every hour of it recorded",
    "intro": "Here is how your home spent 2025.",
    "outro": "See you next year.",
    "order": "c3, c1, c9, c3",
}


def test_redacted_sheet_names_nothing() -> None:
    request = narration.build_request(cards(), "home", "friendly", include_names=False)
    assert request is not None
    text = request.instructions
    for private in ("Workshop", "Josh", "sensor.solar", "switch.heater", "Your biggest"):
        assert private not in text
    for shown in ("<Switch 1>", "<Device 1>", "<Subject>", "Recorded humidity range", "2025-01-01"):
        assert shown in text
    assert set(request.structure) == {
        *(f"c{index}_{part}" for index in (1, 2, 3) for part in ("headline", "subline")),
        "intro",
        "outro",
        "order",
    }
    assert all(field["selector"] == {"text": {}} for field in request.structure.values())
    preview = request.preview(AI_ENTITY)
    assert preview["entity_id"] == AI_ENTITY
    assert preview["task_name"] == narration.TASK_NAME
    # The fact sheet embedded in the prompt is valid JSON.
    sheet = json.loads(text.split("Facts (JSON):\n", 1)[1])
    assert [card["ref"] for card in sheet["cards"]] == ["c1", "c2", "c3"]
    assert sheet["cards"][1]["value"] == 61.0


def test_names_opt_in_still_hides_entity_ids() -> None:
    request = narration.build_request(cards(), "user", "playful", include_names=True)
    assert request is not None
    assert "Workshop Heater" in request.instructions
    assert "Josh's Office" in request.instructions
    assert "Your biggest energy users" in request.instructions
    assert "one person" in request.instructions
    assert "sensor.solar" not in request.instructions
    assert "<Subject>" in request.instructions


def test_nothing_to_narrate() -> None:
    assert narration.build_request(cards()[:1], "home", "friendly", include_names=False) is None


def test_good_answer_is_attached_with_names_restored() -> None:
    request = narration.build_request(cards(), "home", "friendly", include_names=False)
    assert request is not None
    updated, result = narration.apply(request, cards(), GOOD)
    by_id = {card["id"]: card for card in updated}
    assert by_id["top"]["ai"] == {
        "headline": "Workshop Heater led the year",
        "subline": "812 kWh, well ahead of Josh's Office at 300",
    }
    assert by_id["solar"]["ai"]["headline"] == "sensor.solar logged 672 kWh"
    assert by_id["intro"]["ai"] == {"subline": "Here is how your home spent 2025."}
    assert by_id["outro"]["ai"] == {"subline": "See you next year."}
    assert "ai" not in by_id["summary"]
    # Plain copy is untouched beside the AI copy.
    assert by_id["top"]["headline"] == "Your biggest energy users"
    assert result == {"status": "ok", "order": ["solar", "top", "humid"], "fallback": []}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("c1_subline", "999 kWh, a record"),
        ("c1_headline", "<Light 9> led the year"),
        ("c1_headline", "x" * 81),
        ("c1_subline", ""),
        ("c1_subline", 812),
    ],
)
def test_bad_card_falls_back_alone(field: str, value: Any) -> None:
    request = narration.build_request(cards(), "home", "friendly", include_names=False)
    assert request is not None
    updated, result = narration.apply(request, cards(), {**GOOD, field: value})
    by_id = {card["id"]: card for card in updated}
    assert "ai" not in by_id["top"]
    assert "ai" in by_id["humid"]
    assert result["status"] == "partial"
    assert result["fallback"] == ["top"]


def test_intro_with_placeholder_or_new_number_is_dropped() -> None:
    request = narration.build_request(cards(), "home", "friendly", include_names=False)
    assert request is not None
    answer = {**GOOD, "intro": "<Switch 1> ruled 2025", "outro": "Only 3 days to go", "order": 7}
    updated, result = narration.apply(request, cards(), answer)
    by_id = {card["id"]: card for card in updated}
    assert "ai" not in by_id["intro"]
    # 3 is the card count, which the facts state.
    assert by_id["outro"]["ai"] == {"subline": "Only 3 days to go"}
    assert result["order"] == ["top", "humid", "solar"]


def test_unusable_answer_keeps_every_card_plain() -> None:
    request = narration.build_request(cards(), "home", "friendly", include_names=False)
    assert request is not None
    updated, result = narration.apply(request, cards(), "not a dict")
    assert updated == cards()
    assert result["status"] == "fallback"


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1,234.50", "1234.5"), ("1234.5", "1234.5"), ("2,5", "2.5"), ("07", "7"), ("1.2.3", None)],
)
def test_canonical_numbers(text: str, expected: str | None) -> None:
    assert narration.canonical(text) == expected


def _register(hass: HomeAssistant, answer: Any, calls: list[dict[str, Any]]) -> None:
    async def _handle(call: ServiceCall) -> dict[str, Any]:
        calls.append(dict(call.data))
        if isinstance(answer, Exception):
            raise answer
        if answer == "slow":
            await asyncio.sleep(1)
        return {"conversation_id": "x", "data": answer}

    hass.services.async_register(
        "ai_task", "generate_data", _handle, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set(AI_ENTITY, "unknown")


async def _narrate(hass: HomeAssistant) -> tuple[tuple[dict[str, Any], ...], dict[str, Any] | None]:
    return await narration.async_narrate(
        hass, cards(), scope="home", entity_id=AI_ENTITY, tone="plain", include_names=False
    )


async def test_narrate_calls_ai_task(hass: HomeAssistant) -> None:
    calls: list[dict[str, Any]] = []
    _register(hass, GOOD, calls)
    updated, record = await _narrate(hass)
    assert record is not None
    assert record["status"] == "ok"
    assert record["entity_id"] == AI_ENTITY
    assert record["tone"] == "plain"
    assert calls[0]["entity_id"] == AI_ENTITY
    assert calls[0]["task_name"] == narration.TASK_NAME
    assert "Workshop" not in calls[0]["instructions"]
    assert "matter-of-fact" in calls[0]["instructions"]
    narrated = {card["id"] for card in updated if "ai" in card}
    assert narrated == {"intro", "outro", "top", "humid", "solar"}


@pytest.mark.parametrize(
    ("answer", "status"),
    [(HomeAssistantError("provider echoed Workshop Heater"), "error"), ("slow", "timeout")],
)
async def test_failures_keep_plain_copy(
    hass: HomeAssistant, answer: Any, status: str, caplog: pytest.LogCaptureFixture
) -> None:
    _register(hass, answer, [])
    with patch.object(narration, "NARRATION_TIMEOUT", 0.01):
        updated, record = await _narrate(hass)
    assert updated == cards()
    assert record is not None
    assert record["status"] == status
    assert "Workshop" not in caplog.text


async def test_missing_entity_or_service_is_unavailable(
    hass: HomeAssistant, issue_registry: ir.IssueRegistry
) -> None:
    updated, record = await _narrate(hass)
    assert updated == cards()
    assert record is not None
    assert record["status"] == "unavailable"
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_AI_ENTITY_MISSING) is not None

    hass.states.async_set(AI_ENTITY, "unknown")
    updated, record = await _narrate(hass)
    assert record is not None
    assert record["status"] == "unavailable"
    narration.async_check_entity(hass, AI_ENTITY)
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_AI_ENTITY_MISSING) is None


async def test_no_insights_sends_nothing(hass: HomeAssistant) -> None:
    calls: list[dict[str, Any]] = []
    _register(hass, GOOD, calls)
    result = await narration.async_narrate(
        hass, cards()[:1], scope="home", entity_id=AI_ENTITY, tone="plain", include_names=False
    )
    assert result == (cards()[:1], None)
    assert calls == []


@pytest.fixture
def options(options: dict[str, Any]) -> dict[str, Any]:
    """Turn narration on for the end-to-end tests below."""
    return {
        **options,
        CONF_AI_TASK_ENTITY: AI_ENTITY,
        CONF_AI_TONE: "friendly",
        CONF_AI_INCLUDE_NAMES: False,
    }


async def _call(client: Any, **msg: Any) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()  # type: ignore[no-any-return]


async def test_recap_stores_both_versions_and_previews_the_payload(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, config_entry: MockConfigEntry
) -> None:
    calls: list[dict[str, Any]] = []
    _register(hass, GOOD, calls)
    story = Story(cards(), {}, (), {})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    before = await _call(client, type="ha_wrapped/narration/preview", scope="home", year=2025)
    assert before["result"] == {"enabled": True, "preview": None}

    with patch("custom_components.ha_wrapped.engine.runner.generate", return_value=story):
        await _call(client, type="ha_wrapped/generate", scope="home", year=2025)
        await hass.async_block_till_done(wait_background_tasks=True)
    recap = (await _call(client, type="ha_wrapped/recap/get", scope="home", year=2025))["result"][
        "recap"
    ]
    assert recap["narration"]["status"] == "ok"
    assert recap["narration"]["order"] == ["solar", "top", "humid"]
    top = next(card for card in recap["cards"] if card["id"] == "top")
    assert top["headline"] == "Your biggest energy users"
    assert top["ai"]["headline"] == "Workshop Heater led the year"

    preview = await _call(client, type="ha_wrapped/narration/preview", scope="home", year=2025)
    assert preview["result"]["preview"]["instructions"] == calls[0]["instructions"]
    assert preview["result"]["preview"]["structure"] == calls[0]["structure"]

    # Stored recaps reload with their narration.
    jobs = config_entry.runtime_data.jobs
    jobs.recaps.clear()
    reloaded = (await _call(client, type="ha_wrapped/recap/get", scope="home", year=2025))[
        "result"
    ]["recap"]
    assert reloaded["narration"] == recap["narration"]


async def test_preview_follows_view_permissions(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    setup_integration: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass, hass_read_only_access_token)
    denied = await _call(client, type="ha_wrapped/narration/preview", scope="home", year=2025)
    assert denied["error"]["code"] == "unauthorized"
    invalid = await _call(client, type="ha_wrapped/narration/preview", scope="user", year=1)
    assert invalid["error"]["code"] == "invalid_format"


async def test_removed_entity_raises_and_clears_repair(
    hass: HomeAssistant, setup_integration: MockConfigEntry, issue_registry: ir.IssueRegistry
) -> None:
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_AI_ENTITY_MISSING) is not None
    hass.config_entries.async_update_entry(
        setup_integration,
        options={k: v for k, v in setup_integration.options.items() if k != CONF_AI_TASK_ENTITY},
    )
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, ISSUE_AI_ENTITY_MISSING) is None
