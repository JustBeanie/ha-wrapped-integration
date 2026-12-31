import { d as e, f as t, m, p, t as c } from "./core-58KbAibc.js";
import { a, i, n, o, r, t as u } from "./share-dialog-nppZVj1p.js";
// src/video.ts
var d = r, f = 1920, l = 30, s = 15e5, h = .45, g = .9, _ = .3, v = 80, y = (e) => Math.min(1, Math.max(0, e)), b = (e) => 1 - (1 - e) ** 3;
async function x(e, t) {
	let m = c();
	if (!m || !e.length) throw Error("This browser can't record video. Try a recent Chrome, Edge or Safari.");
	let p = t.secondsPerCard ?? 3, a = document.createElement("canvas");
	a.width = d, a.height = f;
	let o = a.getContext("2d");
	if (!o) throw Error("This browser can't draw the video.");
	let r = document.createElement("canvas"), u = a.captureStream(0), [x] = u.getVideoTracks(), S = (m) => {
		(function(e, t, m, p) {
			let { footer: c, language: a, time: o, secondsPerCard: r, reduced: u } = p, l = Math.min(m.length - 1, Math.floor(o / r)), s = m[l];
			if (!s) return;
			let x = (o - l * r) / r * 3, S = y(x / h), C = l === m.length - 1 ? 1 : y((3 - x) / _), w = u ? 1 : b(y(x / g));
			i(t, {
				...s,
				value: function(e, t, m) {
					if (t >= 1) return e;
					let p = new Intl.NumberFormat(m).formatToParts(12345.6), c = p.find((e) => e.type === "group")?.value ?? ",", a = p.find((e) => e.type === "decimal")?.value ?? ".", i = /\d(?:[\d\s\u00a0\u202f.,'\u2019]*\d)?/.exec(e);
					if (!i) return e;
					let n = i[0], o = n.includes(c), r = n.split(c).join("").replace(a, "."), u = Number(r);
					if (!Number.isFinite(u)) return e;
					let d = r.includes(".") ? r.split(".")[1]?.length ?? 0 : 0, f = new Intl.NumberFormat(m, {
						minimumFractionDigits: d,
						maximumFractionDigits: d,
						useGrouping: o
					}).format(u * y(t));
					return e.slice(0, i.index) + f + e.slice(i.index + n.length);
				}(s.value, w, a)
			}, c, a, w), e.globalAlpha = 1, e.fillStyle = s.world.background, e.fillRect(0, 0, d, f), e.globalAlpha = Math.min(u ? S : b(S), C);
			let T = u ? 0 : (1 - b(S)) * v;
			e.drawImage(t, 0, (f - n) / 2 + T), e.globalAlpha = 1;
		})(o, r, e, {
			...t,
			time: m,
			secondsPerCard: p
		}), x?.requestFrame();
	};
	S(0);
	let C = new MediaRecorder(u, {
		mimeType: m,
		videoBitsPerSecond: s
	}), w = [];
	C.ondataavailable = (e) => {
		e.data.size && w.push(e.data);
	};
	let T = new Promise((e) => {
		C.onstop = () => {
			e();
		};
	}), E = e.length * p, D = new Promise((e) => {
		C.onstart = () => {
			e();
		};
	});
	C.start(1e3), await D;
	let O = performance.now();
	try {
		await new Promise((e, m) => {
			let p = () => {
				if (t.signal?.aborted) {
					m(new DOMException("Recording cancelled", "AbortError"));
					return;
				}
				let c = Math.min(E, (performance.now() - O) / 1e3);
				S(c), t.onProgress?.(c / E), c >= E ? e() : setTimeout(p, 1e3 / l);
			};
			p();
		});
	} finally {
		C.stop(), await T;
		for (let e of u.getTracks()) e.stop();
	}
	let k = new Blob(w, { type: m.replace(/;.*$/, "") });
	if (!k.size) throw Error("The recording came out empty. Try again, or try another browser.");
	return k;
}
// src/video-dialog.ts
var S = class n extends e {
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
		this.styles = [u, m`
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
		return c() !== void 0;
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
		this._reset(), o(this);
		let e = this._cards.map((e) => a(e, this._names, this.language, this.cards)), t = document.createElement("canvas");
		this._transcript = e.map((e) => i(t, e, this.footer, this.language).join(" · ")).join(" / ");
		let m = new AbortController();
		this._abort = m, this._stage = "recording";
		try {
			let t = await x(e, {
				footer: this.footer,
				language: this.language,
				reduced: this.reduced,
				secondsPerCard: n.secondsPerCard,
				signal: m.signal,
				onProgress: (e) => {
					this._progress = e;
				}
			});
			if (m.signal.aborted) return;
			this._blob = t, this._url = URL.createObjectURL(t), this._stage = "done";
		} catch (e) {
			if (m.signal.aborted) return;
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
		let e = Math.round(this._cards.length * n.secondsPerCard);
		return p`<dialog
      aria-labelledby="video-title"
      @close=${() => {
			this._close();
		}}
    >
      <h2 id="video-title">Export video</h2>
      ${this._stage === "done" ? p`<video
              src=${this._url}
              controls
              playsinline
              aria-label=${this._transcript}
            ></video>` : p`<p class="note">
              A ${e}-second vertical video of the whole story (1080 ×
              1920), recorded on this device. Keep this tab open while it
              records.
            </p>`}
      ${this._stage === "recording" ? p`<label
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
      ${this._error ? p`<p role="alert">${this._error}</p>` : t}
      ${this._saved === "saved" ? p`<p role="status" class="note">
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
        ${this._stage === "done" ? p`${this._canShare ? p`<button
                        @click=${async () => {
			await this._share();
		}}
                      >
                        Share
                      </button>` : t}
                ${this.save ? p`<button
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
                </button>` : p`<button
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
export { S as WrappedVideo };
