// AI narration is a layer over the plain story: both copies are stored, and the
// story shows the AI copy only where the server accepted it (SPEC §7).

import type { Recap, StoryCard } from "./types.js";

/** True when this recap has AI copy worth offering. */
export const hasNarration = (recap: Recap | null | undefined): boolean =>
  Boolean(
    recap?.narration &&
    (recap.narration.status === "ok" || recap.narration.status === "partial") &&
    recap.cards.some((card) => card.ai),
  );

/** Cards with accepted AI copy swapped in and insight cards in the suggested order. */
export function narratedCards(recap: Recap): StoryCard[] {
  const cards = recap.cards.map((card): StoryCard => {
    if (!card.ai) return card;
    const subline = card.ai.subline ?? card.subline;
    return {
      ...card,
      headline: card.ai.headline ?? card.headline,
      ...(subline === undefined ? {} : { subline }),
      narrated: true,
      plain: card,
    };
  });
  const order = recap.narration?.order ?? [];
  const rank = new Map(order.map((id, index) => [id, index]));
  const insights = cards.filter((card) => rank.has(card.id));
  insights.sort((a, b) => (rank.get(a.id) ?? 0) - (rank.get(b.id) ?? 0));
  let next = 0;
  // Keep every non-insight card in place; refill the insight slots in AI order.
  return cards.map((card) =>
    rank.has(card.id) ? (insights[next++] ?? card) : card,
  );
}
