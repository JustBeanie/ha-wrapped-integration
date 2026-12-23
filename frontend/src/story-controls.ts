import { LitElement, html, nothing, svg, type TemplateResult } from "lit";
import { controlsStyles } from "./story-styles.js";
import { videoSupported } from "./video-support.js";

const icon = (path: string): TemplateResult =>
  html`${svg`<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d=${path} fill="currentColor"/></svg>`}`;
const ICONS = {
  previous: "M15.4 5.4 14 4l-8 8 8 8 1.4-1.4L8.8 12z",
  next: "M8.6 18.6 10 20l8-8-8-8-1.4 1.4 6.6 6.6z",
  play: "M8 5v14l11-7z",
  pause: "M7 5h4v14H7zm6 0h4v14h-4z",
  more: "M6 10.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3z",
};

/** What the controls ask of their story; the story owns every piece of state. */
type ControlEvent =
  | "story-step"
  | "story-toggle"
  | "story-menu"
  | "story-share"
  | "story-video"
  | "story-reduced-motion"
  | "story-read-aloud";

/**
 * Previous, play, next and the "More options" menu below a story. Stateless: it
 * renders what the story passes in and reports clicks as (non-bubbling) events.
 */
export class WrappedStoryControls extends LitElement {
  static override properties = {
    index: { type: Number },
    count: { type: Number },
    playing: { type: Boolean },
    still: { type: Boolean, reflect: true },
    systemReduced: { type: Boolean },
    open: { type: Boolean },
    canRead: { type: Boolean },
    reading: { type: Boolean },
  };
  static override styles = controlsStyles;
  index = 0;
  count = 0;
  playing = false;
  still = false;
  systemReduced = false;
  open = false;
  canRead = false;
  reading = false;

  /** Focus "More options", which stays visible whether or not the menu is open. */
  focusMore(): void {
    this.renderRoot.querySelector<HTMLButtonElement>("button.more")?.focus();
  }
  /** Focus the first item of the menu once it has rendered open. */
  async focusMenu(): Promise<void> {
    await this.updateComplete;
    this.renderRoot
      .querySelector<HTMLElement>(".menu > button, .menu input")
      ?.focus();
  }
  private _emit(type: ControlEvent, detail?: unknown): void {
    this.dispatchEvent(new CustomEvent(type, { detail }));
  }

  protected override render(): TemplateResult {
    return html`<nav class="controls" aria-label="Story navigation">
      <button
        aria-label="Previous"
        title="Previous"
        @click=${() => {
          this._emit("story-step", -1);
        }}
        ?disabled=${this.index === 0}
      >
        ${icon(ICONS.previous)}
      </button>
      <button
        class="play"
        aria-label=${this.playing ? "Pause" : "Play story"}
        title=${this.playing ? "Pause" : "Play story"}
        @click=${() => {
          this._emit("story-toggle");
        }}
        ?disabled=${this.still}
      >
        ${icon(this.playing ? ICONS.pause : ICONS.play)}
      </button>
      <button
        aria-label="Next"
        title="Next"
        @click=${() => {
          this._emit("story-step", 1);
        }}
        ?disabled=${this.index >= this.count - 1}
      >
        ${icon(ICONS.next)}
      </button>
      <button
        class="more"
        aria-label="More options"
        title="More options"
        aria-expanded=${this.open ? "true" : "false"}
        @click=${() => {
          this._emit("story-menu");
        }}
      >
        ${icon(ICONS.more)}
      </button>
      <div
        class="menu"
        role="group"
        aria-label="More options"
        ?hidden=${!this.open}
      >
        <button
          @click=${() => {
            this._emit("story-share");
          }}
        >
          Share image
        </button>
        ${videoSupported()
          ? html`<button
              @click=${() => {
                this._emit("story-video");
              }}
            >
              Export video
            </button>`
          : nothing}
        <label
          ><input
            type="checkbox"
            .checked=${this.still}
            ?disabled=${this.systemReduced}
            @change=${(e: Event) => {
              this._emit(
                "story-reduced-motion",
                (e.target as HTMLInputElement).checked,
              );
            }}
          />Reduced motion</label
        >
        ${this.canRead
          ? html`<label
              ><input
                type="checkbox"
                .checked=${this.reading}
                @change=${(e: Event) => {
                  this._emit(
                    "story-read-aloud",
                    (e.target as HTMLInputElement).checked,
                  );
                }}
              />Read aloud</label
            >`
          : nothing}
        <slot name="menu"></slot>
      </div>
    </nav>`;
  }
}
