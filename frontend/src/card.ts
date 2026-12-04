import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { errorMessage, getInfo, subscribeJobs } from "./api.js";
import { brand } from "./styles.js";
import type { CardConfig, HomeAssistant, Scope, WrappedInfo } from "./types.js";

export class WrappedCard extends LitElement {
  static override properties = {
    hass: { attribute: false },
    _config: { state: true },
    _info: { state: true },
    _error: { state: true },
  };
  static override styles = [
    brand,
    css`
      :host {
        display: block;
      }
      .body {
        padding: 16px;
      }
      a {
        display: inline-block;
        padding: 12px 0;
        font-weight: 700;
        color: var(--primary-color, #14213d);
      }
      a:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      .error {
        color: var(--error-color, #b00020);
        padding: 16px;
      }
    `,
  ];
  hass?: HomeAssistant;
  private _config: CardConfig = {
    type: "custom:ha-wrapped-card",
    scope: "me",
    mode: "teaser",
  };
  private _info: WrappedInfo | null = null;
  private _error = "";
  private _unsubscribe: Promise<() => Promise<void>> | undefined;
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    void this._unsubscribe?.then((stop) => stop()).catch(() => undefined);
    this._unsubscribe = undefined;
    this._connection = undefined;
  }
  private _owner = "";
  private _connection: HomeAssistant["connection"] | undefined;
  static getStubConfig(): CardConfig {
    return { type: "custom:ha-wrapped-card", scope: "me", mode: "teaser" };
  }
  static getConfigElement(): Promise<HTMLElement> {
    return Promise.resolve(document.createElement("ha-wrapped-card-editor"));
  }
  setConfig(config: CardConfig): void {
    if (
      config.scope !== undefined &&
      !["home", "me", "user"].includes(config.scope)
    )
      throw new Error("Choose scope home or me.");
    if (config.mode !== undefined && !["teaser", "story"].includes(config.mode))
      throw new Error("Choose mode teaser or story.");
    if (
      config.controls !== undefined &&
      !["playback", "none"].includes(config.controls)
    )
      throw new Error("Choose controls playback or none.");
    if (
      config.period &&
      (!Number.isInteger(config.period.year) || config.period.year < 2000)
    )
      throw new Error("Choose a valid period year.");
    this._config = { ...config };
  }
  getCardSize(): number {
    return this._config.mode === "story" ? 8 : 3;
  }
  protected override willUpdate(): void {
    const hass = this.hass;
    if (
      !hass ||
      (this._owner === hass.user.id && this._connection === hass.connection)
    )
      return;
    this._owner = hass.user.id;
    this._connection = hass.connection;
    this._info = null;
    this._error = "";
    void this._unsubscribe?.then((stop) => stop()).catch(() => undefined);
    this._unsubscribe = subscribeJobs(
      hass,
      () => undefined,
      () => {
        this._info = null;
        void this._refreshInfo(hass);
      },
    );
    this._unsubscribe.catch((err: unknown) => {
      this._error = errorMessage(err);
    });
    void this._refreshInfo(hass);
  }
  private async _refreshInfo(hass: HomeAssistant): Promise<void> {
    await getInfo(hass)
      .then((info) => {
        if (
          this.hass?.user.id === hass.user.id &&
          this.hass.connection === hass.connection &&
          this.isConnected
        )
          this._info = info;
      })
      .catch((err: unknown) => {
        if (
          this.hass?.user.id === hass.user.id &&
          this.hass.connection === hass.connection
        )
          this._error = errorMessage(err);
      });
  }
  protected override render(): TemplateResult {
    if (this._error)
      return html`<ha-card
        ><p class="error" role="alert">${this._error}</p></ha-card
      >`;
    const info = this._info;
    if (!this.hass || !info)
      return html`<ha-card
        ><p class="body" role="status">Loading Wrapped…</p></ha-card
      >`;
    const scope: Scope = this._config.scope === "home" ? "home" : "user";
    if (!(scope === "home" ? info.can_view_home : info.has_user_wrapped))
      return html`${nothing}`;
    return html`<ha-card
      ><div class="body">
        <ha-wrapped-tile
          .hass=${this.hass}
          scope=${scope}
          .request=${this._config.period ?? { year: info.default_year }}
          mode=${this._config.mode ?? "teaser"}
          .controls=${this._config.controls ?? "playback"}
          .autoplay=${this._config.autoplay ?? false}
          ?can-generate=${scope === "user" || info.can_generate_home}
        ></ha-wrapped-tile>
        <a
          href="/wrapped"
          @click=${(event: Event) => {
            event.preventDefault();
            history.pushState(null, "", "/wrapped");
            window.dispatchEvent(
              new CustomEvent("location-changed", {
                detail: { replace: false },
              }),
            );
          }}
          >Open Wrapped</a
        >
      </div></ha-card
    >`;
  }
}

export class WrappedCardEditor extends LitElement {
  static override properties = { _config: { state: true } };
  static override styles = css`
    label {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin: 16px 0;
    }
    label.check {
      flex-direction: row;
      align-items: center;
    }
    label.check input {
      width: 20px;
      height: 20px;
      padding: 0;
    }
    select,
    input {
      font: inherit;
      padding: 12px;
      color: var(--primary-text-color);
      background: var(--card-background-color);
      border: 1px solid var(--divider-color);
      border-radius: 6px;
    }
  `;
  private _config: CardConfig = WrappedCard.getStubConfig();
  setConfig(config: CardConfig): void {
    this._config = { ...config };
  }
  private _change(patch: Partial<CardConfig>): void {
    this._config = { ...this._config, ...patch };
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      }),
    );
  }
  protected override render(): TemplateResult {
    return html`<label
        >Recap<select
          .value=${this._config.scope === "home" ? "home" : "me"}
          @change=${(e: Event) => {
            this._change({
              scope: (e.target as HTMLSelectElement).value as "home" | "me",
            });
          }}
        >
          <option value="me">My Wrapped</option>
          <option value="home">Home Wrapped</option>
        </select></label
      >
      <label
        >Display<select
          .value=${this._config.mode ?? "teaser"}
          @change=${(e: Event) => {
            this._change({
              mode: (e.target as HTMLSelectElement).value as "teaser" | "story",
            });
          }}
        >
          <option value="teaser">Teaser</option>
          <option value="story">Inline story</option>
        </select></label
      >
      ${
        this._config.mode === "story"
          ? html`<label
                >Controls<select
                  .value=${this._config.controls ?? "playback"}
                  @change=${(e: Event) => {
                    this._change({
                      controls: (e.target as HTMLSelectElement).value as
                        "playback" | "none",
                    });
                  }}
                >
                  <option value="playback">Playback buttons</option>
                  <option value="none">None (tap and swipe only)</option>
                </select></label
              >
              <label class="check"
                ><input
                  type="checkbox"
                  .checked=${this._config.autoplay ?? false}
                  @change=${(e: Event) => {
                    this._change({
                      autoplay: (e.target as HTMLInputElement).checked,
                    });
                  }}
                />Autoplay and loop</label
              >`
          : nothing
      }
      <label
        >Period<select
          .value=${this._config.period?.start ? "custom" : this._config.period?.month ? "month" : "year"}
          @change=${(e: Event) => {
            const kind = (e.target as HTMLSelectElement).value;
            const year = this._config.period?.year ?? new Date().getFullYear();
            this._change({
              period:
                kind === "month"
                  ? { year, month: 1 }
                  : kind === "custom"
                    ? {
                        year,
                        start: `${String(year)}-01-01`,
                        end: `${String(year + 1)}-01-01`,
                      }
                    : { year },
            });
          }}
        >
          <option value="year">Year</option>
          <option value="month">Month</option>
          <option value="custom">Custom dates</option>
        </select></label
      >
      <label
        >Year<input
          type="number"
          ?disabled=${Boolean(this._config.period?.start)}
          min="2000"
          .value=${String(this._config.period?.year ?? new Date().getFullYear())}
          @change=${(e: Event) => {
            this._change({
              period: {
                ...this._config.period,
                year: Number((e.target as HTMLInputElement).value),
              },
            });
          }}
      /></label>
      ${
        this._config.period?.month
          ? html`<label
              >Month<select
                .value=${String(this._config.period.month)}
                @change=${(e: Event) => {
                  this._change({
                    period: {
                      year:
                        this._config.period?.year ?? new Date().getFullYear(),
                      month: Number((e.target as HTMLSelectElement).value),
                    },
                  });
                }}
              >
                ${Array.from({ length: 12 }, (_, i) => html`<option value=${i + 1}>${new Date(2025, i, 1).toLocaleString(undefined, { month: "long" })}</option>`)}
              </select></label
            >`
          : nothing
      }
      ${
        this._config.period?.start
          ? html`<label
                >From<input
                  type="date"
                  .value=${this._config.period.start}
                  @change=${(e: Event) => {
                    const start = (e.target as HTMLInputElement).value;
                    if (start)
                      this._change({
                        period: {
                          year: Number(start.slice(0, 4)),
                          start,
                          end: this._config.period?.end ?? "",
                        },
                      });
                  }}
              /></label>
              <label
                >Until (not including)<input
                  type="date"
                  .value=${this._config.period.end ?? ""}
                  @change=${(e: Event) => {
                    const end = (e.target as HTMLInputElement).value;
                    if (end)
                      this._change({
                        period: {
                          year: this._config.period?.year ?? 2025,
                          start: this._config.period?.start ?? "",
                          end,
                        },
                      });
                  }}
              /></label>`
          : nothing
      }`;
  }
}
