import {
  LitElement,
  html,
  nothing,
  type PropertyValues,
  type TemplateResult,
} from "lit";
import { keyed } from "lit/directives/keyed.js";
import { storyStyles } from "./story-styles.js";
import type { WrappedStoryControls } from "./story-controls.js";
import { displayUnit, displayValue, visual, yearEarlier } from "./visuals.js";
import type { SaveToMedia, StoryCard } from "./types.js";
import {
  archetypeKicker,
  confettiColors,
  introYear,
  worldName,
  worldOf,
} from "./worlds.js";
import { styleMap } from "lit/directives/style-map.js";
import type { WrappedShare } from "./share-dialog.js";
import type { WrappedVideo } from "./video-dialog.js";
import { loadShareDialog, loadVideoDialog } from "./dialogs.js";

const ADVANCE_MS = 6000;
/** How long the personality card holds its blurred teaser before the reveal. */
const TEASE_MS = 1300;
/** The closing confetti burst: one shot, then the pieces are removed. */
const BURST_MS = 1500;
/** Fixed spread for the burst pieces, so every run looks the same and stays cheap. */
const CONFETTI = Array.from({ length: 28 }, (_, i) => {
  const angle = (i / 28) * Math.PI * 2 + (i % 3) * 0.35;
  const reach = 150 + ((i * 47) % 130);
  return {
    x: Math.round(Math.cos(angle) * reach * 1.4),
    y: Math.round(Math.sin(angle) * reach + 70),
    r: ((i * 137) % 540) - 270,
    w: 6 + (i % 3) * 3,
    h: i % 4 === 0 ? 6 + (i % 3) * 3 : 14,
    round: i % 4 === 0,
    delay: (i % 5) * 30,
  };
});
const READ_ALOUD_KEY = "ha-wrapped-read-aloud";

/** The browser's own speech engine; nothing leaves the device and no HA service is called. */
const speech = (): SpeechSynthesis | undefined =>
  typeof speechSynthesis !== "undefined" &&
  typeof SpeechSynthesisUtterance !== "undefined"
    ? speechSynthesis
    : undefined;

const storedReadAloud = (): boolean => {
  try {
    return localStorage.getItem(READ_ALOUD_KEY) === "1";
  } catch {
    return false;
  }
};
const COUNT_MS = 900;
/** The state that decides when the story advances; nothing else may restart the timer. */
const PLAYBACK = [
  "cards",
  "suspended",
  "controls",
  "autoplay",
  "reducedMotion",
  "_systemReduced",
  "_index",
  "_playing",
  "_teasing",
  "_menu",
  "_away",
  "_guess",
  "_reading",
];

/** A slider from zero to roughly three times the real value, on a round scale. */
export function guessRange(value: number): {
  max: number;
  step: number;
  start: number;
} {
  const target = Math.max(value * 3, 1);
  const power = 10 ** Math.floor(Math.log10(target));
  const max =
    ([1, 2, 2.5, 5, 10].find((f) => f * power >= target) ?? 10) * power;
  const step = max >= 100 ? max / 100 : max / 50;
  return { max, step, start: Math.round(max / 2 / step) * step };
}
const number = (value: number, language: string, step: number): string =>
  new Intl.NumberFormat(language, {
    maximumFractionDigits: step < 1 ? 1 : 0,
  }).format(value);

/** One focusable story shared by the panel and inline dashboard card. */
export class WrappedStory extends LitElement {
  static override properties = {
    cards: { attribute: false },
    language: { type: String },
    reducedMotion: { type: Boolean },
    suspended: { type: Boolean },
    controls: { type: String },
    autoplay: { type: Boolean },
    saveMedia: { attribute: false },
    start: { attribute: false },
    _index: { state: true },
    _teasing: { state: true },
    _burst: { state: true },
    _playing: { state: true },
    _systemReduced: { state: true },
    _menu: { state: true },
    _away: { state: true },
    _guess: { state: true },
    _guessed: { state: true },
    _reading: { state: true },
    _stale: { state: true },
  };
  static override styles = storyStyles;
  cards: StoryCard[] = [];
  language = "en";
  reducedMotion = false;
  suspended = false;
  controls: "playback" | "none" = "playback";
  autoplay = false;
  /** Offered in the share dialog when the recap can be saved to the Media panel. */
  saveMedia: SaveToMedia | undefined;
  /** The id of the card to open at, from a `#card=<id>` link; unknown ids open at card 1. */
  start: string | undefined;
  private _index = 0;
  private _playing = false;
  private _systemReduced = false;
  private _menu = false;
  /** The one card per story that asks for a guess, and where that stands. */
  private _guess: "pending" | "revealed" | "skipped" = "pending";
  private _guessed = 0;
  private _guessResume = false;
  /** Read aloud: off by default, remembered on this device. */
  private _reading = storedReadAloud();
  private _spoken = "";
  private _utterance: SpeechSynthesisUtterance | undefined;
  /** Auto-advance that came due while a card was still being read. */
  private _afterSpeech: (() => void) | undefined;
  /** A dialog's code could not be loaded, most likely because the page predates an update. */
  private _stale = false;
  private _direction = 1;
  private _shown = -1;
  /** The card whose entrance effects (teaser, burst) were last set up. */
  private _staged = -1;
  private _teasing = false;
  private _burst = false;
  private _teaseTimer: ReturnType<typeof setTimeout> | undefined;
  private _burstTimer: ReturnType<typeof setTimeout> | undefined;
  private _timer: ReturnType<typeof setTimeout> | undefined;
  private _hold: ReturnType<typeof setTimeout> | undefined;
  private _count = 0;
  /** Focus sits in the card about to be replaced, so the story has to take it over. */
  private _refocus = false;
  private _held = false;
  private _resume = false;
  private _down: { x: number; y: number } | undefined;
  /** Out of sight: the tab is hidden or the card is scrolled off screen. */
  private _away = false;
  private _offscreen = false;
  /** Bumped on each return to sight, so the progress segment restarts with the timer. */
  private _sighted = 0;
  private _observer: IntersectionObserver | undefined;
  private _sight = (): void => {
    const away = document.hidden || this._offscreen;
    if (away === this._away) return;
    if (!away) this._sighted += 1;
    this._away = away;
  };
  private _media: MediaQueryList | undefined;
  private _motionChanged = (event: MediaQueryListEvent): void => {
    this._systemReduced = event.matches;
  };
  private _outside = (event: PointerEvent): void => {
    if (this._menu && !event.composedPath().includes(this)) this._menu = false;
  };
  private get _still(): boolean {
    return this.reducedMotion || this._systemReduced;
  }
  override connectedCallback(): void {
    super.connectedCallback();
    this.setAttribute("tabindex", "0");
    this.setAttribute("role", "region");
    this.setAttribute("aria-label", "Wrapped story");
    this.addEventListener("keydown", this._key);
    document.addEventListener("pointerdown", this._outside);
    this._media = matchMedia("(prefers-reduced-motion: reduce)");
    this._systemReduced = this._media.matches;
    this._media.addEventListener("change", this._motionChanged);
    document.addEventListener("visibilitychange", this._visibility);
    document.addEventListener("visibilitychange", this._sight);
    if (typeof IntersectionObserver === "function") {
      this._observer = new IntersectionObserver((entries) => {
        const entry = entries[entries.length - 1];
        if (!entry) return;
        this._offscreen = !entry.isIntersecting;
        this._sight();
      });
      this._observer.observe(this);
    }
    this._sight();
  }
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this.removeEventListener("keydown", this._key);
    document.removeEventListener("pointerdown", this._outside);
    this._media?.removeEventListener("change", this._motionChanged);
    document.removeEventListener("visibilitychange", this._visibility);
    this._afterSpeech = undefined;
    this._silence();
    document.removeEventListener("visibilitychange", this._sight);
    this._observer?.disconnect();
    this._observer = undefined;
    this._offscreen = false;
    clearTimeout(this._timer);
    clearTimeout(this._hold);
    this._down = undefined;
    cancelAnimationFrame(this._count);
    this._playing = false;
    this._stopEffects();
  }
  protected override willUpdate(changed: PropertyValues<this>): void {
    // The pressed card is about to be replaced; its release may never arrive.
    if (changed.has("cards") || this._shown !== this._index) this._cancelPress();
    if (changed.has("cards")) {
      this._index = this._startIndex();
      this._playing = this.autoplay;
      this._shown = -1;
      this._guess = "pending";
      this._guessResume = false;
      const card = this._guessCard();
      if (card) this._guessed = guessRange(card.fact?.value ?? 0).start;
    } else {
      if (changed.has("autoplay")) this._playing = this.autoplay;
      if (changed.has("start") && this.start !== undefined)
        this._go(this._startIndex());
    }
    if (changed.has("cards")) this._staged = -1;
    if (this._still) this._stopEffects();
    else if (this._staged !== this._index && this.isConnected) {
      this._staged = this._index;
      this._startEffects();
    }
    if (changed.has("cards") || this._shown !== this._index)
      this._refocus = Boolean(
        this.shadowRoot?.activeElement?.closest(".surface"),
      );
  }
  /**
   * Entrance effects for the card just shown: a blurred teaser before the personality
   * reveal and a one-shot burst on the closing summary. Both are motion only, so Reduced
   * motion skips them; the teaser also runs in autoplay, since it ends by itself and only
   * holds the advance timer for its own length.
   */
  private _startEffects(): void {
    this._stopEffects();
    const card = this.cards[this._index];
    if (!card) return;
    if (card.visual === "archetype") {
      this._teasing = true;
      this._teaseTimer = setTimeout(() => {
        this._teasing = false;
      }, TEASE_MS);
    }
    if (
      this._index === this._lastSummary() &&
      !document.hidden &&
      !matchMedia("(forced-colors: active)").matches
    ) {
      this._burst = true;
      this._burstTimer = setTimeout(() => {
        this._burst = false;
      }, BURST_MS);
    }
  }
  private _stopEffects(): void {
    clearTimeout(this._teaseTimer);
    clearTimeout(this._burstTimer);
    this._teasing = false;
    this._burst = false;
  }
  private _lastSummary(): number {
    for (let i = this.cards.length - 1; i >= 0; i -= 1)
      if (this.cards[i]?.visual === "summary_grid") return i;
    return -1;
  }
  /** Skip the teaser straight to the reveal; true when there was one to skip. */
  private _reveal(): boolean {
    if (!this._teasing) return false;
    clearTimeout(this._teaseTimer);
    this._teasing = false;
    return true;
  }
  private _startIndex(): number {
    return Math.max(
      0,
      this.cards.findIndex((card) => card.id === this.start),
    );
  }
  private _visibility = (): void => {
    if (document.hidden) this._silence();
  };
  /** Read aloud is offered only with playback controls and a speech engine. */
  private get _canRead(): boolean {
    return !!speech() && this.controls !== "none" && !this.autoplay;
  }
  /** The words the current card shows, as they are shown; hidden guesses stay hidden. */
  private _speechText(card: StoryCard): string {
    const parts = [card.headline];
    if (card.fact && !this._guessing(card))
      parts.push(`${displayValue(card, this.language)} ${displayUnit(card)}`);
    if (card.fun && !card.narrated) parts.push(card.fun);
    if (card.subline && (!card.fact || card.narrated)) parts.push(card.subline);
    return parts
      .map((part) => part.trim())
      .filter(Boolean)
      .map((part) => (/[.!?…:]$/.test(part) ? part : `${part}.`))
      .join(" ");
  }
  /** Stop reading; an advance that was waiting on the speech goes ahead. */
  private _silence(): void {
    this._spoken = "";
    this._utterance = undefined;
    const pending = this._afterSpeech;
    this._afterSpeech = undefined;
    const synth = speech();
    if (synth && (synth.speaking || synth.pending || synth.paused))
      synth.cancel();
    pending?.();
  }
  /** Speak the current card when it (or what it shows) changes; stop when reading ends. */
  private _narrate(): void {
    const card = this.cards[this._index];
    const on =
      this._reading &&
      this._canRead &&
      !this.suspended &&
      this.isConnected &&
      !document.hidden &&
      !this._teasing &&
      card !== undefined;
    const key = on
      ? `${String(this._index)}:${String(this._guessing(card))}`
      : "";
    if (key === this._spoken) return;
    // A new card cancels whatever was being read, including a held advance.
    this._afterSpeech = undefined;
    this._silence();
    const synth = speech();
    if (!key || !card || !synth) return;
    this._spoken = key;
    const utterance = new SpeechSynthesisUtterance(this._speechText(card));
    utterance.lang = this.language || document.documentElement.lang || "en";
    const done = (): void => {
      if (this._utterance !== utterance) return;
      this._utterance = undefined;
      const pending = this._afterSpeech;
      this._afterSpeech = undefined;
      pending?.();
    };
    utterance.onend = done;
    utterance.onerror = done;
    this._utterance = utterance;
    if (synth.paused) synth.resume();
    synth.speak(utterance);
  }
  /** Run an auto-advance now, or once the card has been read, whichever is later. */
  private _whenRead(action: () => void): void {
    if (this._utterance) this._afterSpeech = action;
    else action();
  }
  private _setReading(on: boolean): void {
    this._reading = on;
    try {
      localStorage.setItem(READ_ALOUD_KEY, on ? "1" : "0");
    } catch {
      // Storage may be unavailable (private mode); the choice lasts this visit.
    }
  }
  protected override updated(changed: PropertyValues): void {
    if (this._refocus) {
      this._refocus = false;
      this.focus({ preventScroll: true });
    }
    if (PLAYBACK.some((name) => changed.has(name))) this._schedule();
    if (this._shown !== this._index) {
      this._shown = this._index;
      this._countUp();
    }
    this._narrate();
  }
  /** Time the next auto-advance from now, dropping any that was due. */
  private _schedule(): void {
    clearTimeout(this._timer);
    this._afterSpeech = undefined;
    if (this._still || this.suspended || this._menu) this._playing = false;
    // Guessing takes as long as it takes: hold playback until it is answered.
    if (this._playing && this._guessing(this.cards[this._index])) {
      this._playing = false;
      this._guessResume = true;
    }
    // Out of sight the story holds its place and carries on when seen again.
    // The personality teaser holds the timer; the card gets its full time after the reveal.
    const running = this._playing && !this._away && !this._teasing;
    if (running && this._index < this.cards.length - 1)
      this._timer = setTimeout(() => {
        this._whenRead(() => {
          if (this._playing) this._advance(1);
        });
      }, ADVANCE_MS);
    else if (running && this.autoplay && this.cards.length > 1)
      // Autoplay loops: after the last card, start again from the top.
      this._timer = setTimeout(() => {
        this._direction = 1;
        this._index = 0;
      }, ADVANCE_MS);
  }
  /** Count the headline number up from zero; the final text is always restored. */
  private _countUp(): void {
    cancelAnimationFrame(this._count);
    const card = this.cards[this._index];
    const target = card?.fact?.value;
    const holder = this.renderRoot.querySelector(".metric .value");
    const text = [...(holder?.childNodes ?? [])]
      .filter((node): node is Text => node instanceof Text)
      .find((node) => node.data.trim() !== "");
    if (
      this._still ||
      !text ||
      card?.display_value !== undefined ||
      typeof target !== "number" ||
      !Number.isFinite(target) ||
      Math.abs(target) < 2
    )
      return;
    const final = text.data;
    const digits = Number.isInteger(target) ? 0 : 1;
    const format = new Intl.NumberFormat(this.language, {
      maximumFractionDigits: digits,
      minimumFractionDigits: digits,
    });
    const compact = Math.abs(target) >= 10000;
    const started = performance.now();
    const step = (now: number): void => {
      const t = Math.min(1, (now - started) / COUNT_MS);
      if (t >= 1 || !text.isConnected || this._still) {
        text.data = final;
        return;
      }
      const eased = 1 - (1 - t) ** 3;
      text.data = compact
        ? new Intl.NumberFormat(this.language, {
            notation: "compact",
            maximumFractionDigits: 1,
          }).format(target * eased)
        : format.format(target * eased);
      this._count = requestAnimationFrame(step);
    };
    this._count = requestAnimationFrame(step);
  }
  /** The first card with a single plain headline number, in interactive story mode only. */
  private _guessCard(): StoryCard | undefined {
    if (this.autoplay || this.controls === "none") return undefined;
    return this.cards.find(
      (card) =>
        card.visual === "big_number" &&
        card.display_value === undefined &&
        typeof card.fact?.value === "number" &&
        Number.isFinite(card.fact.value) &&
        card.fact.value >= 2,
    );
  }
  private _guessing(card: StoryCard | undefined): boolean {
    return (
      card !== undefined &&
      this._guess === "pending" &&
      this._guessCard()?.id === card.id
    );
  }
  private _answer(how: "revealed" | "skipped"): void {
    this._guess = how;
    if (this._guessResume && !this._still) this._playing = true;
    this._guessResume = false;
    void this.updateComplete.then(() => {
      // The controls just went away; keep keyboard focus in the story.
      this.focus();
      this._countUp();
    });
  }
  private _guessPanel(card: StoryCard): TemplateResult {
    const range = guessRange(card.fact?.value ?? 0);
    const unit = displayUnit(card);
    const shown = `${number(this._guessed, this.language, range.step)} ${unit}`;
    return html`<div class="guess">
      <label for="guess">Guess the number first</label>
      <p class="guess-value" aria-hidden="true">${shown}</p>
      <input
        id="guess"
        type="range"
        min="0"
        max=${range.max}
        step=${range.step}
        .value=${String(this._guessed)}
        aria-valuetext=${shown}
        @input=${(e: Event) => {
          this._guessed = Number((e.target as HTMLInputElement).value);
        }}
        @keydown=${(e: KeyboardEvent) => {
          if (e.key === "Enter") {
            e.preventDefault();
            this._answer("revealed");
          }
        }}
      />
      <div class="actions">
        <button
          class="reveal"
          @click=${() => {
            this._answer("revealed");
          }}
        >
          Reveal
        </button>
        <button
          class="skip"
          @click=${() => {
            this._answer("skipped");
          }}
        >
          Skip
        </button>
      </div>
    </div>`;
  }
  private _guessResult(card: StoryCard): TemplateResult | typeof nothing {
    if (this._guess !== "revealed" || this._guessCard()?.id !== card.id)
      return nothing;
    const actual = card.fact?.value ?? 0;
    const step = guessRange(actual).step;
    const off = Math.abs(this._guessed - actual) / actual;
    const verdict =
      off <= 0.1
        ? "Spot on!"
        : off <= 0.3
          ? "So close!"
          : this._guessed > actual
            ? "Too high!"
            : "Too low!";
    const unit = displayUnit(card);
    return html`<p class="guess-result" role="status">
      ${verdict} You guessed ${number(this._guessed, this.language, step)}
      ${unit}. It was ${displayValue(card, this.language)} ${unit}.
    </p>`;
  }
  private _go(index: number): void {
    const next = Math.max(0, Math.min(this.cards.length - 1, index));
    if (next === this._index) return;
    this._direction = next > this._index ? 1 : -1;
    this._index = next;
    this._stale = false;
    if (this._index === this.cards.length - 1 && !this.autoplay)
      this._playing = false;
  }
  private _advance(delta: number): void {
    this._go(this._index + delta);
  }
  private _key = (event: KeyboardEvent): void => {
    const path = event.composedPath();
    // Keys inside the open share dialog belong to the dialog, not the story.
    if (path.some((item) => item instanceof HTMLDialogElement)) return;
    if (event.key === "Escape" && this._menu) {
      event.preventDefault();
      this._closeMenu();
      return;
    }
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
    if (
      (event.key === " " || event.key === "Enter") &&
      !(origin instanceof HTMLButtonElement) &&
      this._reveal()
    ) {
      event.preventDefault();
      return;
    }
    if (event.key === " " && !(origin instanceof HTMLButtonElement)) {
      event.preventDefault();
      this._toggle();
    }
  };
  private _toggle(): void {
    if (this._still) return;
    if (!this._playing && this._index === this.cards.length - 1) {
      this._direction = -1;
      this._index = 0;
    }
    this._playing = !this._playing;
    // Narration follows the play control: pause with it, pick up where it left off.
    const synth = speech();
    if (!synth || !this._utterance) return;
    if (this._playing) synth.resume();
    else synth.pause();
  }
  private get _controlsElement(): WrappedStoryControls | null {
    return this.renderRoot.querySelector<WrappedStoryControls>(
      "ha-wrapped-story-controls",
    );
  }
  /** Load a dialog's code, or say what to do when it can't be loaded. */
  private async _loaded(load: () => Promise<void>): Promise<boolean> {
    this._stale = false;
    try {
      await load();
      return true;
    } catch {
      this._stale = true;
      return false;
    }
  }
  private async _share(card: StoryCard): Promise<void> {
    this._playing = false;
    if (!(await this._loaded(loadShareDialog))) return;
    await this.renderRoot
      .querySelector<WrappedShare>("ha-wrapped-share")
      ?.open(card);
  }
  private _openMenu(): void {
    this._menu = true;
    void this.updateComplete.then(() => this._controlsElement?.focusMenu());
  }
  private _closeMenu(): void {
    this._menu = false;
    void this.updateComplete.then(() => {
      this._controlsElement?.focusMore();
    });
  }
  private _pointerDown(event: PointerEvent): void {
    if (
      event
        .composedPath()
        .some(
          (item) =>
            item instanceof HTMLElement &&
            ["BUTTON", "SUMMARY", "INPUT"].includes(item.tagName),
        )
    )
      return;
    // Capture the pointer, so a release outside the card still ends the press.
    if (event.currentTarget instanceof Element)
      try {
        event.currentTarget.setPointerCapture(event.pointerId);
      } catch {
        // The pointer is already gone.
      }
    this._down = { x: event.clientX, y: event.clientY };
    this._held = false;
    this._resume = this._playing;
    this._hold = setTimeout(() => {
      this._held = true;
      this._playing = false;
    }, 250);
  }
  /** Drop a press without acting on it; playback paused by the hold carries on. */
  private _cancelPress(): void {
    clearTimeout(this._hold);
    if (!this._down) return;
    this._down = undefined;
    if (this._held) this._playing = this._resume;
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
    // A tap during the personality teaser reveals the card instead of moving on.
    if (this._reveal()) return;
    const bounds =
      event.currentTarget instanceof HTMLElement
        ? event.currentTarget.getBoundingClientRect()
        : null;
    this._advance(
      bounds && event.clientX - bounds.left < bounds.width / 3 ? -1 : 1,
    );
  }

  private _surface(card: StoryCard): TemplateResult {
    const fraction = card.fact?.coverage.fraction;
    const kicker =
      card.visual === "archetype" ? archetypeKicker(this.cards) : "";
    const giant = introYear(card);
    const earlier = yearEarlier(card, this.language);
    const colors = worldOf(card);
    return html`<article
      style=${styleMap({
        "--bg": colors.background,
        "--fg": colors.text,
        "--glow-a": colors.glowA,
        "--glow-b": colors.glowB,
        "--ring": colors.ring,
      })}
      data-world=${worldName(card)}
      class="surface ${this._shown === -1 && this._index === 0
        ? ""
        : "enter"} ${this._direction < 0 ? "back" : ""} ${this._index % 2
        ? "odd"
        : ""} ${card.visual === "archetype"
        ? "archetype"
        : ""} ${card.visual === "intro" || card.visual === "outro"
        ? "opening"
        : ""} ${this._teasing ? "teasing" : ""}"
      @pointerdown=${(e: PointerEvent) => {
        this._pointerDown(e);
      }}
      @pointerup=${(e: PointerEvent) => {
        this._pointerUp(e);
      }}
      @pointercancel=${() => {
        this._cancelPress();
      }}
    >
      <div class="glow a" aria-hidden="true"></div>
      <div class="glow b" aria-hidden="true"></div>
      <div class="ring" aria-hidden="true"></div>
      ${giant
        ? html`<div class="giant" aria-hidden="true">${giant}</div>`
        : nothing}
      ${kicker ? html`<p class="kicker">${kicker}</p>` : nothing}
      <h2>${card.headline}</h2>
      ${this._guessing(card)
        ? this._guessPanel(card)
        : html`${visual(card, this.cards, this.language, (id) => {
            this._go(this.cards.findIndex((item) => item.id === id));
          })}${earlier
            ? html`<p class="detail year-earlier">${earlier}</p>`
            : nothing}`}
      ${this._guessResult(card)}
      ${card.fun && !card.narrated
        ? html`<p class="fun">${card.fun}</p>`
        : nothing}
      ${card.subline && (!card.fact || card.narrated)
        ? html`<p class="copy">${card.subline}</p>`
        : nothing}
      ${card.traits?.length
        ? html`<ul class="traits" aria-label="Also">
            ${card.traits.map((trait) => html`<li>Also: ${trait}</li>`)}
          </ul>`
        : nothing}
      ${this.controls !== "none" &&
      !this._teasing &&
      (card.visual === "archetype" || card.visual === "outro")
        ? html`<button
            class="share-now"
            @click=${() => {
              void this._share(card);
            }}
          >
            Share this card
          </button>`
        : nothing}
      ${card.fact
        ? html`<footer class="coverage">
            ${fraction === null
              ? "Historical completeness unknown."
              : `${String(Math.round((fraction ?? 0) * 100))}% of period hours recorded.`}
            ${card.fact.coverage.note}
            ${typeof card.fact.details.method === "string"
              ? html`<br />${card.fact.details.method}`
              : nothing}
            ${typeof card.fact.details.comparison_reason === "string"
              ? html`<br />Not compared with a year earlier:
                  ${card.fact.details.comparison_reason}`
              : nothing}
          </footer>`
        : nothing}
      ${this._teasing
        ? html`<p class="tease" aria-hidden="true">${kicker} is…</p>`
        : nothing}
      ${this._burst ? this._confetti(card) : nothing}
    </article>`;
  }
  private _confetti(card: StoryCard): TemplateResult {
    const colors = confettiColors(card);
    return html`<div class="confetti" aria-hidden="true">
      ${CONFETTI.map(
        (piece, i) =>
          html`<i
            class=${piece.round ? "round" : ""}
            style=${styleMap({
              "--x": `${String(piece.x)}px`,
              "--y": `${String(piece.y)}px`,
              "--r": `${String(piece.r)}deg`,
              "--w": `${String(piece.w)}px`,
              "--h": `${String(piece.h)}px`,
              "--c": colors[i % colors.length] ?? "currentColor",
              "--delay": `${String(piece.delay)}ms`,
            })}
          ></i>`,
      )}
    </div>`;
  }
  protected override render(): TemplateResult {
    const card = this.cards[this._index];
    if (!card)
      return html`<p class="no-cards">
        No story cards are available for this period.
      </p>`;
    return html`<div class="stage ${this._still ? "still" : ""}">
      <div class="position">
        <div
          class="segments ${this._away ? "away" : ""}"
          role="img"
          aria-label=${`Card ${String(this._index + 1)} of ${String(this.cards.length)}`}
          style=${`--advance: ${String(ADVANCE_MS)}ms`}
        >
          ${this.cards.map((_, index) =>
            keyed(
              `${String(index)}-${String(index === this._index && this._playing && !this._teasing)}-${String(this._sighted)}`,
              html`<i
                class=${index < this._index
                  ? "done"
                  : index === this._index
                    ? this._teasing
                      ? ""
                      : this._playing
                        ? "run"
                        : "done"
                    : ""}
              ></i>`,
            ),
          )}
        </div>
        <span aria-live="polite"
          >${this._index + 1} / ${this.cards.length}<span class="sr-only"
            >: ${card.headline}</span
          ></span
        >
      </div>
      ${keyed(this._index, this._surface(card))}
      ${this.controls === "none" ? nothing : this._controls(card)}
      ${this._stale
        ? html`<p class="stale" role="alert">
            This couldn’t be opened. Reload the page and try again.
          </p>`
        : nothing}
      <ha-wrapped-video
        .cards=${this.cards}
        .save=${this.saveMedia}
        .reduced=${this._still}
        language=${this.language}
      ></ha-wrapped-video>
      <ha-wrapped-share
        .cards=${this.cards}
        .save=${this.saveMedia}
        language=${this.language}
      ></ha-wrapped-share>
    </div>`;
  }
  private _controls(card: StoryCard): TemplateResult {
    return html`<ha-wrapped-story-controls
      .index=${this._index}
      .count=${this.cards.length}
      .playing=${this._playing}
      .still=${this._still}
      .systemReduced=${this._systemReduced}
      .open=${this._menu}
      .canRead=${this._canRead}
      .reading=${this._reading}
      @story-step=${(e: CustomEvent<number>) => {
        this._advance(e.detail);
      }}
      @story-toggle=${() => {
        this._toggle();
      }}
      @story-menu=${() => {
        if (this._menu) this._closeMenu();
        else this._openMenu();
      }}
      @story-share=${() => {
        this._menu = false;
        // The dialog hands focus back to "More options", which stays visible.
        this._controlsElement?.focusMore();
        void this._share(card);
      }}
      @story-video=${async () => {
        this._playing = false;
        this._menu = false;
        this._controlsElement?.focusMore();
        if (!(await this._loaded(loadVideoDialog))) return;
        await this.renderRoot
          .querySelector<WrappedVideo>("ha-wrapped-video")
          ?.open();
      }}
      @story-reduced-motion=${(e: CustomEvent<boolean>) => {
        this.reducedMotion = e.detail;
      }}
      @story-read-aloud=${(e: CustomEvent<boolean>) => {
        this._setReading(e.detail);
      }}
      ><slot name="menu" slot="menu"></slot
    ></ha-wrapped-story-controls>`;
  }
}
