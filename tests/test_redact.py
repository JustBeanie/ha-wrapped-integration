"""Share copy hides names: every insight is classified, and no name survives redaction."""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
import re
from typing import Any

import pytest

from custom_components.ha_wrapped.engine import redact
from custom_components.ha_wrapped.engine.types import Coverage, Fact, Period
from custom_components.ha_wrapped.insights.activity import DETAIL_INSIGHTS
from custom_components.ha_wrapped.insights.catalogue import CATALOGUE_INSIGHTS
from custom_components.ha_wrapped.insights.home import INSIGHTS
from custom_components.ha_wrapped.insights.household import HOUSEHOLD_INSIGHTS
from custom_components.ha_wrapped.insights.observations import OBSERVATION_INSIGHTS
from custom_components.ha_wrapped.insights.personal import PERSONAL_INSIGHTS
from custom_components.ha_wrapped.insights.temperature import TEMPERATURE_INSIGHTS

ALL = (
    *INSIGHTS,
    *DETAIL_INSIGHTS,
    *CATALOGUE_INSIGHTS,
    *HOUSEHOLD_INSIGHTS,
    *OBSERVATION_INSIGHTS,
    *PERSONAL_INSIGHTS,
    *TEMPERATURE_INSIGHTS,
)
PERIOD = Period(datetime(2025, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC))
ENTITY_ID = re.compile(r"\b[a-z_]+\.[a-z0-9_]+\b")
PRIVATE_NAME = "Josh's Kitchen Lamp"


def fact(insight_id: str, label: str = PRIVATE_NAME, **details: Any) -> Fact:
    return Fact(
        insight_id,
        1.0,
        "count",
        "light.kitchen_lamp",
        label,
        PERIOD,
        ("S1",),
        Coverage(PERIOD.start, PERIOD.end, 1.0, ""),
        details,
    )


def test_every_insight_is_classified() -> None:
    """A new insight must say whether its label can carry a name."""
    ids = {insight.id for insight in ALL}
    assert ids <= redact.SAFE_HEADLINES | set(redact.NAMED_HEADLINES)
    assert not redact.SAFE_HEADLINES & set(redact.NAMED_HEADLINES)
    assert set(redact.NAMED_ROWS) | redact.SAFE_ROWS <= ids
    assert {insight.category for insight in ALL} <= set(redact.CATEGORY_TITLES)


@pytest.mark.parametrize("insight_id", sorted(redact.NAMED_HEADLINES))
def test_named_headlines_never_show_the_name(insight_id: str) -> None:
    copy = redact.share(fact(insight_id, group="meter"), "energy")
    assert copy["headline"] == redact.NAMED_HEADLINES[insight_id]
    assert "Josh" not in copy["headline"]


def test_fixed_labels_and_energy_groups_are_kept() -> None:
    assert redact.headline(fact("humidity_range", "Recorded humidity range"), "comfort") == (
        "Recorded humidity range"
    )
    grouped = fact("energy_totals", "Solar electricity produced", group="solar")
    assert redact.headline(grouped, "energy") == "Solar electricity produced"
    assert redact.headline(fact("energy_totals", group="meter"), "energy") == (
        "A meter's recorded energy"
    )
    # An insight this module has never heard of is treated as named.
    assert redact.headline(fact("future_insight"), "media") == "A media insight"
    assert redact.headline(fact("future_insight"), "unknown") == "An insight"


def test_rows_number_nouns_and_keep_safe_labels() -> None:
    ranking = [
        {"label": "Kitchen Lamp", "value": 3, "subject": "light.kitchen"},
        {"label": "Hall Lamp", "value": 2, "subject": "light.hall"},
        {"label": "automation.secret", "value": 2, "subject": "automation.secret"},
        {"label": "homeassistant", "value": 1, "subject": "homeassistant"},
        {"label": "Thing", "value": 1, "subject": "weird.thing"},
    ]
    assert redact.rows(fact("most_toggled", ranking=ranking)) == [
        "Light 1",
        "Light 2",
        "Automation 1",
        "Home Assistant",
        "Device 1",
    ]
    areas = [{"label": "Josh's Office", "value": 3}, {"label": "Bedroom", "value": 1}]
    assert redact.rows(fact("motion_per_area", ranking=areas)) == ["Room 1", "Room 2"]
    assert redact.rows(fact("my_zones", ranking=areas)) == ["Place 1", "Place 2"]
    assert redact.rows(fact("future_insight", ranking=areas)) == ["Item 1", "Item 2"]
    causes = [{"label": "Automations", "value": 70}, {"label": "People", "value": 30}]
    assert redact.rows(fact("attribution_share", ranking=causes)) == ["Automations", "People"]
    assert redact.rows(fact("my_weekday")) == []
    assert redact.rows(fact("most_toggled", ranking=["bad"])) == ["Item 1"]


@pytest.mark.parametrize("size", ["small", "medium", "large"])
def test_golden_share_copy_names_nothing(size: str) -> None:
    """Every saved card carries share copy, and none of it repeats a subject or label name."""
    story = json.loads((Path(__file__).parent / "golden" / f"{size}.json").read_text())
    cards = [card for card in story["cards"] if "fact" in card]
    assert cards
    for card in cards:
        copy = card["share"]
        assert copy == redact.share(_fact(card["fact"]), card["category"])
        text = " ".join([copy["headline"], *copy["rows"]])
        assert not ENTITY_ID.search(text), text
        if card["insight_id"] in redact.NAMED_HEADLINES:
            assert card["fact"]["label"] not in text


def _fact(raw: dict[str, Any]) -> Fact:
    return Fact(
        raw["insight_id"],
        raw["value"],
        raw["unit"],
        raw["subject"],
        raw["label"],
        PERIOD,
        tuple(raw["sources"]),
        Coverage(PERIOD.start, PERIOD.end, None, ""),
        raw["details"],
    )
