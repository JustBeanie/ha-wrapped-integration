"""Achievements: deterministic milestone badges computed from facts the story already has.

Unlike personalities there is no scoring: a milestone is either reached or not. Every rule
reads one existing fact, never queries anything, and counts as a lower bound, so partial
coverage can only hide an achievement, never invent one. A tiered rule keeps its highest
reached tier. Copy never contains a device, area or person name.
"""

from __future__ import annotations

from dataclasses import dataclass

from .types import Fact, PeriodContext


@dataclass(frozen=True, slots=True)
class Tier:
    """One milestone level: the threshold and the badge it awards."""

    threshold: float
    id: str
    headline: str
    subline: str


@dataclass(frozen=True, slots=True)
class Achievement:
    """A milestone read from the largest value of one insight; tiers ascend."""

    insight_id: str
    tiers: tuple[Tier, ...]

    def award(self, value: float) -> Tier | None:
        """Return the highest tier the value reaches."""
        reached = [tier for tier in self.tiers if value >= tier.threshold]
        return reached[-1] if reached else None


HOME_ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement(
        "automation_runs",
        (
            Tier(100, "automations_100", "100 Automations", "Automations triggered 100 times."),
            Tier(
                1_000, "automations_1000", "1,000 Automations", "Automations triggered 1,000 times."
            ),
        ),
    ),
    Achievement(
        "automation_steadiest",
        (
            Tier(
                30,
                "steady_30",
                "30-Day Streak",
                "One automation triggered on at least 30 different days.",
            ),
        ),
    ),
    Achievement(
        "total_changes",
        (Tier(1_000_000, "changes_1m", "Million Changes", "A million recorded state changes."),),
    ),
    Achievement(
        "self_sufficiency",
        (
            Tier(
                50,
                "self_sufficient_50",
                "Half Self-Sufficient",
                "At least half the home's energy came without grid imports.",
            ),
        ),
    ),
    Achievement(
        "vacuum_runs",
        (Tier(100, "vacuum_100", "100 Cleans", "A robot vacuum set off 100 times."),),
    ),
    Achievement(
        "backups_taken",
        (Tier(12, "backups_12", "Backed Up", "At least 12 backups taken: one a month."),),
    ),
)

PERSONAL_ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement(
        "my_actions",
        (Tier(1_000, "actions_1000", "1,000 Actions", "You made 1,000 recorded changes."),),
    ),
    Achievement(
        "my_steps",
        (Tier(1_000_000, "steps_1m", "Million Steps", "One device counted a million steps."),),
    ),
    Achievement(
        "my_days_home",
        (Tier(100, "home_100", "100 Days Home", "Recorded at home on at least 100 days."),),
    ),
)


def award(ctx: PeriodContext, facts: list[Fact]) -> list[dict[str, str]]:
    """Return reached milestones in table order; no data means no badges."""
    best: dict[str, float] = {}
    for fact in facts:
        best[fact.insight_id] = max(best.get(fact.insight_id, fact.value), fact.value)
    rules = PERSONAL_ACHIEVEMENTS if ctx.scope == "user" else HOME_ACHIEVEMENTS
    return [
        {"id": tier.id, "headline": tier.headline, "subline": tier.subline}
        for rule in rules
        if rule.insight_id in best and (tier := rule.award(best[rule.insight_id])) is not None
    ]
