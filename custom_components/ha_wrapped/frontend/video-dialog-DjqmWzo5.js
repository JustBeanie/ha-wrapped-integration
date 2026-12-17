import { d as e, f as t, m as n, p as r, t as i } from "./core-CbDPSj0K.js";
import { a, dialogStyles as o, i as s, n as c, r as l, t as u } from "./share-dialog-BNkGofbv.js";
// src/video.ts
var d = c, f = 1920, p = 30, m = 15e5, h = .45, g = .9, _ = .3, v = 80, y = (e) => Math.min(1, Math.max(0, e)), b = (e) => 1 - (1 - e) ** 3;
function x(e, t, n) {
	if (t >= 1) return e;
	let r = new Intl.NumberFormat(n).formatToParts(12345.6), i = r.find((e) => e.type === "group")?.value ?? ",", a = r.find((e) => e.type === "decimal")?.value ?? ".", o = /\d(?:[\d\s\u00a0\u202f.,'\u2019]*\d)?/.exec(e);
	if (!o) return e;
	let s = o[0], c = s.includes(i), l = s.split(i).join("").replace(a, "."), u = Number(l);
	if (!Number.isFinite(u)) return e;
	let d = l.includes(".") ? l.split(".")[1]?.length ?? 0 : 0, f = new Intl.NumberFormat(n, {
		minimumFractionDigits: d,
		maximumFractionDigits: d,
		useGrouping: c
	}).format(u * y(t));
	return e.slice(0, o.index) + f + e.slice(o.index + s.length);
}
function S(e, t, n, r) {
	let { footer: i, language: a, time: o, secondsPerCard: s, reduced: c } = r, p = Math.min(n.length - 1, Math.floor(o / s)), m = n[p];
	if (!m) return;
	let S = (o - p * s) / s * 3, C = y(S / h), w = p === n.length - 1 ? 1 : y((3 - S) / _), T = c ? 1 : b(y(S / g));
	l(t, {
		...m,
		value: x(m.value, T, a)
	}, i, a, T), e.globalAlpha = 1, e.fillStyle = m.world.background, e.fillRect(0, 0, d, f), e.globalAlpha = Math.min(c ? C : b(C), w);
	let E = c ? 0 : (1 - b(C)) * v;
	e.drawImage(t, 0, (f - u) / 2 + E), e.globalAlpha = 1;
}
async function C(e, t) {
	let n = i();
	if (!n || !e.length) throw Error("This browser can't record video. Try a recent Chrome, Edge or Safari.");
	let r = t.secondsPerCard ?? 3, a = document.createElement("canvas");
	a.width = d, a.height = f;
	let o = a.getContext("2d");
	if (!o) throw Error("This browser can't draw the video.");
	let s = document.createElement("canvas"), c = a.captureStream(0), [l] = c.getVideoTracks(), u = (n) => {
		S(o, s, e, {
			...t,
			time: n,
			secondsPerCard: r
		}), l?.requestFrame();
	};
	u(0);
	let h = new MediaRecorder(c, {
		mimeType: n,
		videoBitsPerSecond: m
	}), g = [];
	h.ondataavailable = (e) => {
		e.data.size && g.push(e.data);
	};
	let _ = new Promise((e) => {
		h.onstop = () => {
			e();
		};
	}), v = e.length * r, y = new Promise((e) => {
		h.onstart = () => {
			e();
		};
	});
	h.start(1e3), await y;
	let b = performance.now();
	try {
		await new Promise((e, n) => {
			let r = () => {
				if (t.signal?.aborted) {
					n(new DOMException("Recording cancelled", "AbortError"));
					return;
				}
				let i = Math.min(v, (performance.now() - b) / 1e3);
				u(i), t.onProgress?.(i / v), i >= v ? e() : setTimeout(r, 1e3 / p);
			};
			r();
		});
	} finally {
		h.stop(), await _;
		for (let e of c.getTracks()) e.stop();
	}
	let x = new Blob(g, { type: n.replace(/;.*$/, "") });
	if (!x.size) throw Error("The recording came out empty. Try again, or try another browser.");
	return x;
}
// src/video-dialog.ts
var w = class c extends e {
	constructor(...e) {
		super(...e), this.cards = [], this.language = "en", this.footer = "HA Wrapped", this.reduced = !1, this._names = !1, this._stage = "idle", this._progress = 0, this._url = "", this._error = "", this._saved = "", this._transcript = "";
	}
	static {
		this.secondsPerCard = 3;
	}
	static {
		this.properties = {
			cards: { attribute: !1 },
			language: { type: String },
			footer: { type: String },
			reduced: { type: Boolean },
			save: { attribute: !1 },
			_names: { state: !0 },
			_stage: { state: !0 },
			_progress: { state: !0 },
			_url: { state: !0 },
			_error: { state: !0 },
			_saved: { state: !0 }
		};
	}
	static {
		this.styles = [o, n`
      video {
        display: block;
        width: 100%;
        max-height: 55vh;
        background: #000;
        border-radius: 8px;
      }
      progress {
        width: 100%;
      }
    `];
	}
	static get supported() {
		return i() !== void 0;
	}
	get _cards() {
		return this.cards.filter((e) => e.visual !== "summary_grid");
	}
	async open() {
		this._reset(), this._names = !1, await this.updateComplete, this.renderRoot.querySelector("dialog")?.showModal();
	}
	_reset() {
		this._abort?.abort(), this._abort = void 0, this._url && URL.revokeObjectURL(this._url), this._url = "", this._blob = void 0, this._stage = "idle", this._progress = 0, this._error = "", this._saved = "";
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._reset();
	}
	_close() {
		this.renderRoot.querySelector("dialog")?.close(), this._reset();
	}
	async _record() {
		this._reset(), a(this);
		let e = this._cards.map((e) => s(e, this._names, this.language, this.cards)), t = document.createElement("canvas");
		this._transcript = e.map((e) => l(t, e, this.footer, this.language).join(" · ")).join(" / ");
		let n = new AbortController();
		this._abort = n, this._stage = "recording";
		try {
			let t = await C(e, {
				footer: this.footer,
				language: this.language,
				reduced: this.reduced,
				secondsPerCard: c.secondsPerCard,
				signal: n.signal,
				onProgress: (e) => {
					this._progress = e;
				}
			});
			if (n.signal.aborted) return;
			this._blob = t, this._url = URL.createObjectURL(t), this._stage = "done";
		} catch (e) {
			if (n.signal.aborted) return;
			this._stage = "idle", this._error = e instanceof Error ? e.message : String(e);
		}
	}
	get _filename() {
		return `ha-wrapped-story.${this._blob?.type === "video/mp4" ? "mp4" : "webm"}`;
	}
	_download() {
		if (!this._url) return;
		let e = document.createElement("a");
		e.href = this._url, e.download = this._filename, e.click();
	}
	get _canShare() {
		return !this._blob || typeof navigator.canShare != "function" ? !1 : navigator.canShare({ files: [new File([this._blob], this._filename, { type: this._blob.type })] });
	}
	async _share() {
		if (this._blob) try {
			await navigator.share({ files: [new File([this._blob], this._filename, { type: this._blob.type })] });
		} catch (e) {
			e instanceof DOMException && e.name === "AbortError" || (this._error = "Sharing failed. Download the video instead.");
		}
	}
	async _saveToMedia() {
		let e = this._blob;
		if (e && this.save) {
			this._saved = "saving", this._error = "";
			try {
				await this.save(e, {
					title: "Story video",
					names: this._names
				}), this._blob === e && (this._saved = "saved");
			} catch (t) {
				if (this._blob !== e) return;
				this._saved = "", this._error = t instanceof Error ? t.message : String(t);
			}
		}
	}
	render() {
		let e = Math.round(this._cards.length * c.secondsPerCard);
		return r`<dialog
      aria-labelledby="video-title"
      @close=${() => {
			this._close();
		}}
    >
      <h2 id="video-title">Export video</h2>
      ${this._stage === "done" ? r`<video
              src=${this._url}
              controls
              playsinline
              aria-label=${this._transcript}
            ></video>` : r`<p class="note">
              A ${e}-second vertical video of the whole story (1080 ×
              1920), recorded on this device. Keep this tab open while it
              records.
            </p>`}
      ${this._stage === "recording" ? r`<label
              >Recording <progress max="1" .value=${this._progress}></progress
            ></label>` : t}
      <fieldset ?disabled=${this._stage === "recording"}>
        <legend class="note">
          ${this.save ? "Nothing is uploaded unless you save it to Media." : "Nothing is uploaded."}
        </legend>
        <label
          ><input
            type="checkbox"
            .checked=${this._names}
            @change=${(e) => {
			this._names = e.target.checked, this._stage === "done" && this._reset();
		}}
          />Show names</label
        >
      </fieldset>
      ${this._error ? r`<p role="alert">${this._error}</p>` : t}
      ${this._saved === "saved" ? r`<p role="status" class="note">
              Saved to Media. Find it under Media → HA Wrapped.
            </p>` : t}
      <div class="actions">
        <button
          @click=${() => {
			this._close();
		}}
        >
          ${this._stage === "recording" ? "Cancel" : "Close"}
        </button>
        ${this._stage === "done" ? r`${this._canShare ? r`<button
                        @click=${async () => {
			await this._share();
		}}
                      >
                        Share
                      </button>` : t}
                ${this.save ? r`<button
                        ?disabled=${this._saved !== ""}
                        @click=${async () => {
			await this._saveToMedia();
		}}
                      >
                        ${this._saved === "saving" ? "Saving…" : "Save to Media"}
                      </button>` : t}
                <button
                  class="primary"
                  @click=${() => {
			this._download();
		}}
                >
                  Download video
                </button>` : r`<button
                class="primary"
                ?disabled=${this._stage === "recording"}
                @click=${async () => {
			await this._record();
		}}
              >
                ${this._stage === "recording" ? "Recording…" : "Record video"}
              </button>`}
      </div>
    </dialog>`;
	}
};
export { w as WrappedVideo };
