import { LitElement, css, html, nothing, type PropertyValues, type TemplateResult } from "lit";

import { errorMessage, getInfo } from "./api.js";
import { brand } from "./styles.js";
import type { CardConfig, HomeAssistant, Scope, WrappedInfo } from "./types.js";

const PANEL_PATH = "/wrapped";

/** `custom:ha-wrapped-card`. M1 shell: a teaser for one recap that opens the panel. */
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
      a {
        display: block;
        margin-top: 8px;
        text-align: right;
        font-weight: 700;
        color: var(--primary-color);
        text-decoration: none;
      }
      a:focus-visible {
        outline: 2px solid var(--primary-color);
        outline-offset: 2px;
      }
      .error {
        padding: 16px;
        color: var(--error-color);
      }
    `,
  ];

  hass?: HomeAssistant;
  private _config: CardConfig = { type: "custom:ha-wrapped-card" };
  private _info: WrappedInfo | null = null;
  private _error = "";

  static getStubConfig(): CardConfig {
    return { type: "custom:ha-wrapped-card", scope: "user" };
  }

  setConfig(config: { type: string; scope?: string }): void {
    const { scope } = config;
    if (scope === undefined) {
      this._config = { type: config.type };
    } else if (scope === "home" || scope === "user") {
      this._config = { type: config.type, scope };
    } else {
      throw new Error("scope must be 'home' or 'user'");
    }
  }

  getCardSize(): number {
    return 3;
  }

  protected override willUpdate(changed: PropertyValues<this>): void {
    if (changed.has("hass") && this.hass && !this._info && !this._error) {
      getInfo(this.hass).then(
        (info) => (this._info = info),
        (err: unknown) => (this._error = errorMessage(err)),
      );
    }
  }

  private _open(ev: Event): void {
    ev.preventDefault();
    history.pushState(null, "", PANEL_PATH);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  protected override render(): TemplateResult {
    if (this._error) return html`<ha-card><div class="error">${this._error}</div></ha-card>`;
    const info = this._info;
    if (!this.hass || !info) return html`<ha-card></ha-card>`;
    const scope: Scope = this._config.scope ?? "user";
    const visible = scope === "home" ? info.can_view_home : info.has_user_wrapped;
    if (!visible) return html`${nothing}`;
    return html`
      <ha-card>
        <ha-wrapped-tile
          .hass=${this.hass}
          scope=${scope}
          .year=${info.default_year}
          ?can-generate=${scope === "user" || info.can_generate_home}
        ></ha-wrapped-tile>
      </ha-card>
      <a href=${PANEL_PATH} @click=${(ev: Event) => { this._open(ev); }}>Open Wrapped</a>
    `;
  }
}
