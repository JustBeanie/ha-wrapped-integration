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
  override connectedCallback(): void {
    super.connectedCallback();
    // Moving between views reconnects without a new hass; subscribe again.
    if (!this._connection) this.requestUpdate();
  }
  override disconnectedCallback(): void {
    super.disconnectedCallback();
    void this._unsubscribe?.then((stop) => stop()).catch(() => undefined);
    this._unsubscribe = undefined;
    this._owner = "";
    this._connection = undefined;
  }
  private _owner = "";
  private _connection: HomeAssistant["connection"] | undefined;
  static getStubConfig(): CardConfig {
    return { type: "custom:ha-wrapped-card", scope: "me", mode: "teaser" };
  }
  static async getConfigElement(): Promise<HTMLElement> {
    // The editor only opens in the dashboard editor, so it loads on first use.
    const { WrappedCardEditor } = await import("./card-editor.js");
    if (!customElements.get("ha-wrapped-card-editor"))
      customElements.define("ha-wrapped-card-editor", WrappedCardEditor);
    return document.createElement("ha-wrapped-card-editor");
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
          in-card
          .engine=${info.engine ?? 0}
        ></ha-wrapped-tile></div
    ></ha-card>`;
  }
}
