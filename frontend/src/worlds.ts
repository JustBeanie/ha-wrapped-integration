import type { StoryCard } from "./types.js";

/** One colour world: the story surface and its share image are drawn from the same values. */
export interface World {
  background: string;
  text: string;
  glowA: string;
  glowB: string;
  ring: string;
}

const INK = "#14213d";
const CREAM = "#fff6e9";
const RIBBON = "#ff6b57";
const GOLD = "#ffb627";
const DARK_RING = "rgba(20, 33, 61, 0.17)";
const LIGHT_RING = "rgba(255, 246, 233, 0.16)";

export const WORLDS: Record<string, World> = {
  coral: {
    background: RIBBON,
    text: INK,
    glowA: GOLD,
    glowB: "#7b2cbf",
    ring: DARK_RING,
  },
  sun: {
    background: GOLD,
    text: INK,
    glowA: RIBBON,
    glowB: "#fff1c7",
    ring: DARK_RING,
  },
  lagoon: {
    background: "#0b4f57",
    text: CREAM,
    glowA: "#2ec4b6",
    glowB: "#7ae7c7",
    ring: LIGHT_RING,
  },
  grape: {
    background: "#34195f",
    text: CREAM,
    glowA: "#9d4edd",
    glowB: RIBBON,
    ring: LIGHT_RING,
  },
  cherry: {
    background: "#a3262b",
    text: CREAM,
    glowA: GOLD,
    glowB: "#ff8fab",
    ring: LIGHT_RING,
  },
  sky: {
    background: "#173f73",
    text: CREAM,
    glowA: "#4cc9f0",
    glowB: GOLD,
    ring: LIGHT_RING,
  },
  lime: {
    background: "#c8f04a",
    text: INK,
    glowA: "#2ec4b6",
    glowB: "#fffbe0",
    ring: DARK_RING,
  },
  night: {
    background: INK,
    text: CREAM,
    glowA: "#2ec4b6",
    glowB: RIBBON,
    ring: LIGHT_RING,
  },
};

const BY_TOPIC: Record<string, string> = {
  opening: "coral",
  energy: "sun",
  comfort: "lagoon",
  activity: "grape",
  automation: "grape",
  media: "cherry",
  presence: "sky",
  social: "sky",
  devices: "night",
  system: "night",
  chores: "lime",
  health: "lime",
  fun: "lime",
  archetype: "sun",
  summary: "night",
};

/** The world's name for a card: fixed cards by kind, insight cards by category. */
export const worldName = (card: StoryCard): string =>
  BY_TOPIC[
    card.visual === "intro" || card.visual === "outro"
      ? "opening"
      : card.visual === "archetype"
        ? "archetype"
        : card.visual === "summary_grid"
          ? "summary"
          : (card.category ?? "")
  ] ?? "night";

export const worldOf = (card: StoryCard): World =>
  WORLDS[worldName(card)] ?? (WORLDS.night as World);

/** The big outlined year behind the intro, or nothing. */
export const introYear = (card: StoryCard): string =>
  card.visual === "intro" ? (card.period?.start.slice(0, 4) ?? "") : "";

/** The small label above an archetype headline. */
export const archetypeKicker = (cards: StoryCard[]): string =>
  cards[0]?.headline === "My Wrapped"
    ? "Your personality"
    : "Your home's personality";

/** Closing burst colours: the card's own glows plus the brand ribbon, gold and cream. */
export const confettiColors = (card: StoryCard): string[] => {
  const world = worldOf(card);
  return [...new Set([RIBBON, GOLD, CREAM, world.glowA, world.glowB])];
};
