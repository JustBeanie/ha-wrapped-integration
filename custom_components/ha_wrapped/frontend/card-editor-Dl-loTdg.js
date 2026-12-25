import { d as e, f as t, m as n, p as r, u as i } from "./core-C9depG83.js";
// src/card-editor.ts
var a = class extends e {
	constructor(...e) {
		super(...e), this._config = i.getStubConfig();
	}
	static {
		this.properties = { _config: { state: !0 } };
	}
	static {
		this.styles = n`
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
	}
	setConfig(e) {
		this._config = { ...e };
	}
	_change(e) {
		this._config = {
			...this._config,
			...e
		}, this.dispatchEvent(new CustomEvent("config-changed", {
			detail: { config: this._config },
			bubbles: !0,
			composed: !0
		}));
	}
	render() {
		return r`<label
        >Recap<select
          .value=${this._config.scope === "home" ? "home" : "me"}
          @change=${(e) => {
			this._change({ scope: e.target.value });
		}}
        >
          <option value="me">My Wrapped</option>
          <option value="home">Home Wrapped</option>
        </select></label
      >
      <label
        >Display<select
          .value=${this._config.mode ?? "teaser"}
          @change=${(e) => {
			this._change({ mode: e.target.value });
		}}
        >
          <option value="teaser">Teaser</option>
          <option value="story">Inline story</option>
        </select></label
      >
      ${this._config.mode === "story" ? r`<label
                >Controls<select
                  .value=${this._config.controls ?? "playback"}
                  @change=${(e) => {
			this._change({ controls: e.target.value });
		}}
                >
                  <option value="playback">Playback buttons</option>
                  <option value="none">None (tap and swipe only)</option>
                </select></label
              >
              <label class="check"
                ><input
                  type="checkbox"
                  .checked=${this._config.autoplay ?? !1}
                  @change=${(e) => {
			this._change({ autoplay: e.target.checked });
		}}
                />Autoplay and loop</label
              >` : t}
      <label
        >Period<select
          .value=${this._config.period?.start ? "custom" : this._config.period?.month ? "month" : "year"}
          @change=${(e) => {
			let t = e.target.value, n = this._config.period?.year ?? (/* @__PURE__ */ new Date()).getFullYear();
			this._change({ period: t === "month" ? {
				year: n,
				month: 1
			} : t === "custom" ? {
				year: n,
				start: `${String(n)}-01-01`,
				end: `${String(n + 1)}-01-01`
			} : { year: n } });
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
          ?disabled=${!!this._config.period?.start}
          min="2000"
          .value=${String(this._config.period?.year ?? (/* @__PURE__ */ new Date()).getFullYear())}
          @change=${(e) => {
			this._change({ period: {
				...this._config.period,
				year: Number(e.target.value)
			} });
		}}
      /></label>
      ${this._config.period?.month ? r`<label
              >Month<select
                .value=${String(this._config.period.month)}
                @change=${(e) => {
			this._change({ period: {
				year: this._config.period?.year ?? (/* @__PURE__ */ new Date()).getFullYear(),
				month: Number(e.target.value)
			} });
		}}
              >
                ${Array.from({ length: 12 }, (e, t) => r`<option value=${t + 1}>${new Date(2025, t, 1).toLocaleString(void 0, { month: "long" })}</option>`)}
              </select></label
            >` : t}
      ${this._config.period?.start ? r`<label
                >From<input
                  type="date"
                  .value=${this._config.period.start}
                  @change=${(e) => {
			let t = e.target.value;
			t && this._change({ period: {
				year: Number(t.slice(0, 4)),
				start: t,
				end: this._config.period?.end ?? ""
			} });
		}}
              /></label>
              <label
                >Until (not including)<input
                  type="date"
                  .value=${this._config.period.end ?? ""}
                  @change=${(e) => {
			let t = e.target.value;
			t && this._change({ period: {
				year: this._config.period?.year ?? 2025,
				start: this._config.period?.start ?? "",
				end: t
			} });
		}}
              /></label>` : t}`;
	}
};
export { a as WrappedCardEditor };
