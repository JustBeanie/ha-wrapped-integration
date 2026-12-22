"""Achievements are deterministic milestones: one fixture per rule, at and just under it."""

from __future__ import annotations

from dataclasses import replace

import pytest

from custom_components.ha_wrapped.engine.achievements import (
    HOME_ACHIEVEMENTS,
    PERSONAL_ACHIEVEMENTS,
    award,
)
from custom_components.ha_wrapped.engine.story import Candidate, assemble
from custom_components.ha_wrapped.engine.types import Fact, Inputs, PeriodContext
from custom_components.ha_wrapped.insights.home import INSIGHTS

from .test_fun import YEAR, fact

HOME = PeriodContext(YEAR, Inputs())
USER = PeriodContext(YEAR, Inputs(), "user", "user-1")

# (scope, insight, value at the milestone, expected badge id)
FIXTURES = [
    (HOME, "automation_runs", 100, "automations_100"),
    (HOME, "automation_runs", 1_000, "automations_1000"),
    (HOME, "automation_streak", 30, "steady_30"),
    (HOME, "total_changes", 1_000_000, "changes_1m"),
    (HOME, "self_sufficiency", 50, "self_sufficient_50"),
    (HOME, "vacuum_runs", 100, "vacuum_100"),
    (HOME, "backups_taken", 12, "backups_12"),
    (USER, "my_actions", 1_000, "actions_1000"),
    (USER, "my_steps", 1_000_000, "steps_1m"),
    (USER, "my_days_home", 100, "home_100"),
]


def _measured(insight_id: str, value: float, fraction: float | None = 1.0) -> Fact:
    """Build a fact over fully recorded hours, unless a test says otherwise."""
    item = fact(insight_id, value)
    return replace(item, coverage=replace(item.coverage, fraction=fraction))


@pytest.mark.parametrize(("ctx", "insight_id", "value", "expected"), FIXTURES)
def test_each_achievement_awards_exactly_at_its_threshold(
    ctx: PeriodContext, insight_id: str, value: float, expected: str
) -> None:
    badges = award(ctx, [_measured(insight_id, value)])
    assert [badge["id"] for badge in badges] == [expected]
    assert badges[0]["headline"]
    assert badges[0]["subline"]
    below = award(ctx, [_measured(insight_id, value - 0.5)])
    assert expected not in [badge["id"] for badge in below]


def test_every_tier_has_a_fixture() -> None:
    rules = (*HOME_ACHIEVEMENTS, *PERSONAL_ACHIEVEMENTS)
    tiers = {tier.id for rule in rules for tier in rule.tiers}
    assert tiers == {expected for *_, expected in FIXTURES}


def test_scopes_do_not_mix_and_tiers_keep_the_highest() -> None:
    assert award(HOME, [fact("my_steps", 5_000_000)]) == []
    assert award(USER, [fact("automation_runs", 5_000)]) == []
    assert award(HOME, []) == []
    # Separate step counters are never summed: the best single device must clear it.
    assert award(USER, [fact("my_steps", 600_000), fact("my_steps", 600_000)]) == []
    badges = award(
        HOME,
        [
            fact("backups_taken", 40),
            fact("automation_runs", 250_363),
            fact("vacuum_runs", 3),
        ],
    )
    assert [badge["id"] for badge in badges] == ["automations_1000", "backups_12"]


def test_self_sufficiency_needs_ninety_percent_coverage() -> None:
    for fraction, expected in ((0.89, []), (None, []), (0.9, ["self_sufficient_50"])):
        badges = award(HOME, [_measured("self_sufficiency", 80, fraction)])
        assert [badge["id"] for badge in badges] == expected


def test_streak_badge_needs_consecutive_days() -> None:
    """Days that are merely active, however many, are not a streak."""
    assert award(HOME, [fact("automation_steadiest", 200)]) == []


def test_achievements_ride_on_the_summary_card() -> None:
    insight = next(item for item in INSIGHTS if item.id == "backups_taken")
    cards = assemble(HOME, [Candidate(insight, fact("backups_taken", 12))])
    summary = next(card for card in cards if card["id"] == "summary")
    assert summary["achievements"] == [
        {
            "id": "backups_12",
            "headline": "Backed Up",
            "subline": "At least 12 backups taken.",
        }
    ]
    sparse = assemble(HOME, [Candidate(insight, fact("backups_taken", 2))])
    assert "achievements" not in next(card for card in sparse if card["id"] == "summary")
