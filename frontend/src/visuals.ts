import { html, svg, nothing, type TemplateResult } from "lit";
import { styleMap } from "lit/directives/style-map.js";
import type { StoryCard } from "./types.js";

/** Whole numbers from 100 up, one decimal from 10, two below: the same as the server. */
export const number = (value: number, language = "en"): string =>
  new Intl.NumberFormat(language, {
    maximumFractionDigits:
      Math.abs(value) >= 100 ? 0 : Math.abs(value) >= 10 ? 1 : 2,
    notation: Math.abs(value) >= 10000 ? "compact" : "standard",
  }).format(value);

export const displayValue = (card: StoryCard, language = "en"): string =>
  card.display_value ?? (card.fact ? number(card.fact.value, language) : "");

export const displayUnit = (card: StoryCard): string =>
  card.display_unit ??
  (card.fact?.unit === "count" ? "" : (card.fact?.unit ?? ""));

export const displayContext = (card: StoryCard): string =>
  card.fact?.unit === "minutes after midnight"
    ? `Home time · ${card.fact.period.timezone}`
    : "";

const dataRows = (value: unknown): { label: string; value: number }[] => {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item: unknown) => {
    if (
      typeof item !== "object" ||
      item === null ||
      !("label" in item) ||
      !("value" in item) ||
      typeof item.label !== "string" ||
      typeof item.value !== "number" ||
      !Number.isFinite(item.value)
    )
      return [];
    return [{ label: item.label, value: item.value }];
  });
};

const valueTable = (
  rows: { label: string; value: number }[],
  unit: string,
  language: string,
): TemplateResult =>
  html`<details class="data-table">
    <summary>Chart values</summary>
    <table>
      <thead>
        <tr>
          <th>Period</th>
          <th>Value</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(
          (row) =>
            html`<tr>
              <th>${row.label}</th>
              <td>${number(row.value, language)} ${unit}</td>
            </tr>`,
        )}
      </tbody>
    </table>
  </details>`;

/** The same window a year earlier, only when the server judged the comparison valid. */
export function yearEarlier(card: StoryCard, language = "en"): string {
  const fact = card.fact;
  if (fact?.details.comparison_valid !== true || fact.comparison === null)
    return "";
  const unit = displayUnit(card);
  const prior = `${number(fact.comparison, language)} ${unit}`.trim();
  const low = fact.details.comparison_minimum;
  if (typeof low === "number")
    return `A year earlier: low ${number(low, language)} ${unit}, high ${prior}.`;
  // A percentage of a temperature means nothing, and nothing can grow from zero.
  if (unit === "°C" || fact.comparison <= 0) return `A year earlier: ${prior}.`;
  const change = Math.round((fact.value / fact.comparison - 1) * 100);
  const words =
    change === 0
      ? "about the same"
      : `${number(Math.abs(change), language)}% ${change < 0 ? "less" : "more"} this time`;
  return `A year earlier: ${prior}, so ${words}.`;
}

export function visual(
  card: StoryCard,
  cards: StoryCard[],
  language: string,
  jump: (id: string) => void,
): TemplateResult | typeof nothing {
  const fact = card.fact;
  const unit = displayUnit(card);
  const rows = dataRows(
    card.data ?? fact?.details.ranking ?? fact?.details.monthly,
  );
  if (card.visual === "summary_grid") {
    return html`<div class="summary">
      ${cards
        .filter((item) => card.card_ids?.includes(item.id))
        .map(
          (item) =>
            html`<button
              class="summary-item"
              @click=${() => {
                jump(item.id);
              }}
            >
              <span>${item.headline}</span>
              <strong
                >${displayValue(item, language)} ${displayUnit(item)}</strong
              >
              ${displayContext(item) ? html`<span>${displayContext(item)}</span>` : nothing}
            </button>`,
        )}
    </div>
    ${
      card.achievements?.length
        ? html`<ul class="achievements" aria-label="Achievements">
            ${card.achievements.map(
              (badge) =>
                html`<li title=${badge.subline} data-achievement=${badge.id}>
                  ${badge.headline}
                </li>`,
            )}
          </ul>`
        : nothing
    }`;
  }
  if (card.visual === "ranked_list" || card.visual === "zone_list") {
    return html`<ol class="ranking">
      ${rows
        .slice(0, card.visual === "ranked_list" ? 5 : rows.length)
        .map(
          (row) =>
            html`<li>
              <span>${row.label}</span
              ><strong>${number(row.value, language)} ${unit}</strong>
            </li>`,
        )}
    </ol>`;
  }
  if (["monthly_bars", "heat_strip", "clock"].includes(card.visual)) {
    if (!rows.length) return html`<p>No chart data for this period.</p>`;
    const max = Math.max(...rows.map((row) => Math.abs(row.value)), 1);
    if (card.visual === "clock") {
      return html`<div class="clock">
          ${svg`<svg viewBox="0 0 240 240" role="img" aria-label="Activity by hour; values below">
        ${rows.slice(0, 24).map((row, index) => {
          const angle = (index / 24) * Math.PI * 2 - Math.PI / 2;
          const radius = 54 + (Math.abs(row.value) / max) * 44;
          return svg`<line x1=${120 + Math.cos(angle) * 50} y1=${120 + Math.sin(angle) * 50}
            x2=${120 + Math.cos(angle) * radius} y2=${120 + Math.sin(angle) * radius} stroke="currentColor" stroke-width="7"><title>${row.label}: ${row.value}</title></line>`;
        })}<text x="120" y="21" text-anchor="middle">00</text><text x="220" y="125" text-anchor="middle">06</text>
        <text x="120" y="230" text-anchor="middle">12</text><text x="20" y="125" text-anchor="middle">18</text></svg>`}
        </div>
        ${valueTable(rows, unit, language)}`;
    }
    return html`${fact && card.visual === "monthly_bars" ? html`<p class="chart-total">${number(fact.value, language)} ${unit}</p>` : nothing}
      <div
        class="bars ${card.visual === "heat_strip" ? "heat" : ""}"
        aria-hidden="true"
      >
        ${rows.map(
          (row) =>
            html`<div class="bar-column">
              <div
                class="bar"
                style=${styleMap({
                  "--height": `${String((Math.abs(row.value) / max) * 100)}%`,
                  "--strength": String(
                    0.15 + (Math.abs(row.value) / max) * 0.85,
                  ),
                })}
              ></div>
              <span
                >${row.label.match(/^\d{4}-\d{2}$/) ? row.label.slice(-2) : row.label}</span
              >
            </div>`,
        )}
      </div>
      ${valueTable(rows, unit, language)}`;
  }
  if (card.visual === "comparison" && fact) {
    const low = fact.details.minimum;
    const other = typeof low === "number" ? low : fact.comparison;
    return html`<div class="comparison">
        <div>
          <span>${typeof low === "number" ? "Low" : "Previous period"}</span>
          <strong
            >${other === null ? "Unavailable" : number(other, language)}
            ${unit}</strong
          >
        </div>
        <div>
          <span>${typeof low === "number" ? "High" : "This period"}</span
          ><strong>${number(fact.value, language)} ${unit}</strong>
        </div>
      </div>
      ${typeof fact.details.maximum_date === "string" && typeof fact.details.minimum_date === "string" ? html`<p class="detail">High on ${fact.details.maximum_date}; low on ${fact.details.minimum_date}.</p>` : nothing}`;
  }
  if (fact)
    return html`<p class="metric">
        <span class="value">${displayValue(card, language)}</span>
        <span class="unit">${unit}</span>
      </p>
      ${displayContext(card) ? html`<p class="detail">${displayContext(card)}</p>` : nothing}`;
  if (card.visual === "archetype")
    return html`<div class="archetype-mark" aria-hidden="true">
      ${svg`<svg viewBox="0 0 80 80"><path d="M40 4 47 33 76 40 47 47 40 76 33 47 4 40 33 33Z" fill="currentColor"/></svg>`}
    </div>`;
  return nothing;
}
