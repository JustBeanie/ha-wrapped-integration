import { LitElement, css, html, nothing, type PropertyValues, type TemplateResult } from "lit";

import { errorMessage, getInfo } from "./api.js";
import { brand } from "./styles.js";
import type { HomeAssistant, WrappedInfo } from "./types.js";

/** The "Wrapped" sidebar panel. M1 shell: greets the user and shows their recaps. */
export class WrappedPanel extends LitElement {
  static override properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    _info: { state: true },
    _error: { state: true },
  };

  static override styles = [
    brand,
    css`
      :host {
        display: block;
        min-height: 100%;
        background: var(--primary-background-color);
        color: var(--primary-text-color);
      }
      header {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px;
        border-bottom: 1px solid var(--divider-color);
        font-size: 20px;
      }
      main {
        max-width: 880px;
        margin: 0 auto;
        padding: 28px 16px 48px;
      }
      h1 {
        font-size: 34px;
        font-weight: 800;
        margin: 0 0 6px;
      }
      p.lede {
        margin: 0 0 24px;
        color: var(--secondary-text-color);
        font-size: 16px;
      }
      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
        gap: 16px;
      }
      .error {
        color: var(--error-color);
      }
    `,
  ];

  hass?: HomeAssistant;
  narrow = false;
  private _info: WrappedInfo | null = null;
  private _error = "";

  protected override willUpdate(changed: PropertyValues<this>): void {
    if (changed.has("hass") && this.hass && !this._info && !this._error) {
      getInfo(this.hass).then(
        (info) => (this._info = info),
        (err: unknown) => (this._error = errorMessage(err)),
      );
    }
  }

  protected override render(): TemplateResult {
    const hass = this.hass;
    const info = this._info;
    const firstName = hass?.user.name.split(" ")[0] ?? "";
    return html`
      <header>
        <ha-menu-button .hass=${hass} .narrow=${this.narrow}></ha-menu-button>
        <span>Wrapped</span>
      </header>
      <main>
        <h1>Hi${firstName ? `, ${firstName}` : ""}.</h1>
        <p class="lede">Your home's year, unwrapped.</p>
        ${this._error ? html`<p class="error" role="alert">${this._error}</p>` : nothing}
        ${hass && info
          ? html`<div class="grid">
              ${info.has_user_wrapped
                ? html`<ha-wrapped-tile
                    .hass=${hass}
                    scope="user"
                    .year=${info.default_year}
                    can-generate
                  ></ha-wrapped-tile>`
                : nothing}
              ${info.can_view_home
                ? html`<ha-wrapped-tile
                    .hass=${hass}
                    scope="home"
                    .year=${info.default_year}
                    ?can-generate=${info.can_generate_home}
                  ></ha-wrapped-tile>`
                : nothing}
            </div>`
          : nothing}
      </main>
    `;
  }
}
