import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import {
  errorMessage,
  generate,
  getRecap,
  periodLabel,
  samePeriod,
  subscribeJobs,
} from "./api.js";
import { brand } from "./styles.js";
import { displayValue, displayUnit, displayContext } from "./visuals.js";
import type {
  HomeAssistant,
  Job,
  PeriodRequest,
  Recap,
  Scope,
} from "./types.js";

/** Scope-safe loader and generation controls shared by panel and card. */
export class WrappedTile extends LitElement {
  static override properties = {
    hass: { attribute: false },
    scope: { type: String },
    request: { attribute: false },
    mode: { type: String },
    canGenerate: { type: Boolean, attribute: "can-generate" },
    suspended: { type: Boolean },
    _recap: { state: true },
    _job: { state: true },
    _error: { state: true },
    _loading: { state: true },
    _pending: { state: true },
  };
  static override styles = [
    brand,
    css`
      :host {
        display: block;
      }
      .teaser {
        background: var(--wrapped-ink);
        color: var(--wrapped-cream);
        padding: 24px;
        border-radius: 16px;
      }
      h2 {
        font-size: 25px;
        line-height: 1.2;
        margin: 0 0 12px;
        font-weight: 800;
        text-wrap: balance;
      }
      p {
        line-height: 1.5;
        margin: 8px 0 16px;
      }
      .top {
        font-size: 36px;
        font-weight: 800;
      }
      button {
        font: inherit;
        border: 1px solid var(--divider-color, #a1a7b2);
        border-radius: 8px;
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color, #14213d);
        padding: 11px 16px;
        cursor: pointer;
        min-height: 44px;
      }
      button:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      button:disabled {
        opacity: 0.5;
        cursor: progress;
      }
      .actions {
        display: flex;
        align-items: center;
        gap: 16px;
        flex-wrap: wrap;
        margin-top: 18px;
      }
      progress {
        accent-color: var(--wrapped-knot);
        max-width: 100%;
      }
      .error {
        color: var(--error-color, #b00020);
      }
    `,
  ];
  hass?: HomeAssistant;
  scope: Scope = "user";
  request: PeriodRequest = { year: new Date().getFullYear() };
  mode: "teaser" | "story" = "teaser";
  canGenerate = false;
  suspended = false;
  private _recap: Recap | null = null;
  private _job: Job | null = null;
  private _error = "";
  private _loading = true;
  private _pending = false;
  private _key = "";
  private _epoch = 0;
  private _connection: HomeAssistant["connection"] | undefined;
  private _owner = "";
  private _unsubscribe: Promise<() => Promise<void>> | undefined;
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._epoch++;
    this._closeSubscription();
    this._key = "";
  }
  private _closeSubscription(): void {
    void this._unsubscribe?.then((unsub) => unsub()).catch(() => undefined);
    this._unsubscribe = undefined;
    this._connection = undefined;
  }
  protected override willUpdate(): void {
    const hass = this.hass;
    if (!hass) return;
    if (this._connection !== hass.connection || this._owner !== hass.user.id) {
      this._closeSubscription();
      this._connection = hass.connection;
      this._owner = hass.user.id;
      this._unsubscribe = subscribeJobs(
        hass,
        (job) => {
          if (
            job.scope !== this.scope ||
            !samePeriod(job, this.request) ||
            (job.scope === "user" && job.user_id !== this.hass?.user.id)
          )
            return;
          this._job = job;
          if (job.state === "ready") void this._load();
          if (job.state === "error")
            this._error =
              "Generation failed. Try again or check Home Assistant's logs.";
        },
        () => {
          this._recap = null;
          this._job = null;
          void this._load();
        },
      );
      this._unsubscribe.catch((err: unknown) => {
        if (this.isConnected) this._error = errorMessage(err);
      });
    }
    const key = `${hass.user.id}:${this.scope}:${JSON.stringify(this.request)}`;
    if (key !== this._key) {
      this._key = key;
      this._recap = null;
      this._job = null;
      void this._load();
    }
  }
  private async _load(): Promise<void> {
    if (!this.hass) return;
    const epoch = ++this._epoch;
    this._loading = true;
    try {
      const recap = await getRecap(this.hass, this.scope, this.request);
      if (epoch !== this._epoch || !this.isConnected) return;
      this._recap = recap;
      this._error = "";
      this.dispatchEvent(
        new CustomEvent("recap-loaded", {
          detail: recap,
          bubbles: true,
          composed: true,
        }),
      );
    } catch (err) {
      if (epoch === this._epoch) this._error = errorMessage(err);
    } finally {
      if (epoch === this._epoch) this._loading = false;
    }
  }
  private async _generate(): Promise<void> {
    if (!this.hass || this._pending) return;
    this._pending = true;
    this._error = "";
    const key = this._key;
    try {
      const job = await generate(this.hass, this.scope, this.request);
      if (key !== this._key) return;
      this._job = job;
      if (job.state === "ready") await this._load();
    } catch (err) {
      if (key === this._key) this._error = errorMessage(err);
    } finally {
      this._pending = false;
    }
  }
  protected override render(): TemplateResult {
    const recap = this._recap;
    const busy = this._pending || this._job?.state === "generating";
    const top = recap?.cards.find((card) => card.fact);
    return html`${
        this._error
          ? html`<p class="error" role="alert">
              ${this._error}
              <button
                @click=${() => {
                  void this._load();
                }}
              >
                Retry
              </button>
            </p>`
          : nothing
      }
      ${
        this._loading
          ? html`<p role="status">Loading your recap…</p>`
          : recap && this.mode === "story"
            ? html`<ha-wrapped-story
                .cards=${recap.cards}
                .language=${this.hass?.language ?? "en"}
                .suspended=${this.suspended}
              ></ha-wrapped-story>`
            : html`<section class="teaser">
                <h2>
                  ${this.scope === "home" ? "Home Wrapped" : "My Wrapped"}
                </h2>
                <p>${periodLabel(this.request, this.hass?.language)}</p>
                ${
                  top
                    ? html`<p>${top.headline}</p>
                        <p class="top">
                          ${displayValue(top, this.hass?.language)}
                          ${displayUnit(top)}
                        </p>
                        ${displayContext(top) ? html`<p>${displayContext(top)}</p>` : nothing}`
                    : html`<p>
                        ${recap ? "No insights have enough recorded data for this period." : "Choose a period and generate your recap when you are ready."}
                      </p>`
                }
              </section>`
      }
      <div class="actions">
        ${
          this.canGenerate
            ? html`<button
                ?disabled=${busy}
                @click=${() => {
                  void this._generate();
                }}
              >
                ${recap ? "Regenerate recap" : "Generate recap"}
              </button>`
            : nothing
        }
        ${busy ? html`<label>Generating <progress max="1" value=${this._job?.progress ?? 0}></progress></label>` : nothing}
      </div>`;
  }
}
