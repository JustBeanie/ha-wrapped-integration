"""Small ordered rule table over computed facts, with evidence thresholds."""

from __future__ import annotations

from .types import Fact, PeriodContext

GADGET_THRESHOLD = 5
MIN_ACTIONS = 10
MIN_ACTION_DAYS = 3
MIN_PRESENCE_HOURS = 72
HOME_SHARE = 0.7
AUTOMATION_SHARE = 75
MIN_AUTOMATION_CHANGES = 100
MIN_COMPARISON_COVERAGE = 0.9


def choose(ctx: PeriodContext, facts: list[Fact]) -> dict[str, str] | None:
    """Choose one supported pattern; sparse data produces no personality label."""
    by_id = {fact.insight_id: fact for fact in facts}
    if ctx.scope == "user":
        return _personal(by_id)
    return _home(facts, by_id)


def _personal(by_id: dict[str, Fact]) -> dict[str, str] | None:
    """Use the first well-supported personal pattern."""
    if (
        (actions := by_id.get("my_actions"))
        and actions.value >= MIN_ACTIONS
        and actions.details.get("observed_days", 0) >= MIN_ACTION_DAYS
    ):
        hours = actions.details.get("hours", {})
        night = sum(hours.get(hour, hours.get(str(hour), 0)) for hour in (22, 23))
        if night > actions.value / 2:
            return {
                "headline": "Night Owl",
                "subline": "Most of your recorded actions happened after 22:00, "
                "across at least three days.",
            }
        if actions.details.get("climate_actions", 0) > actions.value / 2:
            return {
                "headline": "Climate Controller",
                "subline": "Most of your recorded actions changed climate entities, "
                "across at least three days.",
            }
    if (
        (home := by_id.get("my_home_time"))
        and (known := home.details.get("known_hours", 0)) >= MIN_PRESENCE_HOURS
        and home.value / known >= HOME_SHARE
    ):
        return {
            "headline": "Homebody",
            "subline": "At least 70% of your known recorded presence was at home, "
            "over at least 72 recorded hours.",
        }
    return None


def _home(facts: list[Fact], by_id: dict[str, Fact]) -> dict[str, str] | None:
    """Use household facts without attributing them to an individual."""
    if any(fact.insight_id == "devices_added" and fact.value >= GADGET_THRESHOLD for fact in facts):
        return {
            "headline": "Gadget Collector",
            "subline": "You added at least five devices during this period.",
        }
    if (
        (share := by_id.get("attribution_share"))
        and share.value >= AUTOMATION_SHARE
        and share.details.get("observed_changes", 0) >= MIN_AUTOMATION_CHANGES
    ):
        return {
            "headline": "Automator",
            "subline": "At least three quarters of your recorded changes came from automations.",
        }
    for fact in facts:
        if (
            fact.insight_id == "energy_totals"
            and fact.details.get("group") == "import"
            and fact.details.get("comparison_valid") is True
            and fact.comparison is not None
            and fact.value < fact.comparison
            and fact.coverage.fraction is not None
            and fact.coverage.fraction >= MIN_COMPARISON_COVERAGE
        ):
            return {
                "headline": "Energy Saver",
                "subline": "Recorded grid electricity use fell against the matched prior period.",
            }
    return None
