import type { StoryCard } from "./types.js";
import { displayContext, displayUnit, displayValue, number } from "./visuals.js";

/** Share images are drawn on a canvas in the browser; nothing is uploaded anywhere. */
export const WIDTH = 1080;
export const HEIGHT = 1350;

export interface Palette {
  background: string;
  text: string;
  muted: string;
  accent: string;
}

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
): ShareCopy {
  const ranking = rowsOf(card.fact?.details.ranking);
  const ranked = !card.data && ranking.length > 0;
  const rows = card.data
    ? rowsOf(card.data)
    : ranked
      ? ranking
      : rowsOf(card.fact?.details.monthly);
  const base = {
    value: card.fact ? displayValue(card, language) : "",
    unit: card.fact ? displayUnit(card) : "",
    context: displayContext(card),
    ranked,
  };
  if (names || !card.fact) return { ...base, headline: card.headline, rows };
  const share = card.share;
  return {
    ...base,
    headline:
      share?.headline ??
      CATEGORY_TITLES[card.category ?? ""] ??
      "An insight from this year",
    rows: ranked
      ? rows.map((row, index) => ({
          label: share?.rows[index] ?? `Item ${String(index + 1)}`,
          value: row.value,
        }))
      : rows,
  };
}

/** Story surfaces use the brand colours (styles.ts), so the image matches the player. */
export const BRAND: Palette = {
  background: "#14213d",
  text: "#fff6e9",
  muted: "rgba(255, 246, 233, 0.75)",
  accent: "#ffb627",
};

const FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';

/** Word-wrap within a width; returns the lines it drew. */
function wrap(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  width: number,
  lineHeight: number,
  maxLines: number,
): number {
  const words = text.split(/\s+/).filter(Boolean);
  let line = "";
  let lines = 0;
  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (ctx.measureText(next).width > width && line) {
      if (lines === maxLines - 1) break;
      ctx.fillText(line, x, y + lines * lineHeight);
      lines += 1;
      line = word;
    } else line = next;
  }
  if (line) {
    ctx.fillText(line, x, y + lines * lineHeight);
    lines += 1;
  }
  return lines;
}

/** Draw one card; returns every string drawn, used as the preview's alt text. */
export function drawCard(
  canvas: HTMLCanvasElement,
  copy: ShareCopy,
  colors: Palette,
  footer: string,
  language: string,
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
  ctx.fillStyle = colors.background;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);
  ctx.fillStyle = colors.accent;
  ctx.fillRect(0, 0, WIDTH, 16);
  ctx.textBaseline = "top";
  ctx.fillStyle = colors.text;
  ctx.font = `700 64px ${FONT}`;
  const headlineLines = wrap(ctx, text(copy.headline), 80, 110, 920, 78, 3);
  let y = 110 + headlineLines * 78 + 60;
  if (copy.value) {
    ctx.fillStyle = colors.accent;
    ctx.font = `800 150px ${FONT}`;
    ctx.fillText(text(copy.value), 80, y);
    const width = ctx.measureText(copy.value).width;
    ctx.fillStyle = colors.muted;
    ctx.font = `500 52px ${FONT}`;
    ctx.fillText(text(copy.unit), 80 + width + 24, y + 80);
    y += 190;
  }
  if (copy.context) {
    ctx.fillStyle = colors.muted;
    ctx.font = `400 38px ${FONT}`;
    ctx.fillText(text(copy.context), 80, y);
    y += 70;
  }
  const rows = copy.ranked ? copy.rows.slice(0, 5) : copy.rows.slice(0, 24);
  if (rows.length) {
    const max = Math.max(...rows.map((row) => Math.abs(row.value)), 1);
    if (copy.ranked) {
      for (const row of rows) {
        ctx.fillStyle = colors.text;
        ctx.font = `500 40px ${FONT}`;
        ctx.fillText(text(row.label), 80, y);
        const value = text(number(row.value, language));
        ctx.textAlign = "right";
        ctx.fillText(value, 1000, y);
        ctx.textAlign = "left";
        ctx.fillStyle = colors.accent;
        ctx.fillRect(80, y + 54, (Math.abs(row.value) / max) * 920, 12);
        y += 110;
      }
    } else {
      const area = HEIGHT - 170 - y;
      const gap = 8;
      const width = (920 - gap * (rows.length - 1)) / rows.length;
      rows.forEach((row, index) => {
        const height = Math.max(4, (Math.abs(row.value) / max) * (area - 50));
        const x = 80 + index * (width + gap);
        ctx.fillStyle = colors.accent;
        ctx.fillRect(x, y + area - 50 - height, width, height);
        if (rows.length <= 12) {
          ctx.fillStyle = colors.muted;
          ctx.font = `400 28px ${FONT}`;
          ctx.textAlign = "center";
          const label = /^\d{4}-\d{2}$/.test(row.label)
            ? row.label.slice(-2)
            : row.label;
          ctx.fillText(text(label), x + width / 2, y + area - 36);
          ctx.textAlign = "left";
        }
      });
    }
  }
  ctx.fillStyle = colors.muted;
  ctx.font = `500 34px ${FONT}`;
  ctx.fillText(text(footer), 80, HEIGHT - 90);
  return drawn;
}

/** A grid of every story card's headline and value. */
export function drawGrid(
  canvas: HTMLCanvasElement,
  title: string,
  copies: ShareCopy[],
  colors: Palette,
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
  ctx.fillStyle = colors.background;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);
  ctx.fillStyle = colors.accent;
  ctx.fillRect(0, 0, WIDTH, 16);
  ctx.textBaseline = "top";
  ctx.fillStyle = colors.text;
  ctx.font = `700 60px ${FONT}`;
  ctx.fillText(text(title), 80, 90);
  const items = copies.slice(0, 14);
  const rows = Math.max(1, Math.ceil(items.length / 2));
  const top = 200;
  const height = Math.min(210, (HEIGHT - top - 150) / rows);
  items.forEach((copy, index) => {
    const x = 80 + (index % 2) * 470;
    const y = top + Math.floor(index / 2) * height;
    ctx.fillStyle = colors.accent;
    ctx.font = `800 ${String(Math.min(56, height * 0.42))}px ${FONT}`;
    ctx.fillText(text(`${copy.value} ${copy.unit}`.trim()), x, y);
    ctx.fillStyle = colors.text;
    ctx.font = `500 ${String(Math.min(30, height * 0.22))}px ${FONT}`;
    wrap(ctx, text(copy.headline), x, y + Math.min(66, height * 0.5), 430, Math.min(36, height * 0.26), 2);
  });
  ctx.fillStyle = colors.muted;
  ctx.font = `500 34px ${FONT}`;
  ctx.fillText(text(footer), 80, HEIGHT - 90);
  return drawn;
}

export const toBlob = (canvas: HTMLCanvasElement): Promise<Blob> =>
  new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error("The image could not be created."));
    }, "image/png");
  });
