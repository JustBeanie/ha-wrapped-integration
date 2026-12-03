import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { live } from "lit/directives/live.js";
import { errorMessage, getSources, setSources } from "./api.js";
import type { HomeAssistant, PersonalSources, SourceOptions } from "./types.js";

export class WrappedSources extends LitElement {
  static override properties = {
    hass: { attribute: false },
    enabled: { type: Boolean },
    revision: { type: Number },
    _data: { state: true },
    _loading: { state: true },
    _saving: { state: true },
    _error: { state: true },
    _note: { state: true },
  };
  static override styles = css`
    :host {
      display: block;
      font-size: 16px;
    }
    h3 {
      font-size: 18px;
      margin: 28px 0 8px;
      text-wrap: balance;
    }
    p {
      max-width: 65ch;
      line-height: 1.5;
      overflow-wrap: anywhere;
    }
    fieldset {
      padding: 0;
      border: 0;
      margin: 20px 0;
      min-width: 0;
    }
    legend {
      font-weight: 650;
      margin-bottom: 6px;
    }
    label {
      display: flex;
      gap: 8px;
      align-items: center;
      min-height: 44px;
      cursor: pointer;
      overflow-wrap: anywhere;
    }
    input {
      width: 24px;
      height: 24px;
      flex: none;
      margin: 10px 8px 10px 0;
      accent-color: var(--wrapped-knot, #e2473a);
    }
    button {
      min-height: 44px;
      padding: 10px 12px;
      font: inherit;
      color: inherit;
      background: var(--card-background-color, #fff);
      border: 1px solid var(--divider-color, #9399a4);
      border-radius: 8px;
      cursor: pointer;
    }
    input:focus-visible,
    button:focus-visible {
      outline: 3px solid var(--wrapped-knot, #e2473a);
      outline-offset: 3px;
    }
    :disabled {
      cursor: default;
    }
    .error {
      color: var(--error-color, #b00020);
    }
  `;
  hass?: HomeAssistant;
  enabled = true;
  revision = 0;
  private _data: SourceOptions | null = null;
  private _loading = true;
  private _saving = false;
  private _error = "";
  private _note = "";
  private _wanted: PersonalSources | null = null;
  private _retry: PersonalSources | null = null;
  private _owner = "";
  private _connection: HomeAssistant["connection"] | undefined;
  private _revision = -1;
  private _enabled = true;
  private _epoch = 0;

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._epoch++;
    this._connection = undefined;
  }

  protected override willUpdate(): void {
    const hass = this.hass;
    if (!hass) return;
    const identityChanged =
      this._owner !== hass.user.id || this._connection !== hass.connection;
    const availabilityChanged = this._enabled !== this.enabled;
    if (
      !identityChanged &&
      !availabilityChanged &&
      this._revision === this.revision
    )
      return;
    this._owner = hass.user.id;
    this._connection = hass.connection;
    this._revision = this.revision;
    this._enabled = this.enabled;
    if (identityChanged || availabilityChanged) {
      this._data = null;
      this._saving = false;
      this._wanted = null;
      this._retry = null;
      this._note = "";
    }
    if (!this._saving) void this._load();
  }

  private async _load(): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    const epoch = ++this._epoch;
    this._loading = true;
    this._error = "";
    try {
      const data = await getSources(hass);
      if (epoch === this._epoch && this.isConnected) this._data = data;
    } catch (err) {
      if (epoch === this._epoch) this._error = errorMessage(err);
    } finally {
      if (epoch === this._epoch) this._loading = false;
    }
  }

  private async _save(sources: PersonalSources): Promise<void> {
    const hass = this.hass;
    if (!hass || !this.enabled || !this._data?.enabled || this._saving) return;
    const epoch = this._epoch;
    this._saving = true;
    this._wanted = sources;
    this._retry = null;
    this._error = this._note = "";
    try {
      const saved = await setSources(hass, sources);
      if (epoch !== this._epoch || !this.isConnected) return;
      this._data = { ...this._data, sources: saved };
      this._note =
        "Your sources were saved. Regenerate your recap to use them.";
    } catch (err) {
      if (epoch !== this._epoch) return;
      this._error = errorMessage(err);
      this._retry = sources;
    } finally {
      if (epoch === this._epoch) {
        this._saving = false;
        this._wanted = null;
      }
    }
  }

  private _list(
    domain: "calendar" | "todo",
    sources: PersonalSources,
  ): TemplateResult {
    const key = domain === "calendar" ? "calendars" : "todos";
    const candidates =
      this._data?.candidates.filter(
        (candidate) => candidate.domain === domain,
      ) ?? [];
    return html`<fieldset ?disabled=${this._saving}>
      <legend>
        ${domain === "calendar" ? "Your calendars" : "Your to-do lists"}
      </legend>
      ${
        candidates.length
          ? candidates.map(
              (candidate) =>
                html`<label
                  ><input
                    type="checkbox"
                    .checked=${live(sources[key].includes(candidate.entity_id))}
                    @change=${(event: Event) => {
                      const selected = (event.target as HTMLInputElement)
                        .checked;
                      void this._save({
                        ...sources,
                        [key]: selected
                          ? [...sources[key], candidate.entity_id]
                          : sources[key].filter(
                              (id) => id !== candidate.entity_id,
                            ),
                      });
                    }}
                  />${candidate.name}</label
                >`,
            )
          : html`<p>
              No readable ${domain === "calendar" ? "calendars" : "to-do lists"}
              are available.
            </p>`
      }
    </fieldset>`;
  }

  protected override render(): TemplateResult {
    const sources = this._wanted ?? this._data?.sources;
    return html`<h3>Sources for My Wrapped</h3>
      ${
        !this.enabled || this._data?.enabled === false
          ? html`<p>
              Your personal sources are off while your data is excluded from
              Wrapped.
            </p>`
          : this._loading
            ? html`<p role="status">Loading your sources…</p>`
            : sources
              ? html`
                  <p>
                    Person and phone data use Home Assistant’s user mapping.
                    Choose only calendars and lists that belong to you. No
                    titles or coordinates are saved in your recap.
                  </p>
                  ${this._list("calendar", sources)}
                  <p>
                    Calendar counts show scheduled events, without assuming you
                    attended. To-do counts include retained items with a dated
                    completion.
                  </p>
                  ${this._list("todo", sources)}
                  <label
                    ><input
                      type="checkbox"
                      .checked=${live(sources.share_manual_actions)}
                      ?disabled=${this._saving}
                      aria-describedby="share-explanation"
                      @change=${(event: Event) => {
                        void this._save({
                          ...sources,
                          share_manual_actions: (
                            event.target as HTMLInputElement
                          ).checked,
                        });
                      }}
                    />Include my manual changes in the household
                    comparison</label
                  >
                  <p id="share-explanation">
                    Off by default. A personal recap can show your share of
                    manual changes only when every participating user enables
                    this comparison. Other users’ names and individual counts
                    are not shown.
                  </p>
                `
              : nothing
      }
      <p role="status">${this._saving ? "Saving your sources…" : this._note}</p>
      ${
        this._error
          ? html`<p class="error" role="alert">${this._error}</p>
              <button
                ?disabled=${this._saving}
                @click=${() => {
                  if (this._retry) void this._save(this._retry);
                  else void this._load();
                }}
              >
                ${this._retry ? "Retry saving sources" : "Retry loading sources"}
              </button>`
          : nothing
      }`;
  }
}

customElements.define("ha-wrapped-sources", WrappedSources);
