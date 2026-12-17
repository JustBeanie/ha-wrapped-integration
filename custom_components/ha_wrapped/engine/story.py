"""Seeded, stable ranking over facts with category and subject diversity."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any

from .achievements import award
from .archetypes import choose
from .types import Fact, Insight, PeriodContext

MAX_CARDS = 14


@dataclass(frozen=True, slots=True)
class Candidate:
    """A fact paired with its plugin and a stable identity."""

    insight: Insight
    fact: Fact

    @property
    def identity(self) -> str:
        """Hash canonical facts; Python hash randomisation cannot affect story order."""
        data = json.dumps(self.fact.as_dict(), sort_keys=True, ensure_ascii=False, allow_nan=False)
        return hashlib.sha256(data.encode()).hexdigest()[:16]


def assemble(ctx: PeriodContext, candidates: list[Candidate]) -> tuple[dict[str, Any], ...]:
    """Prefer strong, varied facts; never pad sparse data into fabricated cards."""
    pending = list(candidates)
    selected: list[dict[str, Any]] = []
    categories: dict[str, int] = {}
    subjects: dict[str, int] = {}
    seed = f"{ctx.period.start.isoformat()}:{ctx.period.end.isoformat()}:{ctx.scope}"
    pinned_done = False
    while pending and len(selected) < MAX_CARDS:

        def priority(item: Candidate, pinned: bool = pinned_done) -> tuple[float, str]:
            score = item.insight.score(item.fact, ctx)
            score /= 1 + categories.get(item.insight.category, 0)
            if item.fact.subject:
                score /= 1 + subjects.get(item.fact.subject, 0)
            if item.insight.pinned and not pinned:
                score += 2
            tie = hashlib.sha256(f"{seed}:{item.identity}".encode()).hexdigest()
            return (-score, tie)

        chosen = min(pending, key=priority)
        pending.remove(chosen)
        pinned_done |= chosen.insight.pinned
        card = chosen.insight.render(chosen.fact)
        card["id"] = chosen.identity
        selected.append(card)
        category = chosen.insight.category
        categories[category] = categories.get(category, 0) + 1
        if subject := chosen.fact.subject:
            subjects[subject] = subjects.get(subject, 0) + 1
    if not selected:
        return (
            {
                "id": "empty",
                "visual": "empty",
                "headline": "Your story is still growing",
                "subline": "No supported insights have data for this period.",
            },
        )
    cards: list[dict[str, Any]] = [
        {
            "id": "intro",
            "visual": "intro",
            "headline": "Your Home Wrapped" if ctx.scope == "home" else "My Wrapped",
            "period": ctx.period.as_dict(),
            "insight_count": len(selected),
        },
        *selected,
    ]
    if archetype := choose(ctx, [item.fact for item in candidates]):
        cards.append(
            {
                "id": "archetype",
                "visual": "archetype",
                **archetype,
            }
        )
    summary: dict[str, Any] = {
        "id": "summary",
        "visual": "summary_grid",
        "headline": "Your home at a glance" if ctx.scope == "home" else "Your recap at a glance",
        "card_ids": [card["id"] for card in selected],
    }
    if achievements := award(ctx, [item.fact for item in candidates]):
        summary["achievements"] = achievements
    cards.extend(
        [
            summary,
            {
                "id": "outro",
                "visual": "outro",
                "headline": "That's your Home Wrapped"
                if ctx.scope == "home"
                else "That's your Wrapped",
                "subline": "Based on recorded data, with coverage shown on every insight.",
            },
        ]
    )
    return tuple(cards)
