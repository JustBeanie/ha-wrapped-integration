import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { cancelJob, errorMessage } from "./api.js";
import { brand } from "./styles.js";
import type { HomeAssistant, Job } from "./types.js";

/** Attempt-specific controls shared by the story, card and admin status. */
export class WrappedJobControls extends LitElement {
  static override properties = {
    hass: { attribute: false },
    job: { attribute: false },
    canStop: { type: Boolean, attribute: false },
    _pending: { state: true },
    _accepted: { state: true },
    _stale: { state: true },
    _error: { state: true },
  };
  static override styles = [
    brand,
    css`
      :host {
        display: block;
      }
      .controls {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
      }
      p {
        margin: 10px 0;
        line-height: 1.5;
        overflow-wrap: anywhere;
      }
      progress {
        accent-color: var(--wrapped-knot);
        max-width: 100%;
      }
      button {
        font: inherit;
        color: var(--primary-text-color, #14213d);
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #a1a7b2);
        border-radius: 8px;
        padding: 11px 16px;
        min-height: 44px;
        cursor: pointer;
      }
      button:hover {
        border-color: var(--primary-text-color, #14213d);
      }
      button:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      button:disabled {
        opacity: 0.5;
        cursor: progress;
      }
      .error {
        color: var(--error-color, #b00020);
      }
    `,
  ];
  hass?: HomeAssistant;
  job: Job | null = null;
  canStop = false;
  private _pending = false;
  private _accepted = false;
  private _stale = false;
  private _error = "";
  private _key = "";
  private _connection: HomeAssistant["connection"] | undefined;
  private _epoch = 0;

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._epoch++;
    this._connection = undefined;
  }
  protected override willUpdate(): void {
    const key = `${this.hass?.user.id ?? ""}:${this.job?.job_id ?? ""}`;
    if (key === this._key && this._connection === this.hass?.connection) return;
    this._key = key;
    this._connection = this.hass?.connection;
    this._epoch++;
    this._pending = false;
    this._accepted = false;
    this._stale = false;
    this._error = "";
  }
  private _refresh(): void {
    this.dispatchEvent(
      new CustomEvent("refresh-job", { bubbles: true, composed: true }),
    );
  }
  private async _stop(): Promise<void> {
    const hass = this.hass,
      job = this.job;
    if (!hass || !job || !this.canStop || this._pending) return;
    const epoch = this._epoch,
      owner = hass.user.id;
    const current = (): boolean =>
      this.isConnected &&
      this._epoch === epoch &&
      this.hass?.user.id === owner &&
      this.hass.connection === hass.connection &&
      this.job?.job_id === job.job_id;
    this._pending = true;
    this._error = "";
    try {
      const accepted = await cancelJob(hass, job);
      if (!current()) return;
      this._accepted = accepted;
      this._stale = !accepted;
      this._refresh();
    } catch (err) {
      if (current()) this._error = errorMessage(err);
    } finally {
      if (current()) this._pending = false;
    }
  }
  protected override render(): TemplateResult {
    const job = this.job;
    if (!job) return html`${nothing}`;
    const generating = job.state === "generating";
    const stopping = job.cancel_requested || this._accepted;
    const message = this._pending
      ? "Saving stop request…"
      : generating
        ? stopping
          ? "Stopping generation. Waiting for current work to finish."
          : !job.can_cancel
            ? "Finishing and saving the recap. Stopping is unavailable."
            : this._stale
              ? "This attempt has changed. Refresh its status."
              : job.resumed
                ? "Resumed generation after restart."
                : "Generating recap."
        : job.state === "cancelled"
          ? "Generation stopped."
          : job.state === "ready"
            ? "Recap ready."
            : "Generation failed. Try generating again.";
    const retry = Boolean(this._error) && job.state === "cancelled";
    return html`<p role="status">${message}</p>
      <div class="controls">
        ${
          generating
            ? html`<label
                >Generation progress
                <progress max="1" value=${job.progress}></progress>
                ${new Intl.NumberFormat(this.hass?.language ?? "en", { style: "percent" }).format(job.progress)}
              </label>`
            : nothing
        }
        ${
          this.canStop &&
          (job.can_cancel || this._pending || (stopping && generating) || retry)
            ? html`<button
                ?disabled=${this._pending || (stopping && !retry) || this._stale}
                @click=${() => {
                  void this._stop();
                }}
              >
                ${retry ? "Retry saving stop" : "Stop generation"}
              </button>`
            : nothing
        }
        ${
          this._stale && generating && job.can_cancel
            ? html`<button
                @click=${() => {
                  this._refresh();
                }}
              >
                Refresh generation status
              </button>`
            : nothing
        }
      </div>
      ${this._error ? html`<p class="error" role="alert">${this._error}</p>` : nothing}`;
  }
}
