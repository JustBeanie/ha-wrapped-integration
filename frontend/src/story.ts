import {
  LitElement,
  css,
  html,
  nothing,
  type PropertyValues,
  type TemplateResult,
} from "lit";
import { brand } from "./styles.js";
import { visual } from "./visuals.js";
import type { StoryCard } from "./types.js";
import type { WrappedShare } from "./share-dialog.js";

/** One focusable story shared by the panel and inline dashboard card. */
export class WrappedStory extends LitElement {
  static override properties = {
    cards: { attribute: false },
    language: { type: String },
    reducedMotion: { type: Boolean },
    suspended: { type: Boolean },
    _index: { state: true },
    _playing: { state: true },
    _systemReduced: { state: true },
  };
  static override styles = [
    brand,
    css`
      :host {
        display: block;
        color: var(--wrapped-cream);
        font-family: var(
          --paper-font-body1_-_font-family,
          "Segoe UI",
          sans-serif
        );
      }
      * {
        box-sizing: border-box;
      }
      .no-cards {
        color: var(--primary-text-color, var(--wrapped-ink));
        font-size: 16px;
        line-height: 1.5;
      }
      ::selection {
        background: var(--wrapped-gold);
        color: var(--wrapped-ink);
      }
      .surface {
        background: var(--wrapped-ink);
        border-radius: 24px;
        padding: clamp(22px, 5vw, 56px);
        min-height: 440px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        position: relative;
        touch-action: pan-y;
        overflow-wrap: anywhere;
      }
      .surface.ribbon {
        background: var(--wrapped-ribbon);
        color: var(--wrapped-ink);
      }
      .surface.gold {
        background: var(--wrapped-gold);
        color: var(--wrapped-ink);
      }
      .position {
        display: flex;
        gap: 12px;
        align-items: center;
        margin: 0 0 12px;
        font-size: 14px;
        color: var(--primary-text-color, #14213d);
      }
      .position span {
        flex: 0 0 auto;
        white-space: nowrap;
      }
      progress {
        flex: 1;
        width: auto;
        height: 5px;
        accent-color: var(--wrapped-knot);
        border: 0;
        appearance: none;
        background: var(--divider-color, #a4a9b2);
      }
      progress::-webkit-progress-bar {
        background: var(--divider-color, #a4a9b2);
      }
      progress::-webkit-progress-value {
        background: var(--wrapped-knot);
      }
      progress::-moz-progress-bar {
        background: var(--wrapped-knot);
      }
      h2 {
        font-size: clamp(27px, 4vw, 52px);
        line-height: 1.12;
        font-weight: 800;
        margin: 0 0 24px;
        max-width: 18ch;
        text-wrap: balance;
      }
      .metric {
        font-size: clamp(48px, 9vw, 96px);
        line-height: 1.05;
        font-weight: 800;
        margin: 4px 0 20px;
        font-variant-numeric: tabular-nums;
      }
      .metric span {
        /* The unit inherits a 48px minimum metric size: .35em is at least 16.8px. */
        --slop-allow: tiny-body-text;
        font-size: 0.35em;
        font-weight: 600;
      }
      .chart-total {
        font-size: 36px;
        font-weight: 800;
        margin: 0;
        font-variant-numeric: tabular-nums;
      }
      .copy,
      .detail {
        font-size: 16px;
        line-height: 1.5;
        margin: 8px 0 0;
        max-width: 60ch;
      }
      .coverage {
        margin-top: 32px;
        font-size: 13px;
        line-height: 1.5;
        max-width: 65ch;
      }
      .controls {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 16px;
        color: var(--primary-text-color, #14213d);
      }
      button {
        font: inherit;
        border: 1px solid var(--divider-color, #b4b6be);
        border-radius: 8px;
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color, #14213d);
        padding: 11px 15px;
        min-height: 44px;
        cursor: pointer;
      }
      button:hover {
        border-color: currentColor;
      }
      button:disabled {
        opacity: 0.5;
        cursor: default;
      }
      button:focus-visible,
      summary:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      .motion {
        display: flex;
        align-items: center;
        gap: 7px;
        margin-left: auto;
        font-size: 13px;
        min-height: 44px;
      }
      input {
        accent-color: var(--wrapped-knot);
        width: 18px;
        height: 18px;
      }
      .comparison {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 24px;
      }
      .comparison span {
        display: block;
        margin-bottom: 8px;
        font-size: 15px;
      }
      .comparison strong {
        font-size: clamp(24px, 5vw, 48px);
        font-variant-numeric: tabular-nums;
      }
      .ranking {
        padding: 0;
        list-style-position: inside;
        margin: 0;
      }
      .ranking li {
        padding: 12px 0;
        display: flex;
        gap: 18px;
        justify-content: space-between;
        border-bottom: 1px solid currentColor;
        line-height: 1.4;
      }
      .ranking strong {
        white-space: nowrap;
        font-variant-numeric: tabular-nums;
      }
      .summary {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
        gap: 16px 24px;
      }
      .summary-item {
        background: transparent;
        color: inherit;
        border: 0;
        border-radius: 0;
        border-bottom: 1px solid currentColor;
        padding: 12px 0;
        text-align: left;
      }
      .summary-item span {
        display: block;
        font-size: 14px;
        line-height: 1.5;
      }
      .summary-item strong {
        display: block;
        font-size: 26px;
        margin-top: 6px;
      }
      .bars {
        height: 180px;
        display: flex;
        align-items: stretch;
        gap: 5px;
        margin: 18px 0;
      }
      .bar-column {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        text-align: center;
      }
      .bar {
        height: var(--height);
        background: currentColor;
        min-height: 1px;
      }
      .bar-column span {
        font-size: 11px;
        line-height: 1.4;
        padding-top: 7px;
        overflow: hidden;
      }
      .heat {
        height: 64px;
      }
      .heat .bar {
        height: 32px;
        opacity: var(--strength);
      }
      .clock {
        max-width: 260px;
        margin: 0 auto;
      }
      svg {
        width: 100%;
        display: block;
      }
      svg text {
        fill: currentColor;
        font: 12px sans-serif;
      }
      .archetype-mark {
        width: 80px;
        margin-bottom: 16px;
      }
      details {
        margin-top: 16px;
        font-size: 14px;
      }
      summary {
        cursor: pointer;
        padding: 8px 0;
      }
      table {
        width: 100%;
        border-collapse: collapse;
      }
      th,
      td {
        text-align: left;
        padding: 8px 0;
        border-bottom: 1px solid currentColor;
      }
      td {
        text-align: right;
      }
      @media (max-width: 480px) {
        .surface {
          min-height: 400px;
          border-radius: 16px;
        }
        .motion {
          margin-left: 0;
        }
        .summary {
          grid-template-columns: 1fr 1fr;
        }
      }
      @media (prefers-reduced-motion: reduce) {
        * {
          scroll-behavior: auto;
        }
      }
    `,
  ];
  cards: StoryCard[] = [];
  language = "en";
  reducedMotion = false;
  suspended = false;
  private _index = 0;
  private _playing = false;
  private _systemReduced = false;
  private _timer: ReturnType<typeof setTimeout> | undefined;
  private _hold: ReturnType<typeof setTimeout> | undefined;
  private _held = false;
  private _resume = false;
  private _down: { x: number; y: number } | undefined;
  private _media: MediaQueryList | undefined;
  private _motionChanged = (event: MediaQueryListEvent): void => {
    this._systemReduced = event.matches;
  };
  override connectedCallback(): void {
    super.connectedCallback();
    this.setAttribute("tabindex", "0");
    this.setAttribute("role", "region");
    this.setAttribute("aria-label", "Wrapped story");
    this.addEventListener("keydown", this._key);
    this._media = matchMedia("(prefers-reduced-motion: reduce)");
    this._systemReduced = this._media.matches;
    this._media.addEventListener("change", this._motionChanged);
  }
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this.removeEventListener("keydown", this._key);
    this._media?.removeEventListener("change", this._motionChanged);
    clearTimeout(this._timer);
    clearTimeout(this._hold);
    this._playing = false;
  }
  protected override updated(changed: PropertyValues<this>): void {
    if (changed.has("cards")) {
      this._index = 0;
      this._playing = false;
    }
    clearTimeout(this._timer);
    if (this.reducedMotion || this._systemReduced || this.suspended)
      this._playing = false;
    if (this._playing && this._index < this.cards.length - 1)
      this._timer = setTimeout(() => {
        this._advance(1);
      }, 6000);
  }
  private _advance(delta: number): void {
    this._index = Math.max(
      0,
      Math.min(this.cards.length - 1, this._index + delta),
    );
    if (this._index === this.cards.length - 1) this._playing = false;
  }
  private _key = (event: KeyboardEvent): void => {
    const path = event.composedPath();
    // Keys inside the open share dialog belong to the dialog, not the story.
    if (path.some((item) => item instanceof HTMLDialogElement)) return;
    const origin = path[0];
    if (
      origin instanceof HTMLInputElement ||
      origin instanceof HTMLSelectElement ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey
    )
      return;
    if (event.key === "ArrowRight") {
      event.preventDefault();
      this._advance(1);
    }
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      this._advance(-1);
    }
    if (event.key === " " && !(origin instanceof HTMLButtonElement)) {
      event.preventDefault();
      this._toggle();
    }
  };
  private _toggle(): void {
    if (this.reducedMotion || this._systemReduced) return;
    if (this._index === this.cards.length - 1) this._index = 0;
    this._playing = !this._playing;
  }
  private _pointerDown(event: PointerEvent): void {
    if (
      event
        .composedPath()
        .some(
          (item) =>
            item instanceof HTMLElement &&
            ["BUTTON", "SUMMARY"].includes(item.tagName),
        )
    )
      return;
    this._down = { x: event.clientX, y: event.clientY };
    this._held = false;
    this._resume = this._playing;
    this._hold = setTimeout(() => {
      this._held = true;
      this._playing = false;
    }, 250);
  }
  private _pointerUp(event: PointerEvent): void {
    clearTimeout(this._hold);
    if (!this._down) return;
    const dx = event.clientX - this._down.x,
      dy = event.clientY - this._down.y;
    this._down = undefined;
    if (this._held) {
      this._playing = this._resume;
      return;
    }
    if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 30) return;
    if (Math.abs(dx) > 40) {
      this._advance(dx < 0 ? 1 : -1);
      return;
    }
    const bounds =
      event.currentTarget instanceof HTMLElement
        ? event.currentTarget.getBoundingClientRect()
        : null;
    this._advance(
      bounds && event.clientX - bounds.left < bounds.width / 3 ? -1 : 1,
    );
  }
  protected override render(): TemplateResult {
    const card = this.cards[this._index];
    if (!card)
      return html`<p class="no-cards">
        No story cards are available for this period.
      </p>`;
    const fraction = card.fact?.coverage.fraction;
    const tone =
      card.visual === "intro" || card.visual === "outro"
        ? "ribbon"
        : card.visual === "archetype"
          ? "gold"
          : "";
    return html`<div class="position">
        <span aria-live="polite"
          >${this._index + 1} / ${this.cards.length}</span
        >
        <progress
          aria-label="Story position"
          max=${this.cards.length}
          value=${this._index + 1}
        ></progress>
      </div>
      <article
        class="surface ${tone}"
        @pointerdown=${(e: PointerEvent) => {
          this._pointerDown(e);
        }}
        @pointerup=${(e: PointerEvent) => {
          this._pointerUp(e);
        }}
        @pointercancel=${() => {
          clearTimeout(this._hold);
          this._down = undefined;
          this._playing = this._resume;
        }}
      >
        <h2>${card.headline}</h2>
        ${visual(card, this.cards, this.language, (id) => {
          this._index = Math.max(
            0,
            this.cards.findIndex((item) => item.id === id),
          );
        })}
        ${card.subline && (!card.fact || card.narrated) ? html`<p class="copy">${card.subline}</p>` : nothing}
        ${
          card.fact
            ? html`<footer class="coverage">
                ${fraction === null ? "Historical completeness unknown." : `${String(Math.round((fraction ?? 0) * 100))}% of period hours recorded.`}
                ${card.fact.coverage.note}
                ${typeof card.fact.details.method === "string" ? html`<br />${card.fact.details.method}` : nothing}
              </footer>`
            : nothing
        }
      </article>
      <nav class="controls" aria-label="Story navigation">
        <button
          @click=${() => {
            this._advance(-1);
          }}
          ?disabled=${this._index === 0}
        >
          Previous
        </button>
        <button
          @click=${() => {
            this._toggle();
          }}
          ?disabled=${this.reducedMotion || this._systemReduced}
        >
          ${this._playing ? "Pause" : "Play story"}
        </button>
        <button
          @click=${() => {
            this._advance(1);
          }}
          ?disabled=${this._index >= this.cards.length - 1}
        >
          Next
        </button>
        <button
          @click=${async () => {
            this._playing = false;
            const dialog =
              this.renderRoot.querySelector<WrappedShare>("ha-wrapped-share");
            await dialog?.open(card);
          }}
        >
          Share image
        </button>
        <label class="motion"
          ><input
            type="checkbox"
            .checked=${this.reducedMotion || this._systemReduced}
            ?disabled=${this._systemReduced}
            @change=${(e: Event) => {
              this.reducedMotion = (e.target as HTMLInputElement).checked;
            }}
          />Reduced motion</label
        >
      </nav>
      <ha-wrapped-share
        .cards=${this.cards}
        language=${this.language}
      ></ha-wrapped-share>`;
  }
}
