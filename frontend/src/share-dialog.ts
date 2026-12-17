import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import type { SaveToMedia, StoryCard } from "./types.js";
import {
  drawCard,
  drawGrid,
  shareCopy,
  toBlob,
  useThemeFont,
} from "./share.js";

/** Shared by the image and video dialogs. */
export const dialogStyles = css`
  dialog {
    max-width: min(92vw, 560px);
    border: none;
    border-radius: var(--ha-card-border-radius, 12px);
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color, #141414);
    padding: 20px;
  }
  dialog::backdrop {
    background: rgb(0 0 0 / 45%);
  }
  img {
    display: block;
    width: 100%;
    max-height: 55vh;
    object-fit: contain;
    border: 1px solid var(--divider-color, #ddd);
    border-radius: 8px;
  }
  fieldset {
    border: none;
    padding: 0;
    margin: 12px 0;
    display: flex;
    flex-wrap: wrap;
    gap: 12px 20px;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
  }
  button {
    font: inherit;
    min-height: 44px;
    padding: 0 16px;
    border-radius: 8px;
    border: 1px solid var(--divider-color, #ccc);
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  button.primary {
    background: var(--primary-color, #03a9f4);
    border-color: transparent;
    color: var(--text-primary-color, #fff);
  }
  .note {
    color: var(--secondary-text-color, #5f6368);
    font-size: 0.9em;
  }
  button:focus-visible,
  input:focus-visible {
    outline: 3px solid var(--primary-color, #03a9f4);
    outline-offset: 2px;
  }
  @media (forced-colors: active) {
    dialog,
    img {
      border: 1px solid CanvasText;
    }
    button,
    button.primary {
      border: 1px solid ButtonText;
    }
    button:focus-visible,
    input:focus-visible {
      outline-color: Highlight;
    }
  }
`;

/** Preview and save a card or summary grid as a PNG; names are hidden until shown. */
export class WrappedShare extends LitElement {
  static override properties = {
    cards: { attribute: false },
    language: { type: String },
    footer: { type: String },
    save: { attribute: false },
    _saved: { state: true },
    _names: { state: true },
    _grid: { state: true },
    _url: { state: true },
    _alt: { state: true },
    _error: { state: true },
  };
  cards: StoryCard[] = [];
  card: StoryCard | undefined;
  language = "en";
  footer = "HA Wrapped";
  /** Present when the image can be saved to the Media panel. */
  save: SaveToMedia | undefined;
  private _saved: "" | "saving" | "saved" = "";
  private _title = "";
  private _names = false;
  private _grid = false;
  private _url = "";
  private _alt = "";
  private _error = "";
  private _blob: Blob | undefined;
  /** Only the latest draw may publish; toggles can start a new one mid-encode. */
  private _drawing = 0;

  static override styles = dialogStyles;

  /** Open the dialog for a card; the summary grid is offered when the story has one. */
  async open(card: StoryCard): Promise<void> {
    this.card = card;
    this._grid = card.visual === "summary_grid";
    this._names = false;
    await this.updateComplete;
    this.renderRoot.querySelector("dialog")?.showModal();
    await this._draw();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    // Drops any draw in flight and revokes the image URL.
    this._close();
  }

  private _close(): void {
    this.renderRoot.querySelector("dialog")?.close();
    this._drawing += 1;
    if (this._url) URL.revokeObjectURL(this._url);
    this._url = "";
    this._blob = undefined;
  }

  private get _summary(): StoryCard | undefined {
    return this.cards.find((item) => item.visual === "summary_grid");
  }

  private async _draw(): Promise<void> {
    const card = this.card;
    if (!card) return;
    const attempt = ++this._drawing;
    this._error = "";
    // A fresh canvas per draw: an encode still running for an older choice
    // never shares pixels or encoder state with the newest one.
    const canvas = document.createElement("canvas");
    useThemeFont(this);
    this._saved = "";
    let drawn: string[];
    if (this._grid) {
      const summary = this._summary;
      const ids = summary?.card_ids ?? [];
      const copies = this.cards
        .filter((item) => ids.includes(item.id))
        .map((item) => shareCopy(item, this._names, this.language, this.cards));
      this._title = summary?.headline ?? "My year at a glance";
      drawn = drawGrid(canvas, this._title, copies, this.footer);
    } else {
      const copy = shareCopy(card, this._names, this.language, this.cards);
      this._title = copy.headline;
      drawn = drawCard(canvas, copy, this.footer, this.language);
    }
    let blob: Blob;
    try {
      blob = await toBlob(canvas);
    } catch (err) {
      if (attempt === this._drawing)
        this._error = err instanceof Error ? err.message : String(err);
      return;
    }
    if (attempt !== this._drawing) return;
    this._blob = blob;
    if (this._url) URL.revokeObjectURL(this._url);
    this._url = URL.createObjectURL(this._blob);
    this._alt = drawn.join(" · ");
  }

  private get _filename(): string {
    const base = this._grid
      ? "summary"
      : (this.card?.insight_id ?? this.card?.id ?? "card");
    return `ha-wrapped-${base.replace(/[^a-z0-9_-]/gi, "-")}.png`;
  }

  private async _saveToMedia(): Promise<void> {
    const blob = this._blob;
    if (!blob || !this.save) return;
    const attempt = this._drawing;
    this._saved = "saving";
    this._error = "";
    try {
      await this.save(blob, { title: this._title, names: this._names });
      if (attempt === this._drawing) this._saved = "saved";
    } catch (err) {
      if (attempt !== this._drawing) return;
      this._saved = "";
      this._error = err instanceof Error ? err.message : String(err);
    }
  }

  private _download(): void {
    if (!this._url) return;
    const link = document.createElement("a");
    link.href = this._url;
    link.download = this._filename;
    link.click();
  }

  private get _canShare(): boolean {
    if (!this._blob || typeof navigator.canShare !== "function") return false;
    return navigator.canShare({
      files: [new File([this._blob], this._filename, { type: "image/png" })],
    });
  }

  private async _share(): Promise<void> {
    if (!this._blob) return;
    try {
      await navigator.share({
        files: [new File([this._blob], this._filename, { type: "image/png" })],
      });
    } catch (err) {
      // Dismissing the share sheet is not an error worth showing.
      if (!(err instanceof DOMException && err.name === "AbortError"))
        this._error = "Sharing failed. Download the image instead.";
    }
  }

  protected override render(): TemplateResult {
    return html`<dialog
      aria-labelledby="share-title"
      @close=${() => {
        this._close();
      }}
    >
      <h2 id="share-title">Share image</h2>
      ${
        this._url
          ? html`<img src=${this._url} alt=${this._alt} />`
          : html`<p class="note">Drawing the image…</p>`
      }
      <fieldset>
        <legend class="note">
          ${
            this.save
              ? "Made on this device. Nothing is uploaded unless you save it to Media."
              : "Made on this device. Nothing is uploaded."
          }
        </legend>
        <label
          ><input
            type="checkbox"
            .checked=${this._names}
            @change=${async (e: Event) => {
              this._names = (e.target as HTMLInputElement).checked;
              await this._draw();
            }}
          />Show names</label
        >
        ${
          this._summary
            ? html`<label
                ><input
                  type="checkbox"
                  .checked=${this._grid}
                  @change=${async (e: Event) => {
                    this._grid = (e.target as HTMLInputElement).checked;
                    await this._draw();
                  }}
                />Summary grid</label
              >`
            : nothing
        }
      </fieldset>
      ${this._error ? html`<p role="alert">${this._error}</p>` : nothing}
      ${
        this._saved === "saved"
          ? html`<p role="status" class="note">
              Saved to Media. Find it under Media → HA Wrapped.
            </p>`
          : nothing
      }
      <div class="actions">
        <button
          @click=${() => {
            this._close();
          }}
        >
          Close
        </button>
        ${
          this._canShare
            ? html`<button
                @click=${async () => {
                  await this._share();
                }}
              >
                Share
              </button>`
            : nothing
        }
        ${
          this.save
            ? html`<button
                ?disabled=${!this._url || this._saved !== ""}
                @click=${async () => {
                  await this._saveToMedia();
                }}
              >
                ${this._saved === "saving" ? "Saving…" : "Save to Media"}
              </button>`
            : nothing
        }
        <button
          class="primary"
          ?disabled=${!this._url}
          @click=${() => {
            this._download();
          }}
        >
          Download PNG
        </button>
      </div>
    </dialog>`;
  }
}
