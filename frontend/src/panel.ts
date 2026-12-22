import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { live } from "lit/directives/live.js";
import {
  errorMessage,
  generate,
  getInfo,
  linkedCard,
  notificationRequest,
  getNarrationPreview,
  getStatus,
  periodLabel,
  setOptOut,
} from "./api.js";
import { followJobs } from "./live.js";
import { brand } from "./styles.js";
import "./sources.js";
import "./notifications.js";

const NARRATION_STATUS: Record<string, string> = {
  ok: "AI copy accepted for every card",
  partial: "AI copy accepted for some cards",
  fallback: "every AI card failed the checks, so the plain copy is shown",
  timeout: "the AI Task entity timed out, so the plain copy is shown",
  error: "the AI Task entity returned an error, so the plain copy is shown",
  unavailable: "the AI Task entity was unavailable, so the plain copy is shown",
};
import type {
  HomeAssistant,
  PeriodRequest,
  Recap,
  Scope,
  NarrationPreview,
  Status,
  WrappedInfo,
} from "./types.js";

/** The part of the address that picks the Home Assistant panel. */
const panelPath = (): string => window.location.pathname.split("/")[1] ?? "";

export class WrappedPanel extends LitElement {
  static override properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    _info: { state: true },
    _error: { state: true },
    _scope: { state: true },
    _year: { state: true },
    _kind: { state: true },
    _month: { state: true },
    _start: { state: true },
    _end: { state: true },
    _view: { state: true },
    _recap: { state: true },
    _status: { state: true },
    _preview: { state: true },
    _savingPrivacy: { state: true },
    _privacyNote: { state: true },
    _retryPrivacy: { state: true },
    _privacyError: { state: true },
    _card: { state: true },
  };
  static override styles = [
    brand,
    css`
      .preview {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
        max-height: 24em;
        overflow: auto;
        padding: 0.75em;
        border: 1px solid var(--divider-color, #ccc);
        font-size: 0.85em;
      }
      :host {
        display: block;
        min-height: 100%;
        background: var(--primary-background-color, #f5f5f5);
        color: var(--primary-text-color, #14213d);
      }
      * {
        box-sizing: border-box;
      }
      header {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px;
        border-bottom: 1px solid var(--divider-color, #ddd);
        font-size: 20px;
      }
      main {
        max-width: 920px;
        margin: 0 auto;
        padding: 24px max(16px, env(safe-area-inset-right))
          max(36px, env(safe-area-inset-bottom))
          max(16px, env(safe-area-inset-left));
      }
      .toolbar {
        display: flex;
        align-items: end;
        gap: 16px;
        flex-wrap: wrap;
        margin-bottom: 24px;
      }
      label {
        display: flex;
        flex-direction: column;
        gap: 6px;
        font-size: 14px;
      }
      input,
      select,
      button {
        font: inherit;
        color: inherit;
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #9399a4);
        border-radius: 8px;
        min-height: 44px;
        padding: 10px 12px;
      }
      input {
        min-width: 0;
        max-width: 100%;
      }
      input[type="number"] {
        width: 100px;
      }
      button {
        cursor: pointer;
      }
      button:disabled {
        opacity: 0.5;
        cursor: progress;
      }
      .view {
        margin-left: auto;
      }
      button:focus-visible,
      input:focus-visible,
      select:focus-visible,
      summary:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      @media (forced-colors: active) {
        button:focus-visible,
        input:focus-visible,
        select:focus-visible,
        summary:focus-visible {
          outline-color: Highlight;
        }
      }
      h1 {
        font-size: 28px;
        font-weight: 800;
        margin: 0 0 20px;
      }
      h2 {
        font-size: 20px;
        margin: 28px 0 12px;
      }
      p,
      li {
        line-height: 1.5;
        overflow-wrap: anywhere;
      }
      dl {
        display: grid;
        grid-template-columns: minmax(120px, 1fr) 2fr;
        gap: 10px 20px;
      }
      dt {
        font-weight: 600;
      }
      dd {
        margin: 0;
        overflow-wrap: anywhere;
      }
      progress {
        width: 100%;
        accent-color: var(--wrapped-knot);
      }
      .error {
        color: var(--error-color, #b00020);
      }
      .privacy {
        margin-bottom: 16px;
      }
      .privacy summary {
        cursor: pointer;
        min-height: 44px;
        padding: 12px 0;
      }
      .privacy p {
        max-width: 65ch;
      }
      .consent {
        flex-direction: row;
        align-items: center;
        font-size: 16px;
        min-height: 44px;
        cursor: pointer;
      }
      .consent input {
        width: 24px;
        min-height: 24px;
        margin: 10px 8px 10px 0;
        flex: none;
        accent-color: var(--wrapped-knot);
      }
      @media (max-width: 480px) {
        .toolbar {
          gap: 12px;
        }
        .view {
          margin-left: 0;
        }
        dl {
          grid-template-columns: 1fr;
          gap: 5px;
        }
        dd {
          margin-bottom: 12px;
        }
      }
    `,
  ];
  hass?: HomeAssistant;
  narrow = false;
  private _info: WrappedInfo | null = null;
  private _error = "";
  private _scope: Scope = "home";
  private _year = new Date().getFullYear();
  private _kind = "year";
  private _month = 1;
  private _start = "2025-01-01";
  private _end = "2025-12-31";
  private _view = "story";
  private _recap: Recap | null = null;
  private _status: Status | null = null;
  private _preview: NarrationPreview | null = null;
  private _savingPrivacy = false;
  private _privacyNote = "";
  private _retryPrivacy = false;
  private _privacyError = "";
  /** The card a `#card=<id>` link opens the story at. */
  private _card = linkedCard(window.location.hash);
  private _hashChanged = (): void => {
    this._card = linkedCard(window.location.hash);
  };
  private _path = "";
  private _search = "";
  /** The address changed while the panel was open: show the recap it names. */
  private _navigated = (event: Event): void => {
    // Home Assistant announces every navigation, including the one that leaves this panel.
    if (panelPath() !== this._path) return;
    this._hashChanged();
    const { search } = window.location;
    const info = this._info;
    // Without a new address (closing a dialog also pops history), keep what the user picked,
    // unless they followed a link to a recap again.
    if (
      search === this._search &&
      (event.type === "popstate" || !info || !notificationRequest(search, info))
    )
      return;
    this._search = search;
    // Until the info arrives there is nothing to change; it reads the address then.
    if (info) this._select(info);
  };
  private _requestedOptOut = false;
  private _owner = "";
  private _connection: HomeAssistant["connection"] | undefined;
  private _stopJobs: (() => void) | undefined;
  private _statusEpoch = 0;
  override connectedCallback(): void {
    super.connectedCallback();
    this._hashChanged();
    this._path = panelPath();
    this._search = window.location.search;
    window.addEventListener("hashchange", this._hashChanged);
    window.addEventListener("location-changed", this._navigated);
    window.addEventListener("popstate", this._navigated);
    // Reattaching (HA reusing a cached panel) brings no new hass; subscribe again.
    if (!this._connection) this.requestUpdate();
  }
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    window.removeEventListener("hashchange", this._hashChanged);
    window.removeEventListener("location-changed", this._navigated);
    window.removeEventListener("popstate", this._navigated);
    this._stopJobs?.();
    this._stopJobs = undefined;
    this._connection = undefined;
    this._statusEpoch++;
  }
  protected override willUpdate(): void {
    const hass = this.hass;
    if (
      !hass ||
      (this._owner === hass.user.id && this._connection === hass.connection)
    )
      return;
    this._owner = hass.user.id;
    this._statusEpoch++;
    this._connection = hass.connection;
    this._info = null;
    this._recap = null;
    this._status = null;
    this._savingPrivacy = false;
    this._privacyNote = "";
    this._retryPrivacy = false;
    this._requestedOptOut = false;
    this._privacyError = "";
    this._error = "";
    const owner = hass.user.id;
    const current = (): boolean =>
      this.isConnected &&
      this.hass?.connection === hass.connection &&
      this.hass.user.id === owner;
    void this._loadInfo(hass);
    this._stopJobs?.();
    this._stopJobs = followJobs(hass, {
      job: () => {
        if (!current()) return;
        if (this._view === "status" && this._info?.is_admin)
          void this._refreshStatus();
      },
      privacy: () => {
        if (!current()) return;
        void this._refreshPrivacy();
      },
      live: () => {
        if (!current()) return;
        this._error = "";
        void this._loadInfo(hass);
      },
      failed: (err) => {
        if (current()) this._error = errorMessage(err);
      },
    });
  }
  /** Load what this user may see. Later calls keep the recap the user is looking at. */
  private async _loadInfo(hass: HomeAssistant): Promise<void> {
    const current = (): boolean =>
      this.isConnected &&
      this.hass?.connection === hass.connection &&
      this.hass.user.id === hass.user.id;
    try {
      const info = await getInfo(hass);
      if (!current()) return;
      const first = !this._info;
      this._info = info;
      if (first) this._select(info);
      if (info.is_admin && (first || this._view === "status"))
        void this._refreshStatus();
    } catch (err) {
      if (current()) this._error = errorMessage(err);
    }
  }
  /** Pick the recap the address names, or the default one. */
  private _select(info: WrappedInfo): void {
    const before = JSON.stringify([this._scope, this._period()]);
    this._kind = "year";
    this._year = info.default_year;
    this._scope = info.can_view_home ? "home" : "user";
    this._start = `${String(info.default_year)}-01-01`;
    this._end = `${String(info.default_year)}-12-31`;
    const link = notificationRequest(window.location.search, info);
    if (link) {
      this._scope = link.scope;
      this._year = link.request.year;
      if (link.request.month !== undefined) {
        this._kind = "month";
        this._month = link.request.month;
      } else if (link.request.start && link.request.end) {
        this._kind = "custom";
        this._start = link.request.start;
        const last = new Date(`${link.request.end}T00:00:00Z`);
        last.setUTCDate(last.getUTCDate() - 1);
        this._end = last.toISOString().slice(0, 10);
      }
      this._view = "story";
    }
    if (JSON.stringify([this._scope, this._period()]) !== before)
      this._recap = null;
  }
  private async _refreshPrivacy(): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    this._recap = null;
    try {
      const info = await getInfo(hass);
      if (
        this.hass?.user.id === hass.user.id &&
        this.hass.connection === hass.connection &&
        this.isConnected
      )
        this._info = info;
    } catch (err) {
      if (this.hass?.connection === hass.connection)
        this._error = errorMessage(err);
    }
  }
  private async _setOptOut(event: Event): Promise<void> {
    await this._saveOptOut((event.target as HTMLInputElement).checked);
  }
  private async _saveOptOut(optedOut: boolean): Promise<void> {
    const hass = this.hass;
    if (!hass || this._savingPrivacy) return;
    this._requestedOptOut = optedOut;
    this._savingPrivacy = true;
    this._privacyNote = "";
    this._retryPrivacy = false;
    this._error = "";
    this._privacyError = "";
    try {
      await setOptOut(hass, optedOut);
      if (
        this.hass?.user.id === hass.user.id &&
        this.hass.connection === hass.connection
      )
        this._privacyNote = "Your preference was saved.";
    } catch (err) {
      if (
        this.hass?.user.id === hass.user.id &&
        this.hass.connection === hass.connection
      ) {
        this._privacyError = errorMessage(err);
        this._retryPrivacy = true;
      }
    } finally {
      if (
        this.hass?.user.id === hass.user.id &&
        this.hass.connection === hass.connection
      ) {
        await this._refreshPrivacy();
        this._savingPrivacy = false;
      }
    }
  }
  private _privacyControls(info: WrappedInfo): TemplateResult {
    return html`<details class="privacy">
      <summary>My Wrapped privacy</summary>
      <label class="consent"
        ><input
          type="checkbox"
          .checked=${live(this._savingPrivacy ? this._requestedOptOut : info.user_opted_out)}
          ?disabled=${this._savingPrivacy}
          @change=${(event: Event) => {
            void this._setOptOut(event);
          }}
          aria-describedby="privacy-explanation"
        />Don’t generate mine</label
      >
      <p id="privacy-explanation">
        Opting out removes your saved personal recaps and leaves your person,
        phone data and attributed actions out of new recaps. Home Wrapped needs
        regeneration after privacy changes.
      </p>
      ${info.user_excluded_by_admin ? html`<p>An administrator has also excluded your data from Wrapped. Changing this preference does not override that exclusion.</p>` : nothing}
      <p role="status">
        ${this._savingPrivacy ? "Saving your preference…" : this._privacyNote}
      </p>
      ${this._privacyError ? html`<p class="error" role="alert">${this._privacyError}</p>` : nothing}
      ${
        this._retryPrivacy
          ? html`<button
              ?disabled=${this._savingPrivacy}
              @click=${() => {
                void this._saveOptOut(this._requestedOptOut);
              }}
            >
              Retry saving privacy preference
            </button>`
          : nothing
      }
      <ha-wrapped-sources
        .hass=${this.hass}
        .enabled=${info.has_user_wrapped}
        .revision=${info.privacy_revision}
      ></ha-wrapped-sources>
      <ha-wrapped-notifications
        .hass=${this.hass}
        .enabled=${info.has_user_wrapped}
        .revision=${info.privacy_revision}
      ></ha-wrapped-notifications>
    </details>`;
  }
  private _period(): PeriodRequest | null {
    if (this._kind === "month") return { year: this._year, month: this._month };
    if (this._kind === "custom") {
      if (!this._start || !this._end || this._end < this._start) return null;
      const end = new Date(`${this._end}T00:00:00Z`);
      end.setUTCDate(end.getUTCDate() + 1);
      if (!Number.isFinite(end.getTime())) return null;
      return {
        year: Number(this._start.slice(0, 4)),
        start: this._start,
        end: end.toISOString().slice(0, 10),
      };
    }
    return Number.isInteger(this._year) ? { year: this._year } : null;
  }
  private async _refreshStatus(): Promise<void> {
    const hass = this.hass;
    if (!hass || !this._info?.is_admin) return;
    const owner = hass.user.id,
      epoch = ++this._statusEpoch;
    const current = (): boolean =>
      this.isConnected &&
      this._statusEpoch === epoch &&
      this.hass?.connection === hass.connection &&
      this.hass.user.id === owner &&
      Boolean(this._info?.is_admin);
    try {
      const status = await getStatus(hass);
      if (current()) this._status = status;
      const period = this._period();
      const preview = period
        ? await getNarrationPreview(hass, this._scope, period)
        : null;
      if (current()) this._preview = preview;
    } catch (err) {
      if (current()) this._error = errorMessage(err);
    }
  }
  private async _regenerate(): Promise<void> {
    const period = this._period();
    if (!this.hass || !period || !this._info?.is_admin) return;
    try {
      await generate(this.hass, this._scope, period);
      await this._refreshStatus();
    } catch (err) {
      this._error = errorMessage(err);
    }
  }
  private _adminStatus(): TemplateResult {
    const recap = this._recap,
      status = this._status;
    return html`<section aria-label="Generation status">
      <h1>Generation status</h1>
      <button
        @click=${() => {
          void this._refreshStatus();
        }}
      >
        Refresh status
      </button>
      <button
        ?disabled=${status?.running}
        @click=${() => {
          void this._regenerate();
        }}
      >
        Regenerate selected recap
      </button>
      ${status?.jobs.map(
        (job) =>
          html`<section
            aria-label=${`${job.scope === "home" ? "Home" : "Personal"} ${periodLabel(job, this.hass?.language)} generation`}
          >
            <h2>
              ${job.scope === "home" ? "Home" : "Personal"}
              ${periodLabel(job, this.hass?.language)}
            </h2>
            <ha-wrapped-job-controls
              .hass=${this.hass}
              .job=${job}
              .canStop=${true}
              @refresh-job=${() => {
                void this._refreshStatus();
              }}
            ></ha-wrapped-job-controls>
          </section>`,
      )}
      ${status?.schedule?.error ? html`<p class="error" role="alert">${status.schedule.error}</p>` : nothing}
      ${status?.recovery?.restoring ? html`<p role="status">Checking interrupted generation before resuming…</p>` : nothing}
      ${status?.recovery?.error ? html`<p class="error" role="alert">${status.recovery.error}</p>` : nothing}
      ${
        status?.recorder
          ? html`<h2>Recorder</h2>
              <dl>
                <dt>Database</dt>
                <dd>${status.recorder.dialect}</dd>
                <dt>Schema</dt>
                <dd>
                  ${status.recorder.schema_version}
                  (${status.recorder.schema_supported ? "supported" : "detailed counting disabled"})
                </dd>
              </dl>`
          : nothing
      }
      <h2>Coverage</h2>
      ${
        recap
          ? html`<h3>By source</h3>
              <dl>
                ${Array.from(
                  new Set(
                    recap.cards.flatMap((card) => card.fact?.sources ?? []),
                  ),
                ).map((source) => {
                  const facts = recap.cards.flatMap((card) =>
                    card.fact?.sources.includes(source) ? [card.fact] : [],
                  );
                  const fractions = facts.map((f) => f.coverage.fraction);
                  return html`<dt>
                      ${({ S1: "Long-term statistics", S5: "Registries", S6: "Energy preferences", S8: "System and backups" } as Record<string, string>)[source] ?? source}
                    </dt>
                    <dd>
                      ${fractions.some((f) => f === null) ? "Historical completeness unknown" : `${String(Math.round(Math.min(...fractions.filter((f): f is number => f !== null)) * 100))}% of period hours observed`}.
                    </dd>`;
                })}
              </dl>
              <h3>By insight</h3>`
          : nothing
      }
      ${
        recap
          ? html`<dl>
              ${recap.cards
                .filter((card) => card.fact)
                .map(
                  (card) =>
                    html`<dt>${card.headline}</dt>
                      <dd>
                        ${card.fact?.coverage.fraction === null ? "Completeness unknown" : `${String(Math.round((card.fact?.coverage.fraction ?? 0) * 100))}% of hours`}.
                        ${card.fact?.coverage.note}
                      </dd>`,
                )}
            </dl>`
          : html`<p>Load a recap in the story view to inspect its coverage.</p>`
      }
      <h2>Skipped insights</h2>
      ${
        recap && Object.keys(recap.skipped).length
          ? html`<dl>
              ${Object.entries(recap.skipped).map(
                ([id, reason]) =>
                  html`<dt>${id.replaceAll("_", " ")}</dt>
                    <dd>${reason}</dd>`,
              )}
            </dl>`
          : html`<p>No skipped insight details are available.</p>`
      }
      ${
        recap && Object.keys(recap.unavailable).length
          ? html`<h2>Unavailable sources</h2>
              <dl>
                ${Object.entries(recap.unavailable).map(
                  ([id, reason]) =>
                    html`<dt>${id}</dt>
                      <dd>${reason}</dd>`,
                )}
              </dl>`
          : nothing
      }
      <h2>AI send preview</h2>
      ${this._narrationStatus(recap)}
      <p>Use Regenerate recap in the story view to make a new version.</p>
    </section>`;
  }
  private _narrationStatus(recap: Recap | null): TemplateResult {
    const preview = this._preview,
      narration = recap?.narration;
    if (!preview?.enabled)
      return html`<p>
        AI narration is off. Nothing is sent to an AI Task entity. Choose one in
        HA Wrapped's options to turn it on.
      </p>`;
    return html`${
      narration
        ? html`<p>
            This version's narration:
            ${NARRATION_STATUS[narration.status]}${
              narration.fallback?.length
                ? ` (${String(narration.fallback.length)} cards kept plain copy)`
                : ""
            }.
          </p>`
        : nothing
    }
    ${
      preview.preview
        ? html`<p>
              Regenerating sends this to
              <code>${preview.preview.entity_id}</code>, and nothing else:
            </p>
            <pre class="preview">${preview.preview.instructions}</pre>`
        : html`<p>Load a recap with insights to see what would be sent.</p>`
    }`;
  }
  protected override render(): TemplateResult {
    const info = this._info,
      request = this._period();
    return html`<header>
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button
        ><span>Wrapped</span>
      </header>
      <main>
        ${
          this._error
            ? html`<p class="error" role="alert">
                ${this._error}
                <button
                  @click=${() => {
                    this._connection = undefined;
                    this._error = "";
                    this.requestUpdate();
                  }}
                >
                  Retry connection
                </button>
              </p>`
            : nothing
        }
        ${
          info
            ? html`<div class="toolbar">
                  <label
                    >Recap<select
                      .value=${this._scope}
                      @change=${(e: Event) => {
                        this._scope = (e.target as HTMLSelectElement)
                          .value as Scope;
                        this._recap = null;
                      }}
                    >
                      ${info.can_view_home ? html`<option value="home">Home Wrapped</option>` : nothing}${info.can_set_privacy ? html`<option value="user">${info.has_user_wrapped ? "My Wrapped" : "My Wrapped (off)"}</option>` : nothing}
                    </select></label
                  >
                  <label
                    >Period<select
                      .value=${this._kind}
                      @change=${(e: Event) => {
                        this._kind = (e.target as HTMLSelectElement).value;
                        this._recap = null;
                      }}
                    >
                      <option value="year">Year</option>
                      <option value="month">Month</option>
                      <option value="custom">Custom dates</option>
                    </select></label
                  >
                  ${
                    this._kind !== "custom"
                      ? html`<label
                          >Year<input
                            type="number"
                            min="2000"
                            max=${new Date().getFullYear()}
                            .value=${String(this._year)}
                            @change=${(e: Event) => {
                              this._year = Number(
                                (e.target as HTMLInputElement).value,
                              );
                              this._recap = null;
                            }}
                        /></label>`
                      : nothing
                  }
                  ${
                    this._kind === "month"
                      ? html`<label
                          >Month<select
                            .value=${String(this._month)}
                            @change=${(e: Event) => {
                              this._month = Number(
                                (e.target as HTMLSelectElement).value,
                              );
                              this._recap = null;
                            }}
                          >
                            ${Array.from({ length: 12 }, (_, i) => html`<option value=${i + 1} .selected=${this._month === i + 1}>${new Date(2025, i, 1).toLocaleString(this.hass?.language, { month: "long" })}</option>`)}
                          </select></label
                        >`
                      : nothing
                  }
                  ${
                    this._kind === "custom"
                      ? html`<label
                            >From<input
                              type="date"
                              .value=${this._start}
                              @change=${(e: Event) => {
                                this._start = (
                                  e.target as HTMLInputElement
                                ).value;
                                this._recap = null;
                              }} /></label
                          ><label
                            >Through<input
                              type="date"
                              .value=${this._end}
                              @change=${(e: Event) => {
                                this._end = (
                                  e.target as HTMLInputElement
                                ).value;
                                this._recap = null;
                              }}
                          /></label>`
                      : nothing
                  }
                  ${
                    info.is_admin
                      ? html`<button
                          class="view"
                          @click=${() => {
                            this._view =
                              this._view === "story" ? "status" : "story";
                            if (this._view === "status")
                              void this._refreshStatus();
                          }}
                        >
                          ${this._view === "story" ? "Generation status" : "Back to story"}
                        </button>`
                      : nothing
                  }
                </div>
                ${info.can_set_privacy ? this._privacyControls(info) : nothing}
                <div ?hidden=${this._view !== "story"}>
                  ${
                    !(this._scope === "home"
                      ? info.can_view_home
                      : info.has_user_wrapped)
                      ? html`<p>
                          ${this._scope === "home" ? "Home Wrapped is available to administrators." : "My Wrapped is off."}
                        </p>`
                      : request
                        ? html`<ha-wrapped-tile
                            .suspended=${this._view !== "story"}
                            .hass=${this.hass}
                            scope=${this._scope}
                            .request=${request}
                            mode="story"
                            .start=${this._card}
                            .engine=${info.engine ?? 0}
                            .automatic=${info.auto_generate ?? false}
                            ?can-generate=${this._scope === "user" || info.can_generate_home}
                            @recap-loaded=${(e: CustomEvent<Recap | null>) => {
                              this._recap = e.detail;
                            }}
                          ></ha-wrapped-tile>`
                        : html`<p>Choose a valid date range.</p>`
                  }
                </div>
                ${this._view === "status" && info.is_admin ? this._adminStatus() : nothing}`
            : html`<p role="status">Loading Wrapped…</p>`
        }
      </main>`;
  }
}
