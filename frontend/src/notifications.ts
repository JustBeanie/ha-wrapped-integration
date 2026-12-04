import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { live } from "lit/directives/live.js";
import { errorMessage, getNotifications, setNotifications } from "./api.js";
import { WrappedSources } from "./sources.js";
import type { HomeAssistant, NotificationOptions } from "./types.js";

export class WrappedNotifications extends LitElement {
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
  static override styles = [
    WrappedSources.styles,
    css`
      input[aria-disabled="true"] {
        opacity: 0.5;
        cursor: progress;
      }
    `,
  ];
  hass?: HomeAssistant;
  enabled = true;
  revision = 0;
  private _data: NotificationOptions | null = null;
  private _loading = true;
  private _saving = false;
  private _error = "";
  private _note = "";
  private _wanted: string[] | null = null;
  private _retry: string[] | null = null;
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
    if (
      !hass ||
      (this._owner === hass.user.id &&
        this._connection === hass.connection &&
        this._revision === this.revision &&
        this._enabled === this.enabled)
    )
      return;
    this._owner = hass.user.id;
    this._connection = hass.connection;
    this._revision = this.revision;
    this._enabled = this.enabled;
    this._data = null;
    this._saving = false;
    this._wanted = this._retry = null;
    this._note = "";
    void this._load();
  }

  private async _load(): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    const epoch = ++this._epoch;
    this._loading = true;
    this._error = "";
    try {
      const data = await getNotifications(hass);
      if (epoch === this._epoch && this.isConnected) this._data = data;
    } catch (err) {
      if (epoch === this._epoch) this._error = errorMessage(err);
    } finally {
      if (epoch === this._epoch) this._loading = false;
    }
  }

  private async _save(targets: string[]): Promise<void> {
    const hass = this.hass;
    if (!hass || !this.enabled || !this._data?.enabled || this._saving) return;
    const epoch = this._epoch;
    this._saving = true;
    this._wanted = targets;
    this._retry = null;
    this._error = this._note = "";
    try {
      const saved = await setNotifications(hass, targets);
      if (epoch !== this._epoch || !this.isConnected) return;
      this._data = { ...this._data, targets: saved.targets };
      this._note = saved.targets.length
        ? "Ready notifications are on for your selected devices."
        : "Ready notifications are off.";
    } catch (err) {
      if (epoch !== this._epoch) return;
      this._error = errorMessage(err);
      this._retry = targets;
    } finally {
      if (epoch === this._epoch) {
        this._saving = false;
        this._wanted = null;
      }
    }
  }

  protected override render(): TemplateResult {
    const selected = this._wanted ?? this._data?.targets ?? [];
    return html`<h3>Ready notifications</h3>
      ${
        !this.enabled || this._data?.enabled === false
          ? html`<p>
              Notifications are off while your data is excluded from Wrapped.
            </p>`
          : this._loading
            ? html`<p role="status">Loading your notification settings…</p>`
            : this._data
              ? html`
                  <p>
                    Choose your Companion app devices. Notifications contain a
                    link to Wrapped, with no recap details. Leave all devices
                    unchecked to keep notifications off.
                  </p>
                  ${
                    this._data.candidates.length
                      ? html`<fieldset aria-busy=${this._saving}>
                          <legend>Notify these devices</legend>
                          ${this._data.candidates.map(
                            (device) =>
                              html`<label
                                ><input
                                  type="checkbox"
                                  aria-disabled=${this._saving}
                                  @click=${(event: Event) => {
                                    if (this._saving) event.preventDefault();
                                  }}
                                  .checked=${live(selected.includes(device.id))}
                                  @change=${(event: Event) => {
                                    const checked = (
                                      event.target as HTMLInputElement
                                    ).checked;
                                    void this._save(
                                      checked
                                        ? [...selected, device.id]
                                        : selected.filter(
                                            (id) => id !== device.id,
                                          ),
                                    );
                                  }}
                                />${device.name}</label
                              >`,
                          )}
                        </fieldset>`
                      : html`<p>
                          No registered Companion app devices are available for
                          your account. Register your phone in the Companion app
                          to enable notifications.
                        </p>`
                  }
                `
              : nothing
      }
      <p role="status">
        ${this._saving ? "Saving your notification settings…" : this._note}
      </p>
      ${
        this._error
          ? html`<p class="error" role="alert">${this._error}</p>
              <button
                ?disabled=${this._saving}
                @click=${() => {
                  if (this._retry !== null) void this._save(this._retry);
                  else void this._load();
                }}
              >
                ${this._retry !== null ? "Retry saving notifications" : "Retry loading notifications"}
              </button>`
          : nothing
      }`;
  }
}

if (!customElements.get("ha-wrapped-notifications"))
  customElements.define("ha-wrapped-notifications", WrappedNotifications);
