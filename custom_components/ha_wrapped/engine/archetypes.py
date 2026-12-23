"""Home and personal personalities: playful names, but only with real evidence.

Every trait has an evidence threshold, and its strength is how far the data clears it.
The strongest trait becomes the personality; up to two more ride along as traits. Sparse
data produces no label at all. Copy never contains a device, area or person name.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math

from .fun import LUNCH_HOURS, MORNING_HOURS, NIGHT_HOURS, WEEKEND_SWING, span
from .types import Fact, PeriodContext

GADGET_THRESHOLD = 5
INTEGRATION_THRESHOLD = 10
MIN_ACTIONS = 10
MIN_ACTION_DAYS = 3
MIN_PRESENCE_HOURS = 72
HOME_SHARE = 0.7
AWAY_SHARE = 0.5
AUTOMATION_SHARE = 75
MIN_AUTOMATION_CHANGES = 100
AUTOMATIONS_PER_DAY = 1_000
CHANGES_PER_DAY = 100_000
MEDIA_HOURS_PER_DAY = 3
VACUUM_RUNS_PER_DAY = 1
HOME_DAYS_SHARE = 0.9
MIN_HOME_DAYS = 14
MIN_COMPARISON_COVERAGE = 0.9
# A saving needs four weeks to compare and a drop of at least 1 % in the hourly rate. The rate,
# not the total, so a leap day on one side can't pass for a saving.
MIN_COMPARED_HOURS = 28 * 24
MAX_SAVER_RATE = 0.99
MAX_TRAITS = 2
HOUR_TRAIT_STRENGTH = 1.0
# Strength is "how far past the threshold", which grows without bound for counts: 191
# integrations scored 19x and swamped everything. Log-scale it and cap it, so a
# personality wins on balance rather than on one runaway count.
MAX_STRENGTH = 3.0


def balanced(strength: float) -> float:
    """1x the threshold -> 1, 2x -> 2, 4x or more -> 3."""
    return min(MAX_STRENGTH, 1 + math.log2(max(1.0, strength)))


@dataclass(frozen=True, slots=True)
class Trait:
    """One supported personality with how strongly the data supports it."""

    headline: str
    subline: str
    strength: float


def choose(ctx: PeriodContext, facts: list[Fact]) -> dict[str, object] | None:
    """Pick the strongest supported trait; sparse data produces no personality label."""
    by_id: dict[str, Fact] = {}
    for fact in facts:
        by_id.setdefault(fact.insight_id, fact)
    rules = PERSONAL_RULES if ctx.scope == "user" else HOME_RULES
    traits = [trait for rule in rules if (trait := rule(facts, by_id)) is not None]
    if not traits:
        return None
    # Stable: equal strengths keep the table order.
    ranked = sorted(traits, key=lambda trait: -balanced(trait.strength))
    best = ranked[0]
    return {
        "headline": best.headline,
        "subline": best.subline,
        "traits": [trait.headline for trait in ranked[1 : 1 + MAX_TRAITS]],
    }


def _daily(fact: Fact) -> float | None:
    window = span(fact)
    if window is None:
        return None
    return fact.value / ((window[1] - window[0]).total_seconds() / 86400)


Rule = Callable[[list[Fact], dict[str, Fact]], Trait | None]


def _gadgets(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    devices = max((fact.value for fact in facts if fact.insight_id == "devices_added"), default=0.0)
    integrations = by_id["integrations_added"].value if "integrations_added" in by_id else 0.0
    strength = max(devices / GADGET_THRESHOLD, integrations / INTEGRATION_THRESHOLD)
    if strength < 1:
        return None
    return Trait(
        "Gadget Collector",
        "New devices and integrations kept arriving. There is always room for one more.",
        strength,
    )


def _automator(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    strength = 0.0
    if (
        (share := by_id.get("attribution_share"))
        and share.value >= AUTOMATION_SHARE
        and share.details.get("observed_changes", 0) >= MIN_AUTOMATION_CHANGES
    ):
        strength = share.value / AUTOMATION_SHARE
    if (runs := by_id.get("automation_runs")) and (daily := _daily(runs)):
        strength = max(strength, daily / AUTOMATIONS_PER_DAY if daily >= AUTOMATIONS_PER_DAY else 0)
    if strength < 1:
        return None
    return Trait(
        "Tireless Automator",
        "Your automations did the heavy lifting, around the clock.",
        strength,
    )


def _rate_fell(fact: Fact) -> bool:
    hours, prior = fact.details.get("compared_hours"), fact.details.get("comparison_hours")
    if not hours or not prior or fact.comparison is None or hours < MIN_COMPARED_HOURS:
        return False
    return bool(fact.value / hours <= fact.comparison / prior * MAX_SAVER_RATE)


def _energy_saver(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    for fact in facts:
        if (
            fact.insight_id == "energy_totals"
            and fact.details.get("group") == "import"
            and fact.details.get("comparison_valid") is True
            and fact.comparison is not None
            and _rate_fell(fact)
            # Of the whole period, so an early preview can't claim the year.
            and fact.coverage.fraction is not None
            and fact.coverage.fraction >= MIN_COMPARISON_COVERAGE
        ):
            return Trait(
                "Energy Saver",
                "Recorded grid electricity use fell against the matched prior period.",
                1.0,
            )
    return None


def _hour_trait(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    hour = by_id["busiest_hour"].details.get("hour") if "busiest_hour" in by_id else None
    if not isinstance(hour, int):
        return None
    if hour in NIGHT_HOURS:
        return Trait("Night Shift", "Your home was busiest after dark.", HOUR_TRAIT_STRENGTH)
    if hour in MORNING_HOURS:
        return Trait("Early Riser", "Your home was busiest at breakfast time.", HOUR_TRAIT_STRENGTH)
    if hour in LUNCH_HOURS:
        return Trait("Midday Rush", "Your home was busiest around lunch.", HOUR_TRAIT_STRENGTH)
    return None


def _couch(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (media := by_id.get("media_played")) or not (daily := _daily(media)):
        return None
    if daily < MEDIA_HOURS_PER_DAY:
        return None
    return Trait(
        "Couch Command Center",
        "Hours of screen time a day. The good seat was never free.",
        daily / MEDIA_HOURS_PER_DAY,
    )


def _spotless(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (runs := by_id.get("vacuum_runs")) or not (daily := _daily(runs)):
        return None
    if daily < VACUUM_RUNS_PER_DAY:
        return None
    return Trait(
        "Spotless Floors",
        "A robot cleaned every day. Crumbs had no chance.",
        daily / VACUUM_RUNS_PER_DAY,
    )


def _firehose(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (changes := by_id.get("total_changes")) or not (daily := _daily(changes)):
        return None
    if daily < CHANGES_PER_DAY:
        return None
    return Trait(
        "Data Firehose",
        "More than a hundred thousand changes a day. Your recorder earned its keep.",
        daily / CHANGES_PER_DAY,
    )


def _homebody_house(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (home := by_id.get("days_someone_home")) or not (window := span(home)):
        return None
    days = (window[1] - window[0]).total_seconds() / 86400
    if home.value < MIN_HOME_DAYS or home.value / days < HOME_DAYS_SHARE:
        return None
    return Trait(
        "Homebody House",
        "Someone was home almost every day.",
        home.value / days / HOME_DAYS_SHARE,
    )


def _weekend_warrior(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (weekend := by_id.get("weekend_house")) or weekend.value < WEEKEND_SWING:
        return None
    return Trait(
        "Weekend Warrior",
        "Your home came alive at the weekend.",
        weekend.value / WEEKEND_SWING,
    )


# Table order breaks ties at MAX_STRENGTH: how the home behaved all year comes before how
# much was added to it.
HOME_RULES: tuple[Rule, ...] = (
    _automator,
    _energy_saver,
    _couch,
    _spotless,
    _firehose,
    _gadgets,
    _homebody_house,
    _weekend_warrior,
    _hour_trait,
)


def _actions(by_id: dict[str, Fact]) -> Fact | None:
    actions = by_id.get("my_actions")
    if (
        actions
        and actions.value >= MIN_ACTIONS
        and actions.details.get("observed_days", 0) >= MIN_ACTION_DAYS
    ):
        return actions
    return None


def _hours_share(actions: Fact, hours: frozenset[int]) -> float:
    counts = actions.details.get("hours", {})
    total = sum(counts.get(hour, counts.get(str(hour), 0)) for hour in hours)
    return float(total / actions.value)


def _night_owl(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (actions := _actions(by_id)):
        return None
    share = _hours_share(actions, frozenset({22, 23}))
    if share <= 0.5:  # noqa: PLR2004
        return None
    return Trait(
        "Night Owl",
        "Most of your recorded actions happened after 22:00, across at least three days.",
        share * 2,
    )


def _early_bird(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (actions := _actions(by_id)):
        return None
    share = _hours_share(actions, MORNING_HOURS)
    if share <= 0.5:  # noqa: PLR2004
        return None
    return Trait(
        "Early Bird",
        "Most of your recorded actions happened between 05:00 and 09:00.",
        share * 2,
    )


def _climate(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    if not (actions := _actions(by_id)):
        return None
    share = actions.details.get("climate_actions", 0) / actions.value
    if share <= 0.5:  # noqa: PLR2004
        return None
    return Trait(
        "Climate Controller",
        "Most of your recorded actions changed climate entities, across at least three days.",
        share * 2,
    )


def _presence_share(by_id: dict[str, Fact], insight_id: str) -> float | None:
    fact = by_id.get(insight_id)
    if not fact or (known := fact.details.get("known_hours", 0)) < MIN_PRESENCE_HOURS:
        return None
    return float(fact.value / known)


def _homebody(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    share = _presence_share(by_id, "my_home_time")
    if share is None or share < HOME_SHARE:
        return None
    return Trait(
        "Homebody",
        "At least 70% of your known recorded presence was at home, "
        "over at least 72 recorded hours.",
        share / HOME_SHARE,
    )


def _explorer(facts: list[Fact], by_id: dict[str, Fact]) -> Trait | None:
    share = _presence_share(by_id, "my_away_time")
    if share is None or share < AWAY_SHARE:
        return None
    return Trait(
        "Explorer",
        "You spent most of your known recorded time out and about.",
        share / AWAY_SHARE,
    )


PERSONAL_RULES: tuple[Rule, ...] = (
    _night_owl,
    _early_bird,
    _climate,
    _homebody,
    _explorer,
)
