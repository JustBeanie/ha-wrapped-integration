"""Playful copy restates exact facts over honest spans, and personalities need evidence."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from custom_components.ha_wrapped.engine.archetypes import choose
from custom_components.ha_wrapped.engine.fun import quip, since
from custom_components.ha_wrapped.engine.types import Coverage, Fact, Inputs, Period, PeriodContext
from custom_components.ha_wrapped.insights.home import INSIGHTS

from .test_activity import START

YEAR = Period(START, START + timedelta(days=365))
LATE = START + timedelta(days=292)  # Retention only reaches back to mid-October.


def fact(insight_id: str, value: float, *, start=LATE, days: float = 45, **details) -> Fact:
    return Fact(
        insight_id,
        value,
        "",
        None,
        "",
        YEAR,
        (),
        Coverage(start, start + timedelta(days=days), None, "retained"),
        details,
    )


def test_rates_use_the_observed_span_and_say_so() -> None:
    runs = fact("automation_runs", 250_363)
    assert quip(runs) == "About 3.9 a minute, every minute since Oct 20. Day and night."
    whole_year = fact("automation_runs", 365_000, start=START, days=365)
    assert quip(whole_year) == "About 1,000 a day. Your home never really sleeps."
    assert since(whole_year) == ""


@pytest.mark.parametrize(
    ("insight_id", "value", "details", "expected"),
    [
        ("media_played", 615.8, {}, "That's 26 days of screen time, back to back."),
        ("media_played", 5, {}, "5 hours of play. Popcorn optional."),
        ("busiest_hour", 9, {"hour": 23}, "Peak activity after dark. A true night shift."),
        ("busiest_hour", 9, {"hour": 12}, "Peak activity around lunch. The midday rush is real."),
        ("co2_peak", 1900, {}, "Maybe crack a window next time."),
        ("integrations_added", 191, {}, "191 new integrations. Somebody has a hobby."),
        ("total_changes", 14_083_069, {}, "About 3.6 things changed every second since Oct 20."),
        ("doorbell_rings", 3, {}, None),
    ],
)
def test_quips(insight_id: str, value: float, details: dict, expected: str | None) -> None:
    assert quip(fact(insight_id, value, **details)) == expected


def test_quips_never_carry_names() -> None:
    """Every rendered home card's fun line is free of its subject and ranking labels."""
    for insight in INSIGHTS:
        named = replace(
            fact(insight.id, 5_000, hour=1, group="import"),
            subject="sensor.secret_name",
            label="Secret Name",
        )
        line = insight.render(named).get("fun", "")
        assert "Secret" not in line
        assert "secret_name" not in line


def ctx() -> PeriodContext:
    return PeriodContext(YEAR, Inputs())


def test_home_personality_picks_the_strongest_trait_with_runners_up() -> None:
    facts = [
        fact("automation_runs", 250_363),  # ~5.6k a day: 5.6x the threshold.
        fact("vacuum_runs", 252),  # 5.6 a day.
        fact("media_played", 615.8),  # 13.7 h a day: 4.6x.
        fact("busiest_hour", 1, hour=12),
        fact("integrations_added", 9),  # Below the threshold.
    ]
    result = choose(ctx(), facts)
    assert result is not None
    assert result["headline"] == "Spotless Floors"
    assert result["traits"] == ["Tireless Automator", "Couch Command Center"]


def test_sparse_or_short_data_gets_no_personality() -> None:
    assert choose(ctx(), [fact("automation_runs", 900, days=1)]) is None
    assert choose(ctx(), [fact("vacuum_runs", 1, days=0.5)]) is None  # Under a day: no rate.
    assert choose(ctx(), [fact("busiest_hour", 1, hour=16)]) is None


@pytest.mark.parametrize(
    ("insight_id", "value", "details", "expected"),
    [
        ("my_actions", 10, {"observed_days": 3, "hours": {6: 7}}, "Early Bird"),
        ("my_away_time", 60, {"known_hours": 80}, "Explorer"),
    ],
)
def test_more_personal_personalities(
    insight_id: str, value: float, details: dict, expected: str
) -> None:
    user = PeriodContext(YEAR, Inputs(), "user", "user-1")
    result = choose(user, [fact(insight_id, value, **details)])
    assert result is not None
    assert result["headline"] == expected
