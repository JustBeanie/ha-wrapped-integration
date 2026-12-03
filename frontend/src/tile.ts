import { LitElement, html, nothing, type PropertyValues, type TemplateResult } from "lit";

import { errorMessage, generate, getRecap, subscribeJobs } from "./api.js";
import { brand, tile } from "./styles.js";
import type { HomeAssistant, Job, Recap, Scope } from "./types.js";

/**
 * One recap: its state, and a button to generate it. Used by the panel and the card.
 * The story player replaces the "ready" view in M3.
 */
export class WrappedTile extends LitElement {
  static override properties = {
    hass: { attribute: false },
    scope: { type: String },
    year: { type: Number },
    canGenerate: { type: Boolean, attribute: "can-generate" },
    _recap: { state: true },
    _job: { state: true },
    _error: { state: true },
    _loaded: { state: true },
  };

  static override styles = [brand, tile];

  hass?: HomeAssistant;
  scope: Scope = "user";
  year = new Date().getFullYear();
  canGenerate = false;

  private _recap: Recap | null = null;
  private _job: Job | null = null;
  private _error = "";
  private _loaded = false;
  private _unsubscribe: Promise<() => Promise<void>> | undefined;

  override connectedCallback(): void {
    super.connectedCallback();
    if (this.hass) this._subscribe(this.hass);
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    void this._unsubscribe?.then((unsub) => unsub());
    this._unsubscribe = undefined;
  }

  protected override willUpdate(changed: PropertyValues<this>): void {
    if (!this.hass) return;
    if (!this._unsubscribe) this._subscribe(this.hass);
    if (!this._loaded || changed.has("scope") || changed.has("year")) {
      this._loaded = true;
      void this._load(this.hass);
    }
  }

  private _subscribe(hass: HomeAssistant): void {
    this._unsubscribe = subscribeJobs(hass, (job) => {
      if (job.scope !== this.scope || job.year !== this.year) return;
      if (job.scope === "user" && job.user_id !== hass.user.id) return;
      this._job = job;
      if (job.state === "ready") void this._load(hass);
    });
    this._unsubscribe.catch((err: unknown) => {
      this._error = errorMessage(err);
    });
  }

  private async _load(hass: HomeAssistant): Promise<void> {
    try {
      this._recap = await getRecap(hass, this.scope, this.year);
      this._error = "";
    } catch (err) {
      this._error = errorMessage(err);
    }
  }

  private async _generate(): Promise<void> {
    if (!this.hass) return;
    this._error = "";
    try {
      this._job = await generate(this.hass, this.scope, this.year);
      if (this._job.state === "ready") await this._load(this.hass);
    } catch (err) {
      this._error = errorMessage(err);
    }
  }

  private _status(): TemplateResult | typeof nothing {
    if (this._job?.state === "generating") return html`<span class="small">Wrapping…</span>`;
    if (this._error) return html`<span class="small" role="alert">${this._error}</span>`;
    return nothing;
  }

  protected override render(): TemplateResult {
    const home = this.scope === "home";
    const busy = this._job?.state === "generating";
    const recap = this._recap;
    const when = recap
      ? new Date(recap.generated).toLocaleString(this.hass?.language, {
          dateStyle: "medium",
          timeStyle: "short",
        })
      : "";
    return html`
      <div class="tile ${home ? "ink" : "ribbon"}">
        <span class="kicker">${home ? "Home Wrapped" : "My Wrapped"} · ${this.year}</span>
        <span class="big">${recap ? "Ready to unwrap" : "Not wrapped yet"}</span>
        <span class="small">
          ${recap
            ? `Version ${String(recap.version)}, made ${when}. The story player arrives in the next release.`
            : home
              ? "The whole house: energy, comfort, devices and automations."
              : "Your year: where you went, what you switched, what you finished."}
        </span>
        <div class="actions">
          ${this.canGenerate
            ? html`<button ?disabled=${busy} @click=${() => void this._generate()}>
                ${recap ? "Make it again" : "Wrap it"}
              </button>`
            : nothing}
          ${this._status()}
        </div>
      </div>
    `;
  }
}
