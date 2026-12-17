"""Playful copy restates exact facts over honest spans, and personalities need evidence."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from custom_components.ha_wrapped.engine.archetypes import balanced, choose
from custom_components.ha_wrapped.engine.fun import quip, since
from custom_components.ha_wrapped.engine.types import Coverage, Fact, Inputs, Period, PeriodContext
from custom_components.ha_wrapped.insights.catalogue import CATALOGUE_INSIGHTS
from custom_components.ha_wrapped.insights.home import INSIGHTS
from custom_components.ha_wrapped.insights.household import HOUSEHOLD_INSIGHTS
from custom_components.ha_wrapped.insights.personal import PERSONAL_INSIGHTS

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
        ("busiest_hour", 9, {"hour": 23}, "9 changes at 23:00. A true night shift."),
        ("busiest_hour", 1_234, {"hour": 12}, "1,234 changes at 12:00. The midday rush is real."),
        ("busiest_hour", 9, {"hour": 16}, "9 changes at 16:00. Every day, like clockwork."),
        (
            "busiest_day",
            48_210,
            {"date": "2026-03-12"},
            "48,210 changes in one day. A Thursday. Of course it was.",
        ),
        ("busiest_day", 5, {"date": "nope"}, None),
        (
            "quietest_day",
            812,
            {"observed_day": "2026-01-04"},
            "Only 812 changes all Sunday. Even the house took a day off.",
        ),
        (
            "days_someone_home",
            340,
            {},
            "Someone was home on 340 days. The lights were rarely lonely.",
        ),
        (
            "temperature_extremes",
            26,
            {"minimum": 19},
            "From 19 °C to 26 °C: a 7° swing. Pretty steady, all told.",
        ),
        (
            "outdoor_temperature_extremes",
            34.5,
            {"minimum": -3},
            "From -3 °C to 34.5 °C: a 37.5° swing. Layers recommended.",
        ),
        ("humidity_range", 61, {"minimum": 22}, "Anywhere from 22% to 61%. Static shock season."),
        ("humidity_range", 61, {}, None),
        ("my_days_home", 290, {}, "290 days at home. Home is where the Wi-Fi is."),
        ("my_days_away", 40, {}, "40 days out and about. The house kept your seat warm."),
        ("my_longest_away", 72, {}, "3 days away in one stretch. Hope it was a good one."),
        ("my_longest_away", 5, {}, "5 hours away in one go. Quick trip."),
        ("my_steps", 2_400_000, {}, "2,400,000 steps. That's about 1,800 km on foot."),
        ("my_calendar", 120, {}, "120 events on the calendar. Busy, busy."),
        (
            "my_weekend",
            60,
            {},
            "60% of your changes landed on a weekend. Weekends are when the real work happens.",
        ),
        (
            "my_weekend",
            35,
            {},
            "35% of your changes landed on a weekend. You save a little extra for Saturdays.",
        ),
        (
            "my_weekend",
            20,
            {},
            (
                "20% of your changes landed on a weekend. "
                "Weekdays keep you busy; weekends are for rest."
            ),
        ),
        (
            "my_door_dash",
            312,
            {"fastest_turnaround_minutes": 4},
            "Through the door 312 times. Fastest turnaround: 4 minutes. Forgot your keys?",
        ),
        ("my_door_dash", 12, {}, "Through the door 12 times. Welcome home, every time."),
        (
            "my_checklist_champion",
            85,
            {"longest_streak": 9},
            "85 to-dos ticked off, with a 9-day streak.",
        ),
        ("my_checklist_champion", 3, {"longest_streak": 1}, "3 to-dos ticked off. So satisfying."),
        ("co2_peak", 1900, {}, "Maybe crack a window next time."),
        ("integrations_added", 191, {}, "191 new integrations. Somebody has a hobby."),
        ("total_changes", 14_083_069, {}, "About 3.6 things changed every second since Oct 20."),
        ("doorbell_rings", 3, {}, None),
    ],
)
def test_quips(insight_id: str, value: float, details: dict, expected: str | None) -> None:
    assert quip(fact(insight_id, value, **details)) == expected


def test_my_actions_quip_uses_the_observed_span() -> None:
    line = quip(fact("my_actions", 4_500))
    assert line == "4,500 changes with your name on them. About 100 a day."


def test_quips_never_carry_names() -> None:
    """Every rendered card's fun line is free of its subject and ranking labels."""
    for insight in (*INSIGHTS, *CATALOGUE_INSIGHTS, *PERSONAL_INSIGHTS, *HOUSEHOLD_INSIGHTS):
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
    # 5.6x, 5.6x and 4.6x all reach the cap; table order puts the automator first.
    assert result["headline"] == "Tireless Automator"
    assert result["traits"] == ["Couch Command Center", "Spotless Floors"]


def test_one_runaway_count_does_not_swamp_the_personality() -> None:
    """A real home: 191 integrations (19x) next to 5.6x automations and a 3x firehose."""
    facts = [
        fact("integrations_added", 191),
        fact("automation_runs", 250_363),
        fact("total_changes", 14_083_069),
    ]
    result = choose(ctx(), facts)
    assert result is not None
    assert result["headline"] == "Tireless Automator"
    assert "Gadget Collector" in result["traits"]


@pytest.mark.parametrize(
    ("strength", "expected"), [(0.5, 1.0), (1, 1.0), (2, 2.0), (4, 3.0), (19, 3.0)]
)
def test_balanced_strength(strength: float, expected: float) -> None:
    assert balanced(strength) == expected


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


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        ([fact("busiest_hour", 1, hour=7)], "Early Riser"),
        ([fact("busiest_hour", 1, hour=12)], "Midday Rush"),
        ([fact("busiest_hour", 1, hour=23)], "Night Shift"),
        # 43 of 45 observed days: the house was almost never empty.
        ([fact("days_someone_home", 43)], "Homebody House"),
    ],
)
def test_more_home_personalities(facts: list[Fact], expected: str) -> None:
    result = choose(ctx(), facts)
    assert result is not None
    assert result["headline"] == expected


@pytest.mark.parametrize(
    "facts",
    [
        [fact("media_played", 45)],  # One hour a day.
        [fact("vacuum_runs", 22)],  # Every other day.
        [fact("total_changes", 45_000)],  # A thousand a day.
        [fact("days_someone_home", 30)],  # Two thirds of the observed days.
        [fact("days_someone_home", 13, days=13)],  # Every day, but under two weeks.
        [fact("days_someone_home", 300, days=0.5)],  # No usable span.
    ],
)
def test_home_traits_below_their_thresholds_get_no_personality(facts: list[Fact]) -> None:
    assert choose(ctx(), facts) is None
