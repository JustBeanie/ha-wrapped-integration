import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { ifDefined } from "lit/directives/if-defined.js";
import {
  errorMessage,
  generate,
  getRecap,
  getStatus,
  latestJob,
  periodLabel,
  recapQuery,
  samePeriod,
  soFarNote,
} from "./api.js";
import { followJobs } from "./live.js";
import { hasNarration, narratedCards } from "./narration.js";
import { brand } from "./styles.js";
import { displayValue, displayUnit, displayContext } from "./visuals.js";
import type {
  HomeAssistant,
  Job,
  PeriodRequest,
  Recap,
  SaveToMedia,
  Scope,
  StoryCard,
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
    controls: { type: String },
    autoplay: { type: Boolean },
    inCard: { type: Boolean, attribute: "in-card" },
    engine: { type: Number },
    automatic: { type: Boolean },
    start: { attribute: false },
    _recap: { state: true },
    _job: { state: true },
    _error: { state: true },
    _loading: { state: true },
    _pending: { state: true },
    _jobError: { state: true },
    _plain: { state: true },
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
      /* Controls handed to the story's "More options" menu look like menu items. */
      [slot="menu"] {
        display: flex;
        align-items: center;
        gap: 10px;
        width: 100%;
        text-align: left;
        border: 0;
        border-radius: 10px;
        background: transparent;
        color: inherit;
        padding: 10px 12px;
        min-height: 44px;
        font-size: 15px;
      }
      p.note[slot="menu"] {
        margin: 0;
        font-size: 13px;
        opacity: 0.8;
        min-height: 0;
      }
      .so-far {
        flex-basis: 100%;
        margin: 0;
      }
      a.open:not([slot]) {
        display: inline-block;
        padding: 12px 0;
        font-weight: 700;
        color: var(--primary-color, #14213d);
      }
      a.open:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      a[slot="menu"] {
        color: inherit;
        font-weight: inherit;
        text-decoration: none;
      }
      button[slot="menu"]:hover,
      a[slot="menu"]:hover {
        background: var(--secondary-background-color, #eef0f3);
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
  controls: "playback" | "none" = "playback";
  autoplay = false;
  /**
   * On a dashboard card: offer "Open Wrapped" (in the story menu, or under the teaser), and keep
   * an inline story's footer to its controls once the recap is ready.
   */
  inCard = false;
  /** The current engine revision; a recap made by an older one gets a quiet note. */
  engine = 0;
  /** Whether year recaps are made on their own, for the note on an unfinished one. */
  automatic = false;
  /** The id of the card the story opens at; an unknown id opens at the first card. */
  start: string | undefined;
  private _recap: Recap | null = null;
  private _job: Job | null = null;
  private _error = "";
  private _loading = true;
  private _pending = false;
  private _jobError = "";
  private _plain = false;
  private _narrated: { recap: Recap; cards: StoryCard[] } | undefined;
  /** Same array between renders, so the story keeps its position. */
  private _storyCards(recap: Recap): StoryCard[] {
    if (this._plain || !hasNarration(recap)) return recap.cards;
    if (this._narrated?.recap !== recap)
      this._narrated = { recap, cards: narratedCards(recap) };
    return this._narrated.cards;
  }
  private _session = 0;
  private _jobRevision = 0;
  private _statusEpoch = 0;
  private _key = "";
  private _epoch = 0;
  private _connection: HomeAssistant["connection"] | undefined;
  private _owner = "";
  private _stopJobs: (() => void) | undefined;
  private _feedFailed = false;
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._epoch++;
    this._session++;
    this._closeSubscription();
    this._key = "";
  }
  private _closeSubscription(): void {
    this._stopJobs?.();
    this._stopJobs = undefined;
    this._feedFailed = false;
    this._connection = undefined;
  }
  protected override willUpdate(): void {
    const hass = this.hass;
    if (!hass) return;
    if (this._connection !== hass.connection || this._owner !== hass.user.id) {
      this._session++;
      this._key = "";
      this._closeSubscription();
      this._connection = hass.connection;
      this._owner = hass.user.id;
      this._follow(hass);
    }
    const key = `${hass.user.id}:${this.scope}:${JSON.stringify(this.request)}`;
    if (key !== this._key) {
      this._session++;
      this._key = key;
      this._recap = null;
      this._job = null;
      this._pending = false;
      this._jobError = "";
      void this._load();
      void this._refreshJob();
    }
  }
  private _follow(hass: HomeAssistant): void {
    const owner = hass.user.id;
    const current = (): boolean =>
      this.isConnected &&
      this.hass?.connection === hass.connection &&
      this.hass.user.id === owner;
    this._stopJobs = followJobs(hass, {
      job: (job) => {
        if (
          !current() ||
          job.scope !== this.scope ||
          !samePeriod(job, this.request) ||
          (job.scope === "user" && job.user_id !== this.hass?.user.id)
        )
          return;
        this._jobRevision++;
        this._job = latestJob(this._job, job);
        if (job.state === "ready") void this._load();
        if (job.state === "error")
          this._error =
            "Generation failed. Try again or check Home Assistant's logs.";
      },
      privacy: () => {
        if (!current()) return;
        this._recap = null;
        this._job = null;
        void this._load();
      },
      live: () => {
        if (!current()) return;
        void this._load(true);
        void this._refreshJob();
      },
      failed: (err) => {
        if (!current()) return;
        this._feedFailed = true;
        this._error = errorMessage(err);
      },
    });
  }
  private async _refreshJob(): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    const session = this._session,
      revision = this._jobRevision;
    const owner = hass.user.id;
    const epoch = ++this._statusEpoch;
    const current = (): boolean =>
      this.isConnected &&
      this._session === session &&
      this.hass?.user.id === owner &&
      this._statusEpoch === epoch &&
      this.hass.connection === hass.connection;
    try {
      const status = await getStatus(hass);
      if (!current()) return;
      if (revision === this._jobRevision) {
        const job = status.jobs.find(
          (candidate) =>
            candidate.scope === this.scope &&
            samePeriod(candidate, this.request) &&
            (candidate.scope === "home" ||
              candidate.user_id === this.hass?.user.id),
        );
        this._job = job ? latestJob(this._job, job) : null;
      }
      this._jobError = "";
    } catch {
      if (current())
        this._jobError = "Generation status could not be loaded. Try again.";
    }
  }
  /** With `keep`, a recap already on screen stays there while it is checked for changes. */
  private async _load(keep = false): Promise<void> {
    if (!this.hass) return;
    const epoch = ++this._epoch;
    if (!keep || !this._recap) this._loading = true;
    try {
      const recap = await getRecap(this.hass, this.scope, this.request);
      if (epoch !== this._epoch || !this.isConnected) return;
      // The same recap again must not send the story back to its first card.
      if (JSON.stringify(recap) !== JSON.stringify(this._recap))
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
  private _retry(): void {
    if (this._feedFailed && this.hass) {
      this._stopJobs?.();
      this._feedFailed = false;
      this._follow(this.hass);
      void this._refreshJob();
    }
    void this._load(true);
  }
  private async _generate(): Promise<void> {
    if (!this.hass || this._pending) return;
    this._pending = true;
    this._error = "";
    const session = this._session,
      revision = this._jobRevision;
    try {
      const job = await generate(this.hass, this.scope, this.request);
      if (session !== this._session || !this.isConnected) return;
      if (revision === this._jobRevision || this._job?.job_id === job.job_id)
        this._job = latestJob(this._job, job);
      if (job.state === "ready") await this._load();
    } catch (err) {
      if (session === this._session) this._error = errorMessage(err);
    } finally {
      if (session === this._session) this._pending = false;
    }
  }
  /**
   * One closure for the tile's lifetime: Home Assistant replaces `hass` on every state update,
   * and a new function each time would re-render the story for nothing. It reads the current
   * hass, scope and period when called.
   */
  private readonly _save: SaveToMedia = async (file, { title, names }) => {
    const { hass, scope, request } = this;
    if (!hass?.fetchWithAuth)
      throw new Error("This image could not be saved to Media. Try again.");
    const query = recapQuery(scope, request);
    query.set("title", title);
    query.set("names", names ? "1" : "0");
    const response = await hass.fetchWithAuth(
      `/api/ha_wrapped/media?${query.toString()}`,
      { method: "POST", body: file, headers: { "Content-Type": file.type } },
    );
    if (!response.ok)
      throw new Error(
        response.status === 413
          ? "That file is too large to save to Media."
          : "This image could not be saved to Media. Try again.",
      );
  };
  /** Absent where the frontend can't make authenticated uploads. */
  private _saveMedia(): SaveToMedia | undefined {
    return this.hass?.fetchWithAuth ? this._save : undefined;
  }
  /** Open the panel at the recap this card shows. */
  private _openLink(slot?: string): TemplateResult {
    const href = `/wrapped?${recapQuery(this.scope, this.request).toString()}`;
    return html`<a
      class="open"
      slot=${ifDefined(slot)}
      href=${href}
      @click=${(event: Event) => {
        event.preventDefault();
        history.pushState(null, "", href);
        window.dispatchEvent(
          new CustomEvent("location-changed", { detail: { replace: false } }),
        );
      }}
      >Open Wrapped</a
    >`;
  }
  private _generateButton(busy: boolean, slot?: string): TemplateResult {
    return html`<button
      slot=${ifDefined(slot)}
      ?disabled=${busy}
      @click=${() => {
        void this._generate();
      }}
    >
      ${this._recap ? "Regenerate recap" : "Generate recap"}
    </button>`;
  }
  protected override render(): TemplateResult {
    const recap = this._recap;
    const busy = this._pending || this._job?.state === "generating";
    const top = recap?.cards.find((card) => card.fact);
    const story = Boolean(recap) && this.mode === "story" && !this._loading;
    const soFar =
      recap && !this._loading
        ? soFarNote(recap, this.request, {
            language: this.hass?.language ?? "en",
            automatic: this.automatic,
            canGenerate: this.canGenerate,
          })
        : "";
    return html`${
        this._error
          ? html`<p class="error" role="alert">
              ${this._error}
              <button
                @click=${() => {
                  this._retry();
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
                .cards=${this._storyCards(recap)}
                .language=${this.hass?.language ?? "en"}
                .suspended=${this.suspended}
                .controls=${this.controls}
                .autoplay=${this.autoplay}
                .start=${this.start}
                .saveMedia=${this._saveMedia()}
                >${
                  hasNarration(recap)
                    ? html`<label slot="menu">
                        <input
                          type="checkbox"
                          .checked=${!this._plain}
                          @change=${(event: Event) => {
                            this._plain = !(event.target as HTMLInputElement)
                              .checked;
                          }}
                        />
                        AI narration
                      </label>`
                    : nothing
                }${
                  this.canGenerate && (recap.engine ?? 0) < this.engine
                    ? html`<p slot="menu" class="note">
                        New in this version: regenerate for the latest cards.
                      </p>`
                    : nothing
                }${
                  soFar && this.inCard
                    ? html`<p slot="menu" class="note">${soFar}</p>`
                    : nothing
                }${this.canGenerate ? this._generateButton(busy, "menu") : nothing}${
                  this.inCard ? this._openLink("menu") : nothing
                }</ha-wrapped-story
              >`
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
        ${soFar && !this.inCard ? html`<p class="so-far">${soFar}</p>` : nothing}
        ${this.canGenerate && !story ? this._generateButton(busy) : nothing}
        ${this.inCard && !story ? this._openLink() : nothing}
        ${this._pending && !this._job ? html`<p role="status">Starting generation…</p>` : nothing}
      </div>
      ${
        this.inCard && story && this._job?.state === "ready"
          ? nothing
          : html`<ha-wrapped-job-controls
              .hass=${this.hass}
              .job=${this._job}
              .canStop=${this.canGenerate}
              @refresh-job=${() => {
                void this._refreshJob();
              }}
            ></ha-wrapped-job-controls>`
      }
      ${
        this._jobError
          ? html`<p class="error" role="alert">
              ${this._jobError}
              <button
                @click=${() => {
                  void this._refreshJob();
                }}
              >
                Retry generation status
              </button>
            </p>`
          : nothing
      }`;
  }
}
