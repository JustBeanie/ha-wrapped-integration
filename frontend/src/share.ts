import type { StoryCard } from "./types.js";
import {
  displayContext,
  displayUnit,
  displayValue,
  number,
} from "./visuals.js";
import {
  archetypeKicker,
  introYear,
  worldOf,
  WORLDS,
  type World,
} from "./worlds.js";

/** Share images are drawn on a canvas in the browser; nothing is uploaded anywhere. */
export const WIDTH = 1080;
export const HEIGHT = 1350;

export interface Row {
  label: string;
  value: number;
}

export interface ShareCopy {
  headline: string;
  value: string;
  unit: string;
  context: string;
  rows: Row[];
  /** Ranking rows are named things; month, weekday and hour rows are not. */
  ranked: boolean;
  /** The card's colour world, so the image matches the story. */
  world: World;
  kicker: string;
  /** Outlined year behind the intro. */
  giant: string;
  /** The name-free fun line. */
  fun: string;
  /** A fixed card's subline (intro, archetype, outro); insight sublines may carry names. */
  subline: string;
  traits: string[];
}

const CATEGORY_TITLES: Record<string, string> = {
  activity: "An activity insight",
  automation: "An automation insight",
  chores: "A chores insight",
  comfort: "A comfort insight",
  devices: "A devices insight",
  energy: "An energy insight",
  fun: "A fun insight",
  health: "A health insight",
  media: "A media insight",
  presence: "A presence insight",
  social: "A social insight",
  system: "A system insight",
};

const rowsOf = (value: unknown): Row[] =>
  Array.isArray(value)
    ? value.flatMap((item: unknown) =>
        typeof item === "object" &&
        item !== null &&
        "label" in item &&
        "value" in item &&
        typeof item.label === "string" &&
        typeof item.value === "number" &&
        Number.isFinite(item.value)
          ? [{ label: item.label, value: item.value }]
          : [],
      )
    : [];

/**
 * The text a share image may show. With names hidden, fact cards use the server's
 * `share` copy; recaps saved before it existed fall back to a category title and
 * numbered rows, so an old recap never leaks a name.
 */
export function shareCopy(
  card: StoryCard,
  names: boolean,
  language: string,
  cards: StoryCard[] = [],
): ShareCopy {
  // AI copy can carry real names, even on the intro and outro.
  const written = names ? card : (card.plain ?? card);
  const ranking = rowsOf(card.fact?.details.ranking);
  // Zone rows are place names wherever they come from, so they're always treated as named.
  const zones = card.visual === "zone_list";
  const ranked = zones || (!card.data && ranking.length > 0);
  const rows =
    zones && ranking.length
      ? ranking
      : card.data
        ? rowsOf(card.data)
        : ranked
          ? ranking
          : rowsOf(card.fact?.details.monthly);
  const base = {
    value: card.fact ? displayValue(card, language) : "",
    unit: card.fact ? displayUnit(card) : "",
    context:
      card.visual === "comparison" &&
      typeof card.fact?.details.minimum === "number"
        ? `Low ${number(card.fact.details.minimum, language)} ${displayUnit(card)} · High ${displayValue(card, language)} ${displayUnit(card)}`
        : displayContext(card),
    ranked,
    world: worldOf(card),
    kicker: card.visual === "archetype" ? archetypeKicker(cards) : "",
    giant: introYear(card),
    // Fun lines and plain fixed-card sublines never carry a name; insight sublines may.
    fun: card.fun && !card.narrated ? card.fun : "",
    subline: written.subline && !card.fact ? written.subline : "",
    traits: card.traits ?? [],
  };
  if (names || !card.fact) return { ...base, headline: written.headline, rows };
  const share = card.share;
  return {
    ...base,
    headline:
      share?.headline ??
      CATEGORY_TITLES[card.category ?? ""] ??
      "An insight from this year",
    rows: ranked
      ? rows.map((row, index) => ({
          label:
            share?.rows[index] ??
            `${zones ? "Place" : "Item"} ${String(index + 1)}`,
          value: row.value,
        }))
      : rows,
  };
}

const SYSTEM_FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
let FONT = SYSTEM_FONT;
const THEME_FONTS = [
  "--ha-font-family-body",
  "--paper-font-body1_-_font-family",
  "--primary-font-family",
];

function fontLoaded(family: string): boolean {
  if (!family) return false;
  try {
    return document.fonts.check(`16px ${family}`);
  } catch {
    return false; // Not a valid font list.
  }
}

/**
 * Draw with the Home Assistant theme's font when the browser already has it; otherwise
 * (or if the theme names a font that isn't loaded) keep the system stack. Returns the font.
 */
export function useThemeFont(element: Element): string {
  const style = getComputedStyle(element);
  const family =
    THEME_FONTS.map((name) => style.getPropertyValue(name).trim()).find(
      Boolean,
    ) ?? "";
  const loaded = fontLoaded(family);
  FONT = loaded ? `${family}, ${SYSTEM_FONT}` : SYSTEM_FONT;
  return FONT;
}
const PAD = 88;
const INNER = WIDTH - PAD * 2;

/** "#rrggbb" or "rgba(...)" with a new alpha. */
function alpha(color: string, value: number): string {
  const hex = /^#([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(color);
  if (hex) {
    const [r, g, b] = hex.slice(1).map((part) => parseInt(part, 16));
    return `rgba(${String(r)}, ${String(g)}, ${String(b)}, ${String(value)})`;
  }
  return color.replace(/[\d.]+\)$/, `${String(value)})`);
}

/** Word-wrap within a width without drawing. */
function lines(
  ctx: CanvasRenderingContext2D,
  text: string,
  width: number,
  maxLines: number,
): string[] {
  const words = text.split(/\s+/).filter(Boolean);
  const result: string[] = [];
  let line = "";
  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (ctx.measureText(next).width > width && line) {
      result.push(line);
      line = word;
      if (result.length === maxLines) return result;
    } else line = next;
  }
  if (line && result.length < maxLines) result.push(line);
  return result;
}

/** Surface, two soft glows and the open ring: the same backdrop as the story card. */
function backdrop(
  ctx: CanvasRenderingContext2D,
  world: World,
  odd: boolean,
): void {
  ctx.fillStyle = world.background;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);
  for (const [color, x, y] of [
    [world.glowA, WIDTH * 0.95, HEIGHT * 0.02],
    [world.glowB, WIDTH * 0.02, HEIGHT * 1.02],
  ] as const) {
    const glow = ctx.createRadialGradient(x, y, 0, x, y, 760);
    glow.addColorStop(0, alpha(color, 0.6));
    glow.addColorStop(1, alpha(color, 0));
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
  }
  ctx.strokeStyle = world.ring;
  ctx.lineWidth = 72;
  ctx.beginPath();
  if (odd) ctx.arc(60, 120, 330, -0.25 * Math.PI, 1.25 * Math.PI, true);
  else ctx.arc(WIDTH - 40, HEIGHT - 150, 330, 0.75 * Math.PI, 2.25 * Math.PI);
  ctx.stroke();
}

function footerText(
  ctx: CanvasRenderingContext2D,
  world: World,
  footer: string,
  text: (value: string) => string,
): void {
  ctx.fillStyle = world.text;
  ctx.globalAlpha = 0.85;
  ctx.font = `800 32px ${FONT}`;
  ctx.textAlign = "left";
  ctx.beginPath();
  ctx.arc(PAD + 11, HEIGHT - 78, 11, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillText(text(footer), PAD + 36, HEIGHT - 96);
  ctx.globalAlpha = 1;
}

/**
 * Draw one card; returns every string drawn, used as the preview's alt text. `grow` (0 to 1)
 * scales the bars, so a video can draw them growing in.
 */
export function drawCard(
  canvas: HTMLCanvasElement,
  copy: ShareCopy,
  footer: string,
  language: string,
  grow = 1,
): string[] {
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const ctx = canvas.getContext("2d");
  if (!ctx) return [];
  const drawn: string[] = [];
  const text = (value: string): string => {
    if (value) drawn.push(value);
    return value;
  };
  const world = copy.world;
  backdrop(ctx, world, copy.ranked);
  ctx.textBaseline = "top";
  if (copy.giant) {
    ctx.font = `900 400px ${FONT}`;
    ctx.textAlign = "right";
    ctx.strokeStyle = world.ring;
    ctx.lineWidth = 4;
    ctx.strokeText(copy.giant, WIDTH + 20, HEIGHT - 470);
    ctx.textAlign = "left";
  }

  // Lay everything out first, then centre the block like the story card does.
  const big = !copy.value && !copy.rows.length;
  const headlineFont = `900 ${big ? "112px" : "80px"} ${FONT}`;
  const headlineLeading = big ? 118 : 88;
  ctx.font = headlineFont;
  const headline = lines(ctx, copy.headline, INNER, 4);
  const extra = (
    [
      [copy.fun, `700 46px ${FONT}`],
      [copy.subline, `500 40px ${FONT}`],
    ] as const
  ).flatMap(([line, font]) => {
    ctx.font = font;
    return lines(ctx, line, INNER - 60, 3).map((part) => ({ part, font }));
  });
  const rows = copy.ranked ? copy.rows.slice(0, 5) : copy.rows.slice(0, 24);
  const blocks =
    (copy.kicker ? 64 : 0) +
    headline.length * headlineLeading +
    36 +
    (copy.value ? 220 : 0) +
    (copy.context ? 64 : 0) +
    (rows.length ? (copy.ranked ? rows.length * 92 + 20 : 380) : 0) +
    extra.length * 58 +
    (extra.length ? 20 : 0) +
    (copy.traits.length ? 100 : 0);
  let y = Math.max(PAD + 40, (HEIGHT - 160 - blocks) / 2);

  ctx.fillStyle = world.text;
  if (copy.kicker) {
    ctx.font = `800 30px ${FONT}`;
    ctx.globalAlpha = 0.85;
    ctx.fillText(text(copy.kicker.toUpperCase()), PAD, y);
    ctx.globalAlpha = 1;
    y += 64;
  }
  ctx.font = headlineFont;
  for (const line of headline) {
    ctx.fillText(line, PAD, y);
    y += headlineLeading;
  }
  text(copy.headline);
  y += 36;
  if (copy.value) {
    ctx.font = `900 200px ${FONT}`;
    ctx.fillText(text(copy.value), PAD - 6, y);
    const width = ctx.measureText(copy.value).width;
    ctx.font = `700 60px ${FONT}`;
    ctx.fillText(text(copy.unit), PAD + width + 18, y + 118);
    y += 220;
  }
  if (copy.context) {
    ctx.font = `500 36px ${FONT}`;
    ctx.fillText(text(copy.context), PAD, y);
    y += 64;
  }
  if (rows.length) {
    const max = Math.max(...rows.map((row) => Math.abs(row.value)), 1);
    if (copy.ranked) {
      rows.forEach((row, index) => {
        const size = index === 0 ? 48 : 40;
        ctx.font = `900 ${String(size)}px ${FONT}`;
        ctx.fillText(String(index + 1), PAD, y);
        ctx.font = `${index === 0 ? "800" : "500"} ${String(size)}px ${FONT}`;
        const label = lines(ctx, text(row.label), INNER - 330, 1)[0] ?? "";
        ctx.fillText(label, PAD + 64, y);
        ctx.textAlign = "right";
        ctx.font = `800 ${String(size)}px ${FONT}`;
        ctx.fillText(text(number(row.value, language)), WIDTH - PAD, y);
        ctx.textAlign = "left";
        ctx.globalAlpha = 0.3;
        ctx.fillRect(PAD, y + 70, INNER, 2);
        ctx.globalAlpha = 1;
        y += 92;
      });
      y += 20;
    } else {
      const area = 380;
      const gap = rows.length > 12 ? 6 : 12;
      const width = (INNER - gap * (rows.length - 1)) / rows.length;
      rows.forEach((row, index) => {
        const height = Math.max(
          4,
          (Math.abs(row.value) / max) * (area - 60) * grow,
        );
        const x = PAD + index * (width + gap);
        ctx.beginPath();
        ctx.roundRect(x, y + area - 60 - height, width, height, [
          Math.min(12, width / 3),
          Math.min(12, width / 3),
          3,
          3,
        ]);
        ctx.fill();
        if (rows.length <= 12) {
          ctx.font = `500 26px ${FONT}`;
          ctx.textAlign = "center";
          const label = /^\d{4}-\d{2}$/.test(row.label)
            ? row.label.slice(-2)
            : row.label;
          ctx.fillText(text(label), x + width / 2, y + area - 44);
          ctx.textAlign = "left";
        }
      });
      y += area;
    }
  }
  if (extra.length) y += 20;
  for (const { part, font } of extra) {
    ctx.font = font;
    ctx.fillText(part, PAD, y);
    y += 58;
  }
  text(copy.fun);
  text(copy.subline);
  if (copy.traits.length) {
    y += 24;
    let x = PAD;
    ctx.font = `800 34px ${FONT}`;
    ctx.lineWidth = 4;
    ctx.strokeStyle = world.text;
    for (const trait of copy.traits) {
      const label = text(`Also: ${trait}`);
      const width = ctx.measureText(label).width + 52;
      if (x + width > WIDTH - PAD) break;
      ctx.beginPath();
      ctx.roundRect(x, y, width, 64, 32);
      ctx.stroke();
      ctx.fillText(label, x + 26, y + 14);
      x += width + 16;
    }
  }
  footerText(ctx, world, footer, text);
  return drawn;
}

/** A grid of every story card's headline and value, in the summary card's world. */
export function drawGrid(
  canvas: HTMLCanvasElement,
  title: string,
  copies: ShareCopy[],
  footer: string,
): string[] {
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const ctx = canvas.getContext("2d");
  if (!ctx) return [];
  const drawn: string[] = [];
  const text = (value: string): string => {
    if (value) drawn.push(value);
    return value;
  };
  const world = WORLDS.night as World;
  backdrop(ctx, world, false);
  ctx.textBaseline = "top";
  ctx.fillStyle = world.text;
  ctx.font = `900 72px ${FONT}`;
  ctx.fillText(text(title), PAD, 96);
  const items = copies.slice(0, 14);
  const rows = Math.max(1, Math.ceil(items.length / 2));
  const top = 220;
  const gap = 16;
  const height = Math.min(220, (HEIGHT - top - 170 - gap * (rows - 1)) / rows);
  const width = (INNER - gap) / 2;
  items.forEach((copy, index) => {
    const x = PAD + (index % 2) * (width + gap);
    const y = top + Math.floor(index / 2) * (height + gap);
    ctx.fillStyle = alpha(copy.world.background, 0.92);
    ctx.beginPath();
    ctx.roundRect(x, y, width, height, 24);
    ctx.fill();
    if (copy.world.background === world.background) {
      // A tile in the grid's own world would vanish into it: lift it and give it an edge.
      ctx.fillStyle = "rgba(255, 255, 255, 0.08)";
      ctx.fill();
      ctx.strokeStyle = alpha(copy.world.text, 0.28);
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    ctx.fillStyle = copy.world.text;
    const pad = Math.min(24, height * 0.14);
    ctx.font = `500 ${String(Math.min(28, height * 0.2))}px ${FONT}`;
    const head = lines(ctx, text(copy.headline), width - pad * 2, 2);
    head.forEach((line, row) => {
      ctx.fillText(line, x + pad, y + pad + row * Math.min(34, height * 0.24));
    });
    ctx.font = `900 ${String(Math.min(52, height * 0.34))}px ${FONT}`;
    ctx.textBaseline = "bottom";
    ctx.fillText(
      text(`${copy.value} ${copy.unit}`.trim()),
      x + pad,
      y + height - pad,
    );
    ctx.textBaseline = "top";
  });
  footerText(ctx, world, footer, text);
  return drawn;
}

export const toBlob = (canvas: HTMLCanvasElement): Promise<Blob> =>
  new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error("The image could not be created."));
    }, "image/png");
  });
