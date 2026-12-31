import { a as e, c as t, d as n, f as r, i, l as a, m as o, n as d, o as c, p as l, r as u, s } from "./core-58KbAibc.js";
// src/share.ts
var f = 1080, p = 1350, m = {
	activity: "An activity insight",
	automation: "An automation insight",
	chores: "A chores insight",
	comfort: "A comfort insight",
	devices: "A devices insight",
	energy: "An energy insight",
	fun: "A fun insight",
	health: "A health insight",
	media: "A media insight",
	presence: "A presence insight",
	social: "A social insight",
	system: "A system insight"
}, h = (e) => Array.isArray(e) ? e.flatMap((e) => typeof e == "object" && e && "label" in e && "value" in e && typeof e.label == "string" && typeof e.value == "number" && Number.isFinite(e.value) ? [{
	label: e.label,
	value: e.value
}] : []) : [];
function g(n, r, o, d = []) {
	let l = r ? n : n.plain ?? n, f = h(n.fact?.details.ranking), p = n.visual === "zone_list", g = p || !n.data && f.length > 0, _ = p && f.length ? f : n.data ? h(n.data) : g ? f : h(n.fact?.details.monthly), v = {
		value: n.fact ? t(n, o) : "",
		unit: n.fact ? s(n) : "",
		context: n.visual === "comparison" && typeof n.fact?.details.minimum == "number" ? `Low ${a(n.fact.details.minimum, o)} ${s(n)} · High ${t(n, o)} ${s(n)}` : c(n),
		ranked: g,
		world: e(n),
		kicker: n.visual === "archetype" ? u(d) : "",
		giant: i(n),
		fun: n.fun && !n.narrated ? n.fun : "",
		subline: l.subline && !n.fact ? l.subline : "",
		traits: n.traits ?? []
	};
	if (r || !n.fact) return {
		...v,
		headline: l.headline,
		rows: _
	};
	let y = n.share;
	return {
		...v,
		headline: y?.headline ?? m[n.category ?? ""] ?? "An insight from this year",
		rows: g ? _.map((e, t) => ({
			label: y?.rows[t] ?? `${p ? "Place" : "Item"} ${String(t + 1)}`,
			value: e.value
		})) : _
	};
}
var _ = "system-ui, -apple-system, \"Segoe UI\", Roboto, sans-serif", v = _, y = [
	"--ha-font-family-body",
	"--paper-font-body1_-_font-family",
	"--primary-font-family"
];
function b(e) {
	let t = getComputedStyle(e), n = y.map((e) => t.getPropertyValue(e).trim()).find(Boolean) ?? "";
	return v = function(e) {
		if (!e) return !1;
		try {
			return document.fonts.check(`16px ${e}`);
		} catch {
			return !1;
		}
	}(n) ? `${n}, ${_}` : _;
}
var x = 88, S = 904;
function C(e, t) {
	let n = /^#([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(e);
	if (n) {
		let [e, r, i] = n.slice(1).map((e) => parseInt(e, 16));
		return `rgba(${String(e)}, ${String(r)}, ${String(i)}, ${String(t)})`;
	}
	return e.replace(/[\d.]+\)$/, `${String(t)})`);
}
function w(e, t, n, r) {
	let i = t.split(/\s+/).filter(Boolean), a = [], o = "";
	for (let t of i) {
		let i = o ? `${o} ${t}` : t;
		if (e.measureText(i).width > n && o) {
			if (a.push(o), o = t, a.length === r) return a;
		} else o = i;
	}
	return o && a.length < r && a.push(o), a;
}
function T(e, t, n) {
	e.fillStyle = t.background, e.fillRect(0, 0, f, p);
	for (let [n, r, i] of [[
		t.glowA,
		f * .95,
		p * .02
	], [
		t.glowB,
		f * .02,
		p * 1.02
	]]) {
		let t = e.createRadialGradient(r, i, 0, r, i, 760);
		t.addColorStop(0, C(n, .6)), t.addColorStop(1, C(n, 0)), e.fillStyle = t, e.fillRect(0, 0, f, p);
	}
	e.strokeStyle = t.ring, e.lineWidth = 72, e.beginPath(), n ? e.arc(60, 120, 330, -.25 * Math.PI, 1.25 * Math.PI, !0) : e.arc(1040, 1200, 330, .75 * Math.PI, 2.25 * Math.PI), e.stroke();
}
function E(e, t, n, r) {
	e.fillStyle = t.text, e.globalAlpha = .85, e.font = `800 32px ${v}`, e.textAlign = "left", e.beginPath(), e.arc(99, 1272, 11, 0, Math.PI * 2), e.fill(), e.fillText(r(n), 124, 1254), e.globalAlpha = 1;
}
function D(e, t, n, r, i = 1) {
	e.width = f, e.height = p;
	let o = e.getContext("2d");
	if (!o) return [];
	let d = [], c = (e) => (e && d.push(e), e), l = t.world;
	T(o, l, t.ranked), o.textBaseline = "top", t.giant && (o.font = `900 400px ${v}`, o.textAlign = "right", o.strokeStyle = l.ring, o.lineWidth = 4, o.strokeText(t.giant, 1100, 880), o.textAlign = "left");
	let u = !t.value && !t.rows.length, s = `900 ${u ? "112px" : "80px"} ${v}`, m = u ? 118 : 88;
	o.font = s;
	let h = w(o, t.headline, S, 4), g = [[t.fun, `700 46px ${v}`], [t.subline, `500 40px ${v}`]].flatMap(([e, t]) => (o.font = t, w(o, e, 844, 3).map((e) => ({
		part: e,
		font: t
	})))), _ = t.ranked ? t.rows.slice(0, 5) : t.rows.slice(0, 24), y = (t.kicker ? 64 : 0) + h.length * m + 36 + (t.value ? 220 : 0) + (t.context ? 64 : 0) + (_.length ? t.ranked ? _.length * 92 + 20 : 380 : 0) + g.length * 58 + (g.length ? 20 : 0) + (t.traits.length ? 100 : 0), b = Math.max(128, (1190 - y) / 2);
	o.fillStyle = l.text, t.kicker && (o.font = `800 30px ${v}`, o.globalAlpha = .85, o.fillText(c(t.kicker.toUpperCase()), x, b), o.globalAlpha = 1, b += 64), o.font = s;
	for (let e of h) o.fillText(e, x, b), b += m;
	if (c(t.headline), b += 36, t.value) {
		o.font = `900 200px ${v}`, o.fillText(c(t.value), 82, b);
		let e = o.measureText(t.value).width;
		o.font = `700 60px ${v}`, o.fillText(c(t.unit), x + e + 18, b + 118), b += 220;
	}
	if (t.context && (o.font = `500 36px ${v}`, o.fillText(c(t.context), x, b), b += 64), _.length) {
		let e = Math.max(..._.map((e) => Math.abs(e.value)), 1);
		if (t.ranked) _.forEach((e, t) => {
			let n = t === 0 ? 48 : 40;
			o.font = `900 ${String(n)}px ${v}`, o.fillText(String(t + 1), x, b), o.font = `${t === 0 ? "800" : "500"} ${String(n)}px ${v}`;
			let i = w(o, c(e.label), 574, 1)[0] ?? "";
			o.fillText(i, 152, b), o.textAlign = "right", o.font = `800 ${String(n)}px ${v}`, o.fillText(c(a(e.value, r)), 992, b), o.textAlign = "left", o.globalAlpha = .3, o.fillRect(x, b + 70, S, 2), o.globalAlpha = 1, b += 92;
		}), b += 20;
		else {
			let t = _.length > 12 ? 6 : 12, n = (S - t * (_.length - 1)) / _.length;
			_.forEach((r, a) => {
				let d = Math.max(4, Math.abs(r.value) / e * 320 * i), l = x + a * (n + t);
				if (o.beginPath(), o.roundRect(l, b + 380 - 60 - d, n, d, [
					Math.min(12, n / 3),
					Math.min(12, n / 3),
					3,
					3
				]), o.fill(), _.length <= 12) {
					o.font = `500 26px ${v}`, o.textAlign = "center";
					let e = /^\d{4}-\d{2}$/.test(r.label) ? r.label.slice(-2) : r.label;
					o.fillText(c(e), l + n / 2, b + 380 - 44), o.textAlign = "left";
				}
			}), b += 380;
		}
	}
	g.length && (b += 20);
	for (let { part: e, font: t } of g) o.font = t, o.fillText(e, x, b), b += 58;
	if (c(t.fun), c(t.subline), t.traits.length) {
		b += 24;
		let e = x;
		o.font = `800 34px ${v}`, o.lineWidth = 4, o.strokeStyle = l.text;
		for (let n of t.traits) {
			let t = c(`Also: ${n}`), r = o.measureText(t).width + 52;
			if (e + r > 992) break;
			o.beginPath(), o.roundRect(e, b, r, 64, 32), o.stroke(), o.fillText(t, e + 26, b + 14), e += r + 16;
		}
	}
	return E(o, l, n, c), d;
}
var O = (e) => new Promise((t, n) => {
	e.toBlob((e) => {
		e ? t(e) : n(/* @__PURE__ */ Error("The image could not be created."));
	}, "image/png");
}), 
// src/share-dialog.ts
k = o`
  dialog {
    max-width: min(92vw, 560px);
    border: none;
    border-radius: var(--ha-card-border-radius, 12px);
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color, #141414);
    padding: 20px;
  }
  dialog::backdrop {
    background: rgb(0 0 0 / 45%);
  }
  img {
    display: block;
    width: 100%;
    max-height: 55vh;
    object-fit: contain;
    border: 1px solid var(--divider-color, #ddd);
    border-radius: 8px;
  }
  fieldset {
    border: none;
    padding: 0;
    margin: 12px 0;
    display: flex;
    flex-wrap: wrap;
    gap: 12px 20px;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
  }
  button {
    font: inherit;
    min-height: 44px;
    padding: 0 16px;
    border-radius: 8px;
    border: 1px solid var(--divider-color, #ccc);
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  button.primary {
    background: var(--primary-color, #03a9f4);
    border-color: transparent;
    color: var(--text-primary-color, #fff);
  }
  .note {
    color: var(--secondary-text-color, #5f6368);
    font-size: 0.9em;
  }
  button:focus-visible,
  input:focus-visible {
    outline: 3px solid var(--primary-color, #03a9f4);
    outline-offset: 2px;
  }
  @media (forced-colors: active) {
    dialog,
    img {
      border: 1px solid CanvasText;
    }
    button,
    button.primary {
      border: 1px solid ButtonText;
    }
    button:focus-visible,
    input:focus-visible {
      outline-color: Highlight;
    }
  }
`, A = class extends n {
	constructor(...e) {
		super(...e), this.cards = [], this.language = "en", this.footer = "HA Wrapped", this._saved = "", this._title = "", this._names = !1, this._grid = !1, this._url = "", this._alt = "", this._error = "", this._drawing = 0;
	}
	static {
		this.properties = {
			cards: { attribute: !1 },
			language: { type: String },
			footer: { type: String },
			save: { attribute: !1 },
			_saved: { state: !0 },
			_names: { state: !0 },
			_grid: { state: !0 },
			_url: { state: !0 },
			_alt: { state: !0 },
			_error: { state: !0 }
		};
	}
	static {
		this.styles = k;
	}
	async open(e) {
		this.card = e, this._grid = e.visual === "summary_grid", this._names = !1, await this.updateComplete, this.renderRoot.querySelector("dialog")?.showModal(), await this._draw();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._close();
	}
	_close() {
		this.renderRoot.querySelector("dialog")?.close(), this._drawing += 1, this._url && URL.revokeObjectURL(this._url), this._url = "", this._blob = void 0;
	}
	get _summary() {
		return this.cards.find((e) => e.visual === "summary_grid");
	}
	async _draw() {
		let e = this.card;
		if (!e) return;
		let t = ++this._drawing;
		this._error = "";
		let n = document.createElement("canvas"), r, i;
		if (b(this), this._saved = "", this._grid) {
			let e = this._summary, t = e?.card_ids ?? [], i = this.cards.filter((e) => t.includes(e.id)).map((e) => g(e, this._names, this.language, this.cards));
			this._title = e?.headline ?? "My year at a glance", r = function(e, t, n, r) {
				e.width = f, e.height = p;
				let i = e.getContext("2d");
				if (!i) return [];
				let a = [], o = (e) => (e && a.push(e), e), c = d.night;
				T(i, c, !1), i.textBaseline = "top", i.fillStyle = c.text, i.font = `900 72px ${v}`, i.fillText(o(t), x, 96);
				let l = n.slice(0, 14), u = Math.max(1, Math.ceil(l.length / 2)), s = Math.min(220, (960 - 16 * (u - 1)) / u);
				return l.forEach((e, t) => {
					let n = x + t % 2 * 460, r = 220 + Math.floor(t / 2) * (s + 16);
					i.fillStyle = C(e.world.background, .92), i.beginPath(), i.roundRect(n, r, 444, s, 24), i.fill(), e.world.background === c.background && (i.fillStyle = "rgba(255, 255, 255, 0.08)", i.fill(), i.strokeStyle = C(e.world.text, .28), i.lineWidth = 2, i.stroke()), i.fillStyle = e.world.text;
					let a = Math.min(24, s * .14);
					i.font = `500 ${String(Math.min(28, s * .2))}px ${v}`, w(i, o(e.headline), 444 - a * 2, 2).forEach((e, t) => {
						i.fillText(e, n + a, r + a + t * Math.min(34, s * .24));
					}), i.font = `900 ${String(Math.min(52, s * .34))}px ${v}`, i.textBaseline = "bottom", i.fillText(o(`${e.value} ${e.unit}`.trim()), n + a, r + s - a), i.textBaseline = "top";
				}), E(i, c, r, o), a;
			}(n, this._title, i, this.footer);
		} else {
			let t = g(e, this._names, this.language, this.cards);
			this._title = t.headline, r = D(n, t, this.footer, this.language);
		}
		try {
			i = await O(n);
		} catch (e) {
			t === this._drawing && (this._error = e instanceof Error ? e.message : String(e));
			return;
		}
		t === this._drawing && (this._blob = i, this._url && URL.revokeObjectURL(this._url), this._url = URL.createObjectURL(this._blob), this._alt = r.join(" · "));
	}
	get _filename() {
		return `ha-wrapped-${(this._grid ? "summary" : this.card?.insight_id ?? this.card?.id ?? "card").replace(/[^a-z0-9_-]/gi, "-")}.png`;
	}
	async _saveToMedia() {
		let e = this._blob;
		if (!e || !this.save) return;
		let t = this._drawing;
		this._saved = "saving", this._error = "";
		try {
			await this.save(e, {
				title: this._title,
				names: this._names
			}), t === this._drawing && (this._saved = "saved");
		} catch (e) {
			if (t !== this._drawing) return;
			this._saved = "", this._error = e instanceof Error ? e.message : String(e);
		}
	}
	_download() {
		if (!this._url) return;
		let e = document.createElement("a");
		e.href = this._url, e.download = this._filename, e.click();
	}
	get _canShare() {
		return !this._blob || typeof navigator.canShare != "function" ? !1 : navigator.canShare({ files: [new File([this._blob], this._filename, { type: "image/png" })] });
	}
	async _share() {
		if (this._blob) try {
			await navigator.share({ files: [new File([this._blob], this._filename, { type: "image/png" })] });
		} catch (e) {
			e instanceof DOMException && e.name === "AbortError" || (this._error = "Sharing failed. Download the image instead.");
		}
	}
	render() {
		return l`<dialog
      aria-labelledby="share-title"
      @close=${() => {
			this._close();
		}}
    >
      <h2 id="share-title">Share image</h2>
      ${this._url ? l`<img src=${this._url} alt=${this._alt} />` : l`<p class="note">Drawing the image…</p>`}
      <fieldset>
        <legend class="note">
          ${this.save ? "Made on this device. Nothing is uploaded unless you save it to Media." : "Made on this device. Nothing is uploaded."}
        </legend>
        <label
          ><input
            type="checkbox"
            .checked=${this._names}
            @change=${async (e) => {
			this._names = e.target.checked, await this._draw();
		}}
          />Show names</label
        >
        ${this._summary ? l`<label
                ><input
                  type="checkbox"
                  .checked=${this._grid}
                  @change=${async (e) => {
			this._grid = e.target.checked, await this._draw();
		}}
                />Summary grid</label
              >` : r}
      </fieldset>
      ${this._error ? l`<p role="alert">${this._error}</p>` : r}
      ${this._saved === "saved" ? l`<p role="status" class="note">
              Saved to Media. Find it under Media → HA Wrapped.
            </p>` : r}
      <div class="actions">
        <button
          @click=${() => {
			this._close();
		}}
        >
          Close
        </button>
        ${this._canShare ? l`<button
                @click=${async () => {
			await this._share();
		}}
              >
                Share
              </button>` : r}
        ${this.save ? l`<button
                ?disabled=${!this._url || this._saved !== ""}
                @click=${async () => {
			await this._saveToMedia();
		}}
              >
                ${this._saved === "saving" ? "Saving…" : "Save to Media"}
              </button>` : r}
        <button
          class="primary"
          ?disabled=${!this._url}
          @click=${() => {
			this._download();
		}}
        >
          Download PNG
        </button>
      </div>
    </dialog>`;
	}
};
export { A as WrappedShare, g as a, D as i, p as n, b as o, f as r, k as t };
