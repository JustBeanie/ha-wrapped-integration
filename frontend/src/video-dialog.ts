import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import type { SaveToMedia, StoryCard } from "./types.js";
import { drawCard, shareCopy, useThemeFont } from "./share.js";
import { dialogStyles } from "./share-dialog.js";
import { SECONDS_PER_CARD, recordVideo } from "./video.js";
import { videoType } from "./video-support.js";

type Stage = "idle" | "recording" | "done";

/** Record the whole story as a vertical clip; names are hidden until shown. */
export class WrappedVideo extends LitElement {
  /** Seconds each card stays on screen; tests shorten it. */
  static secondsPerCard = SECONDS_PER_CARD;
  static override properties = {
    cards: { attribute: false },
    language: { type: String },
    footer: { type: String },
    reduced: { type: Boolean },
    save: { attribute: false },
    _names: { state: true },
    _stage: { state: true },
    _progress: { state: true },
    _url: { state: true },
    _error: { state: true },
    _saved: { state: true },
  };
  static override styles = [
    dialogStyles,
    css`
      video {
        display: block;
        width: 100%;
        max-height: 55vh;
        background: #000;
        border-radius: 8px;
      }
      progress {
        width: 100%;
      }
    `,
  ];
  cards: StoryCard[] = [];
  language = "en";
  footer = "HA Wrapped";
  reduced = false;
  save: SaveToMedia | undefined;
  private _names = false;
  private _stage: Stage = "idle";
  private _progress = 0;
  private _url = "";
  private _error = "";
  private _saved: "" | "saving" | "saved" = "";
  private _blob: Blob | undefined;
  private _transcript = "";
  private _abort: AbortController | undefined;

  /** Whether this browser can record a video at all. */
  static get supported(): boolean {
    return videoType() !== undefined;
  }

  private get _cards(): StoryCard[] {
    return this.cards.filter((card) => card.visual !== "summary_grid");
  }

  async open(): Promise<void> {
    this._reset();
    this._names = false;
    await this.updateComplete;
    this.renderRoot.querySelector("dialog")?.showModal();
  }

  private _reset(): void {
    this._abort?.abort();
    this._abort = undefined;
    if (this._url) URL.revokeObjectURL(this._url);
    this._url = "";
    this._blob = undefined;
    this._stage = "idle";
    this._progress = 0;
    this._error = "";
    this._saved = "";
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    // Stops the recorder and its frame loop and revokes the finished video.
    this._reset();
  }

  private _close(): void {
    this.renderRoot.querySelector("dialog")?.close();
    this._reset();
  }

  private async _record(): Promise<void> {
    this._reset();
    useThemeFont(this);
    const copies = this._cards.map((card) =>
      shareCopy(card, this._names, this.language, this.cards),
    );
    // The same strings the frames draw, as the video's text alternative.
    const scratch = document.createElement("canvas");
    this._transcript = copies
      .map((copy) =>
        drawCard(scratch, copy, this.footer, this.language).join(" · "),
      )
      .join(" / ");
    const abort = new AbortController();
    this._abort = abort;
    this._stage = "recording";
    try {
      const blob = await recordVideo(copies, {
        footer: this.footer,
        language: this.language,
        reduced: this.reduced,
        secondsPerCard: WrappedVideo.secondsPerCard,
        signal: abort.signal,
        onProgress: (progress) => {
          this._progress = progress;
        },
      });
      if (abort.signal.aborted) return;
      this._blob = blob;
      this._url = URL.createObjectURL(blob);
      this._stage = "done";
    } catch (err) {
      if (abort.signal.aborted) return;
      this._stage = "idle";
      this._error = err instanceof Error ? err.message : String(err);
    }
  }

  private get _filename(): string {
    const extension = this._blob?.type === "video/mp4" ? "mp4" : "webm";
    return `ha-wrapped-story.${extension}`;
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
      files: [
        new File([this._blob], this._filename, { type: this._blob.type }),
      ],
    });
  }

  private async _share(): Promise<void> {
    if (!this._blob) return;
    try {
      await navigator.share({
        files: [
          new File([this._blob], this._filename, { type: this._blob.type }),
        ],
      });
    } catch (err) {
      if (!(err instanceof DOMException && err.name === "AbortError"))
        this._error = "Sharing failed. Download the video instead.";
    }
  }

  private async _saveToMedia(): Promise<void> {
    const blob = this._blob;
    if (!blob || !this.save) return;
    this._saved = "saving";
    this._error = "";
    try {
      await this.save(blob, { title: "Story video", names: this._names });
      if (this._blob === blob) this._saved = "saved";
    } catch (err) {
      if (this._blob !== blob) return;
      this._saved = "";
      this._error = err instanceof Error ? err.message : String(err);
    }
  }

  protected override render(): TemplateResult {
    const seconds = Math.round(
      this._cards.length * WrappedVideo.secondsPerCard,
    );
    return html`<dialog
      aria-labelledby="video-title"
      @close=${() => {
        this._close();
      }}
    >
      <h2 id="video-title">Export video</h2>
      ${
        this._stage === "done"
          ? html`<video
              src=${this._url}
              controls
              playsinline
              aria-label=${this._transcript}
            ></video>`
          : html`<p class="note">
              A ${seconds}-second vertical video of the whole story (1080 ×
              1920), recorded on this device. Keep this tab open while it
              records.
            </p>`
      }
      ${
        this._stage === "recording"
          ? html`<label
              >Recording <progress max="1" .value=${this._progress}></progress
            ></label>`
          : nothing
      }
      <fieldset ?disabled=${this._stage === "recording"}>
        <legend class="note">
          ${
            this.save
              ? "Nothing is uploaded unless you save it to Media."
              : "Nothing is uploaded."
          }
        </legend>
        <label
          ><input
            type="checkbox"
            .checked=${this._names}
            @change=${(e: Event) => {
              this._names = (e.target as HTMLInputElement).checked;
              if (this._stage === "done") this._reset();
            }}
          />Show names</label
        >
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
          ${this._stage === "recording" ? "Cancel" : "Close"}
        </button>
        ${
          this._stage === "done"
            ? html`${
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
                        ?disabled=${this._saved !== ""}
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
                  @click=${() => {
                    this._download();
                  }}
                >
                  Download video
                </button>`
            : html`<button
                class="primary"
                ?disabled=${this._stage === "recording"}
                @click=${async () => {
                  await this._record();
                }}
              >
                ${this._stage === "recording" ? "Recording…" : "Record video"}
              </button>`
        }
      </div>
    </dialog>`;
  }
}
