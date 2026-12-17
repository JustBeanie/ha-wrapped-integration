// The visual card editor, loaded on first use from WrappedCard.getConfigElement().
import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { WrappedCard } from "./card.js";
import type { CardConfig } from "./types.js";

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
