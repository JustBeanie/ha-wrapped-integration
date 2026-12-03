// node_modules/@lit/reactive-element/css-tag.js
var e = globalThis, t = e.ShadowRoot && (e.ShadyCSS === void 0 || e.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, n = Symbol(), r = /* @__PURE__ */ new WeakMap(), i = class {
	constructor(e, t, r) {
		if (this._$cssResult$ = !0, r !== n) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
		this.cssText = e, this.t = t;
	}
	get styleSheet() {
		let e = this.o, n = this.t;
		if (t && e === void 0) {
			let t = n !== void 0 && n.length === 1;
			t && (e = r.get(n)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), t && r.set(n, e));
		}
		return e;
	}
	toString() {
		return this.cssText;
	}
}, a = (e) => new i(typeof e == "string" ? e : e + "", void 0, n), o = (e, ...t) => new i(e.length === 1 ? e[0] : t.reduce((t, n, r) => t + ((e) => {
	if (!0 === e._$cssResult$) return e.cssText;
	if (typeof e == "number") return e;
	throw Error("Value passed to 'css' function must be a 'css' function result: " + e + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
})(n) + e[r + 1], e[0]), e, n), s = (n, r) => {
	if (t) n.adoptedStyleSheets = r.map((e) => e instanceof CSSStyleSheet ? e : e.styleSheet);
	else for (let t of r) {
		let r = document.createElement("style"), i = e.litNonce;
		i !== void 0 && r.setAttribute("nonce", i), r.textContent = t.cssText, n.appendChild(r);
	}
}, c = t ? (e) => e : (e) => e instanceof CSSStyleSheet ? ((e) => {
	let t = "";
	for (let n of e.cssRules) t += n.cssText;
	return a(t);
})(e) : e, { is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: ee, getOwnPropertySymbols: te, getPrototypeOf: ne } = Object, f = globalThis, re = f.trustedTypes, ie = re ? re.emptyScript : "", ae = f.reactiveElementPolyfillSupport, p = (e, t) => e, m = {
	toAttribute(e, t) {
		switch (t) {
			case Boolean:
				e = e ? ie : null;
				break;
			case Object:
			case Array: e = e == null ? e : JSON.stringify(e);
		}
		return e;
	},
	fromAttribute(e, t) {
		let n = e;
		switch (t) {
			case Boolean:
				n = e !== null;
				break;
			case Number:
				n = e === null ? null : Number(e);
				break;
			case Object:
			case Array: try {
				n = JSON.parse(e);
			} catch {
				n = null;
			}
		}
		return n;
	}
}, h = (e, t) => !l(e, t), g = {
	attribute: !0,
	type: String,
	converter: m,
	reflect: !1,
	useDefault: !1,
	hasChanged: h
};
Symbol.metadata ??= Symbol("metadata"), f.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var _ = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = g) {
		if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
			let n = Symbol(), r = this.getPropertyDescriptor(e, n, t);
			r !== void 0 && u(this.prototype, e, r);
		}
	}
	static getPropertyDescriptor(e, t, n) {
		let { get: r, set: i } = d(this.prototype, e) ?? {
			get() {
				return this[t];
			},
			set(e) {
				this[t] = e;
			}
		};
		return {
			get: r,
			set(t) {
				let a = r?.call(this);
				i?.call(this, t), this.requestUpdate(e, a, n);
			},
			configurable: !0,
			enumerable: !0
		};
	}
	static getPropertyOptions(e) {
		return this.elementProperties.get(e) ?? g;
	}
	static _$Ei() {
		if (this.hasOwnProperty(p("elementProperties"))) return;
		let e = ne(this);
		e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
	}
	static finalize() {
		if (this.hasOwnProperty(p("finalized"))) return;
		if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(p("properties"))) {
			let e = this.properties, t = [...ee(e), ...te(e)];
			for (let n of t) this.createProperty(n, e[n]);
		}
		let e = this[Symbol.metadata];
		if (e !== null) {
			let t = litPropertyMetadata.get(e);
			if (t !== void 0) for (let [e, n] of t) this.elementProperties.set(e, n);
		}
		this._$Eh = /* @__PURE__ */ new Map();
		for (let [e, t] of this.elementProperties) {
			let n = this._$Eu(e, t);
			n !== void 0 && this._$Eh.set(n, e);
		}
		this.elementStyles = this.finalizeStyles(this.styles);
	}
	static finalizeStyles(e) {
		let t = [];
		if (Array.isArray(e)) {
			let n = new Set(e.flat(1 / 0).reverse());
			for (let e of n) t.unshift(c(e));
		} else e !== void 0 && t.push(c(e));
		return t;
	}
	static _$Eu(e, t) {
		let n = t.attribute;
		return !1 === n ? void 0 : typeof n == "string" ? n : typeof e == "string" ? e.toLowerCase() : void 0;
	}
	constructor() {
		super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
	}
	_$Ev() {
		this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
	}
	addController(e) {
		(this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
	}
	removeController(e) {
		this._$EO?.delete(e);
	}
	_$E_() {
		let e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
		for (let n of t.keys()) this.hasOwnProperty(n) && (e.set(n, this[n]), delete this[n]);
		e.size > 0 && (this._$Ep = e);
	}
	createRenderRoot() {
		let e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
		return s(e, this.constructor.elementStyles), e;
	}
	connectedCallback() {
		this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
	}
	enableUpdating(e) {}
	disconnectedCallback() {
		this._$EO?.forEach((e) => e.hostDisconnected?.());
	}
	attributeChangedCallback(e, t, n) {
		this._$AK(e, n);
	}
	_$ET(e, t) {
		let n = this.constructor.elementProperties.get(e), r = this.constructor._$Eu(e, n);
		if (r !== void 0 && !0 === n.reflect) {
			let i = (n.converter?.toAttribute === void 0 ? m : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? m : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? h)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
			this.C(e, t, n);
		}
		!1 === this.isUpdatePending && (this._$ES = this._$EP());
	}
	C(e, t, { useDefault: n, reflect: r, wrapped: i }, a) {
		n && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), !0 !== i || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || n || (t = void 0), this._$AL.set(e, t)), !0 === r && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
	}
	async _$EP() {
		this.isUpdatePending = !0;
		try {
			await this._$ES;
		} catch (e) {
			Promise.reject(e);
		}
		let e = this.scheduleUpdate();
		return e != null && await e, !this.isUpdatePending;
	}
	scheduleUpdate() {
		return this.performUpdate();
	}
	performUpdate() {
		if (!this.isUpdatePending) return;
		if (!this.hasUpdated) {
			if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
				for (let [e, t] of this._$Ep) this[e] = t;
				this._$Ep = void 0;
			}
			let e = this.constructor.elementProperties;
			if (e.size > 0) for (let [t, n] of e) {
				let { wrapped: e } = n, r = this[t];
				!0 !== e || this._$AL.has(t) || r === void 0 || this.C(t, void 0, n, r);
			}
		}
		let e = !1, t = this._$AL;
		try {
			e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((e) => e.hostUpdate?.()), this.update(t)) : this._$EM();
		} catch (t) {
			throw e = !1, this._$EM(), t;
		}
		e && this._$AE(t);
	}
	willUpdate(e) {}
	_$AE(e) {
		this._$EO?.forEach((e) => e.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
	}
	_$EM() {
		this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
	}
	get updateComplete() {
		return this.getUpdateComplete();
	}
	getUpdateComplete() {
		return this._$ES;
	}
	shouldUpdate(e) {
		return !0;
	}
	update(e) {
		this._$Eq &&= this._$Eq.forEach((e) => this._$ET(e, this[e])), this._$EM();
	}
	updated(e) {}
	firstUpdated(e) {}
};
_.elementStyles = [], _.shadowRootOptions = { mode: "open" }, _[p("elementProperties")] = /* @__PURE__ */ new Map(), _[p("finalized")] = /* @__PURE__ */ new Map(), ae?.({ ReactiveElement: _ }), (f.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var v = globalThis, oe = (e) => e, y = v.trustedTypes, b = y ? y.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, x = "$lit$", S = `lit$${Math.random().toFixed(9).slice(2)}$`, C = "?" + S, se = `<${C}>`, w = document, T = () => w.createComment(""), E = (e) => e === null || typeof e != "object" && typeof e != "function", D = Array.isArray, ce = (e) => D(e) || typeof e?.[Symbol.iterator] == "function", O = "[ 	\n\f\r]", k = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, A = /-->/g, j = />/g, M = RegExp(`>|${O}(?:([^\\s"'>=/]+)(${O}*=${O}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), N = /'/g, P = /"/g, F = /^(?:script|style|textarea|title)$/i, I = (e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}), L = I(1), R = I(2), z = Symbol.for("lit-noChange"), B = Symbol.for("lit-nothing"), V = /* @__PURE__ */ new WeakMap(), H = w.createTreeWalker(w, 129);
function U(e, t) {
	if (!D(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return b === void 0 ? t : b.createHTML(t);
}
var le = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = k;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === k ? c[1] === "!--" ? o = A : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = M) : (F.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = M) : o = j : o === M ? c[0] === ">" ? (o = i ?? k, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? M : c[3] === "\"" ? P : N) : o === P || o === N ? o = M : o === A || o === j ? o = k : (o = M, i = void 0);
		let d = o === M && e[t + 1].startsWith("/>") ? " " : "";
		a += o === k ? n + se : l >= 0 ? (r.push(s), n.slice(0, l) + x + n.slice(l) + S + d) : n + S + (l === -2 ? t : d);
	}
	return [U(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, W = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = le(t, n);
		if (this.el = e.createElement(l, r), H.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = H.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(x)) {
					let t = u[o++], n = i.getAttribute(e).split(S), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? de : r[1] === "?" ? fe : r[1] === "@" ? pe : q
					}), i.removeAttribute(e);
				} else e.startsWith(S) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (F.test(i.tagName)) {
					let e = i.textContent.split(S), t = e.length - 1;
					if (t > 0) {
						i.textContent = y ? y.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], T()), H.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], T());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === C) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(S, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += S.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = w.createElement("template");
		return n.innerHTML = e, n;
	}
};
function G(e, t, n = e, r) {
	if (t === z) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = E(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = G(e, i._$AS(e, t.values), i, r)), t;
}
var ue = class {
	constructor(e, t) {
		this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
	}
	get parentNode() {
		return this._$AM.parentNode;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	u(e) {
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? w).importNode(t, !0);
		H.currentNode = r;
		let i = H.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new K(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new me(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = H.nextNode(), a++);
		}
		return H.currentNode = w, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, K = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = B, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
	}
	get parentNode() {
		let e = this._$AA.parentNode, t = this._$AM;
		return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
	}
	get startNode() {
		return this._$AA;
	}
	get endNode() {
		return this._$AB;
	}
	_$AI(e, t = this) {
		e = G(this, e, t), E(e) ? e === B || e == null || e === "" ? (this._$AH !== B && this._$AR(), this._$AH = B) : e !== this._$AH && e !== z && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? ce(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== B && E(this._$AH) ? this._$AA.nextSibling.data = e : this.T(w.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = W.createElement(U(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new ue(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = V.get(e.strings);
		return t === void 0 && V.set(e.strings, t = new W(e)), t;
	}
	k(t) {
		D(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(T()), this.O(T()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = oe(e).nextSibling;
			oe(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, q = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = B, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = B;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = G(this, e, t, 0), a = !E(e) || e !== this._$AH && e !== z, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = G(this, r[n + o], t, o), s === z && (s = this._$AH[o]), a ||= !E(s) || s !== this._$AH[o], s === B ? e = B : e !== B && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === B ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, de = class extends q {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === B ? void 0 : e;
	}
}, fe = class extends q {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== B);
	}
}, pe = class extends q {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = G(this, e, t, 0) ?? B) === z) return;
		let n = this._$AH, r = e === B && n !== B || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== B && (n === B || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, me = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		G(this, e);
	}
};
(0, v.litHtmlPolyfillSupport)?.(W, K), (v.litHtmlVersions ??= []).push("3.3.3");
var he = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new K(t.insertBefore(T(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, J = globalThis, Y = class extends _ {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = he(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return z;
	}
};
Y._$litElement$ = !0, Y.finalized = !0, J.litElementHydrateSupport?.({ LitElement: Y }), (0, J.litElementPolyfillSupport)?.({ LitElement: Y }), (J.litElementVersions ??= []).push("4.2.2");
// src/api.ts
var ge = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/info" }), _e = async (e, t, n) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/recap/get",
	scope: t,
	...n
})).recap, ve = async (e, t, n) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/generate",
	scope: t,
	...n
})).job, ye = (e, t) => e.connection.subscribeMessage((e) => {
	t(e.job);
}, { type: "ha_wrapped/subscribe" }), X = (e) => typeof e == "object" && e && "message" in e ? String(e.message) : "Wrapped could not load. Check the connection and try again.", be = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/status" }), xe = (e, t) => e.year === t.year && e.month === t.month && e.start === t.start && e.end === t.end, Se = (e, t = "en") => {
	if (e.start && e.end) {
		let n = /* @__PURE__ */ new Date(`${e.end}T00:00:00Z`);
		n.setUTCDate(n.getUTCDate() - 1);
		let r = {
			dateStyle: "medium",
			timeZone: "UTC"
		};
		return `${(/* @__PURE__ */ new Date(`${e.start}T00:00:00Z`)).toLocaleDateString(t, r)} to ${n.toLocaleDateString(t, r)}`;
	}
	return e.month ? new Date(e.year, e.month - 1, 1).toLocaleDateString(t, {
		month: "long",
		year: "numeric"
	}) : String(e.year);
}, Z = o`
  :host {
    --wrapped-ink: #14213d;
    --wrapped-cream: #fff6e9;
    --wrapped-ribbon: #ff6b57;
    --wrapped-knot: #e2473a;
    --wrapped-gold: #ffb627;
  }
`;
o`
  .tile {
    border-radius: 20px;
    padding: 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-height: 148px;
  }
  .tile.ink {
    background: var(--wrapped-ink);
    color: var(--wrapped-cream);
  }
  .tile.ribbon {
    background: var(--wrapped-ribbon);
    color: var(--wrapped-ink);
  }
  .kicker {
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    opacity: 0.8;
  }
  .big {
    font-size: 30px;
    font-weight: 800;
    line-height: 1.1;
  }
  .small {
    font-size: 15px;
    font-weight: 600;
    opacity: 0.9;
  }
  .actions {
    margin-top: auto;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  button {
    font: inherit;
    font-weight: 700;
    font-size: 14px;
    border: 0;
    border-radius: 999px;
    padding: 8px 16px;
    cursor: pointer;
    background: var(--wrapped-cream);
    color: var(--wrapped-ink);
  }
  button:disabled {
    opacity: 0.6;
    cursor: progress;
  }
  button:focus-visible {
    outline: 3px solid var(--wrapped-gold);
    outline-offset: 2px;
  }
`;
// src/card.ts
var Ce = class extends Y {
	constructor(...e) {
		super(...e), this._config = {
			type: "custom:ha-wrapped-card",
			scope: "me",
			mode: "teaser"
		}, this._info = null, this._error = "", this._owner = "";
	}
	static {
		this.properties = {
			hass: { attribute: !1 },
			_config: { state: !0 },
			_info: { state: !0 },
			_error: { state: !0 }
		};
	}
	static {
		this.styles = [Z, o`
      :host {
        display: block;
      }
      .body {
        padding: 16px;
      }
      a {
        display: inline-block;
        padding: 12px 0;
        font-weight: 700;
        color: var(--primary-color, #14213d);
      }
      a:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      .error {
        color: var(--error-color, #b00020);
        padding: 16px;
      }
    `];
	}
	static getStubConfig() {
		return {
			type: "custom:ha-wrapped-card",
			scope: "me",
			mode: "teaser"
		};
	}
	static getConfigElement() {
		return Promise.resolve(document.createElement("ha-wrapped-card-editor"));
	}
	setConfig(e) {
		if (e.scope !== void 0 && ![
			"home",
			"me",
			"user"
		].includes(e.scope)) throw Error("Choose scope home or me.");
		if (e.mode !== void 0 && !["teaser", "story"].includes(e.mode)) throw Error("Choose mode teaser or story.");
		if (e.period && (!Number.isInteger(e.period.year) || e.period.year < 2e3)) throw Error("Choose a valid period year.");
		this._config = { ...e };
	}
	getCardSize() {
		return this._config.mode === "story" ? 8 : 3;
	}
	willUpdate() {
		let e = this.hass;
		!e || this._owner === e.user.id && this._connection === e.connection || (this._owner = e.user.id, this._connection = e.connection, this._info = null, this._error = "", ge(e).then((t) => {
			this.hass?.user.id === e.user.id && this.isConnected && (this._info = t);
		}).catch((t) => {
			this.hass?.user.id === e.user.id && (this._error = X(t));
		}));
	}
	render() {
		if (this._error) return L`<ha-card
        ><p class="error" role="alert">${this._error}</p></ha-card
      >`;
		let e = this._info;
		if (!this.hass || !e) return L`<ha-card
        ><p class="body" role="status">Loading Wrapped…</p></ha-card
      >`;
		let t = this._config.scope === "home" ? "home" : "user";
		return (t === "home" ? e.can_view_home : e.has_user_wrapped) ? L`<ha-card
      ><div class="body">
        <ha-wrapped-tile
          .hass=${this.hass}
          scope=${t}
          .request=${this._config.period ?? { year: e.default_year }}
          mode=${this._config.mode ?? "teaser"}
          ?can-generate=${t === "user" || e.can_generate_home}
        ></ha-wrapped-tile>
        <a
          href="/wrapped"
          @click=${(e) => {
			e.preventDefault(), history.pushState(null, "", "/wrapped"), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
		}}
          >Open Wrapped</a
        >
      </div></ha-card
    >` : L`${B}`;
	}
}, we = class extends Y {
	constructor(...e) {
		super(...e), this._config = Ce.getStubConfig();
	}
	static {
		this.properties = { _config: { state: !0 } };
	}
	static {
		this.styles = o`
    label {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin: 16px 0;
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
		return L`<label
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
      ${this._config.period?.month ? L`<label
              >Month<select
                .value=${String(this._config.period.month)}
                @change=${(e) => {
			this._change({ period: {
				year: this._config.period?.year ?? (/* @__PURE__ */ new Date()).getFullYear(),
				month: Number(e.target.value)
			} });
		}}
              >
                ${Array.from({ length: 12 }, (e, t) => L`<option value=${t + 1}>${new Date(2025, t, 1).toLocaleString(void 0, { month: "long" })}</option>`)}
              </select></label
            >` : B}
      ${this._config.period?.start ? L`<label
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
              /></label>` : B}`;
	}
}, Te = class extends Y {
	constructor(...e) {
		super(...e), this.narrow = !1, this._info = null, this._error = "", this._scope = "home", this._year = (/* @__PURE__ */ new Date()).getFullYear(), this._kind = "year", this._month = 1, this._start = "2025-01-01", this._end = "2025-12-31", this._view = "story", this._recap = null, this._status = null, this._owner = "";
	}
	static {
		this.properties = {
			hass: { attribute: !1 },
			narrow: { type: Boolean },
			_info: { state: !0 },
			_error: { state: !0 },
			_scope: { state: !0 },
			_year: { state: !0 },
			_kind: { state: !0 },
			_month: { state: !0 },
			_start: { state: !0 },
			_end: { state: !0 },
			_view: { state: !0 },
			_recap: { state: !0 },
			_status: { state: !0 }
		};
	}
	static {
		this.styles = [Z, o`
      :host {
        display: block;
        min-height: 100%;
        background: var(--primary-background-color, #f5f5f5);
        color: var(--primary-text-color, #14213d);
      }
      * {
        box-sizing: border-box;
      }
      header {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px;
        border-bottom: 1px solid var(--divider-color, #ddd);
        font-size: 20px;
      }
      main {
        max-width: 920px;
        margin: 0 auto;
        padding: 24px max(16px, env(safe-area-inset-right))
          max(36px, env(safe-area-inset-bottom))
          max(16px, env(safe-area-inset-left));
      }
      .toolbar {
        display: flex;
        align-items: end;
        gap: 16px;
        flex-wrap: wrap;
        margin-bottom: 24px;
      }
      label {
        display: flex;
        flex-direction: column;
        gap: 6px;
        font-size: 14px;
      }
      input,
      select,
      button {
        font: inherit;
        color: inherit;
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #9399a4);
        border-radius: 8px;
        min-height: 44px;
        padding: 10px 12px;
      }
      input {
        min-width: 0;
        max-width: 100%;
      }
      input[type="number"] {
        width: 100px;
      }
      button {
        cursor: pointer;
      }
      .view {
        margin-left: auto;
      }
      button:focus-visible,
      input:focus-visible,
      select:focus-visible,
      summary:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      h1 {
        font-size: 28px;
        font-weight: 800;
        margin: 0 0 20px;
      }
      h2 {
        font-size: 20px;
        margin: 28px 0 12px;
      }
      p,
      li {
        line-height: 1.5;
        overflow-wrap: anywhere;
      }
      dl {
        display: grid;
        grid-template-columns: minmax(120px, 1fr) 2fr;
        gap: 10px 20px;
      }
      dt {
        font-weight: 600;
      }
      dd {
        margin: 0;
        overflow-wrap: anywhere;
      }
      progress {
        width: 100%;
        accent-color: var(--wrapped-knot);
      }
      .error {
        color: var(--error-color, #b00020);
      }
      @media (max-width: 480px) {
        .toolbar {
          gap: 12px;
        }
        .view {
          margin-left: 0;
        }
        dl {
          grid-template-columns: 1fr;
          gap: 5px;
        }
        dd {
          margin-bottom: 12px;
        }
      }
    `];
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = void 0, this._connection = void 0;
	}
	willUpdate() {
		let e = this.hass;
		if (!e || this._owner === e.user.id && this._connection === e.connection) return;
		this._owner = e.user.id, this._connection = e.connection, this._info = null, this._recap = null, this._status = null;
		let t = e.user.id;
		ge(e).then((e) => {
			this.hass?.user.id === t && this.isConnected && (this._info = e, this._year = e.default_year, this._scope = e.can_view_home ? "home" : "user", this._start = `${String(e.default_year)}-01-01`, this._end = `${String(e.default_year)}-12-31`, e.is_admin && this._refreshStatus());
		}).catch((e) => {
			this.hass?.user.id === t && (this._error = X(e));
		}), this._unsubscribe?.then((e) => e()), this._unsubscribe = ye(e, () => {
			this._view === "status" && this._info?.is_admin && this._refreshStatus();
		}), this._unsubscribe.catch((e) => {
			this._error = X(e);
		});
	}
	_period() {
		if (this._kind === "month") return {
			year: this._year,
			month: this._month
		};
		if (this._kind === "custom") {
			if (!this._start || !this._end || this._end < this._start) return null;
			let e = /* @__PURE__ */ new Date(`${this._end}T00:00:00Z`);
			return e.setUTCDate(e.getUTCDate() + 1), Number.isFinite(e.getTime()) ? {
				year: Number(this._start.slice(0, 4)),
				start: this._start,
				end: e.toISOString().slice(0, 10)
			} : null;
		}
		return Number.isInteger(this._year) ? { year: this._year } : null;
	}
	async _refreshStatus() {
		let e = this.hass;
		if (e && this._info?.is_admin) try {
			let t = await be(e);
			this.hass?.user.id === e.user.id && (this._status = t);
		} catch (e) {
			this._error = X(e);
		}
	}
	async _regenerate() {
		let e = this._period();
		if (this.hass && e && this._info?.is_admin) try {
			await ve(this.hass, this._scope, e), await this._refreshStatus();
		} catch (e) {
			this._error = X(e);
		}
	}
	_adminStatus() {
		let e = this._recap, t = this._status;
		return L`<section aria-label="Generation status">
      <h1>Generation status</h1>
      <button
        @click=${() => {
			this._refreshStatus();
		}}
      >
        Refresh status
      </button>
      <button
        ?disabled=${t?.running}
        @click=${() => {
			this._regenerate();
		}}
      >
        Regenerate selected recap
      </button>
      ${t?.jobs.map((e) => L`<p>
              ${e.scope === "home" ? "Home" : "Personal"} ${e.year}:
              ${e.state}
            </p>
            ${e.state === "generating" ? L`<progress aria-label="Generation progress" max="1" value=${e.progress}></progress>` : B}`)}
      ${t?.recorder ? L`<h2>Recorder</h2>
              <dl>
                <dt>Database</dt>
                <dd>${t.recorder.dialect}</dd>
                <dt>Schema</dt>
                <dd>
                  ${t.recorder.schema_version}
                  (${t.recorder.schema_supported ? "supported" : "detailed counting disabled"})
                </dd>
              </dl>` : B}
      <h2>Coverage</h2>
      ${e ? L`<h3>By source</h3>
              <dl>
                ${Array.from(new Set(e.cards.flatMap((e) => e.fact?.sources ?? []))).map((t) => {
			let n = e.cards.flatMap((e) => e.fact?.sources.includes(t) ? [e.fact] : []).map((e) => e.coverage.fraction);
			return L`<dt>
                      ${{
				S1: "Long-term statistics",
				S5: "Registries",
				S6: "Energy preferences",
				S8: "System and backups"
			}[t] ?? t}
                    </dt>
                    <dd>
                      ${n.some((e) => e === null) ? "Historical completeness unknown" : `${String(Math.round(Math.min(...n.filter((e) => e !== null)) * 100))}% of period hours observed`}.
                    </dd>`;
		})}
              </dl>
              <h3>By insight</h3>` : B}
      ${e ? L`<dl>
              ${e.cards.filter((e) => e.fact).map((e) => L`<dt>${e.headline}</dt>
                      <dd>
                        ${e.fact?.coverage.fraction === null ? "Completeness unknown" : `${String(Math.round((e.fact?.coverage.fraction ?? 0) * 100))}% of hours`}.
                        ${e.fact?.coverage.note}
                      </dd>`)}
            </dl>` : L`<p>Load a recap in the story view to inspect its coverage.</p>`}
      <h2>Skipped insights</h2>
      ${e && Object.keys(e.skipped).length ? L`<dl>
              ${Object.entries(e.skipped).map(([e, t]) => L`<dt>${e.replaceAll("_", " ")}</dt>
                    <dd>${t}</dd>`)}
            </dl>` : L`<p>No skipped insight details are available.</p>`}
      ${e && Object.keys(e.unavailable).length ? L`<h2>Unavailable sources</h2>
              <dl>
                ${Object.entries(e.unavailable).map(([e, t]) => L`<dt>${e}</dt>
                      <dd>${t}</dd>`)}
              </dl>` : B}
      <h2>AI send preview</h2>
      <p>
        AI narration is off in this preview. Nothing is sent to an AI Task
        entity.
      </p>
      <p>Use Regenerate recap in the story view to make a new version.</p>
    </section>`;
	}
	render() {
		let e = this._info, t = this._period();
		return L`<header>
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button
        ><span>Wrapped</span>
      </header>
      <main>
        ${this._error ? L`<p class="error" role="alert">
                ${this._error}
                <button
                  @click=${() => {
			this._connection = void 0, this._error = "", this.requestUpdate();
		}}
                >
                  Retry connection
                </button>
              </p>` : B}
        ${e ? L`<div class="toolbar">
                  <label
                    >Recap<select
                      .value=${this._scope}
                      @change=${(e) => {
			this._scope = e.target.value, this._recap = null;
		}}
                    >
                      ${e.can_view_home ? L`<option value="home">Home Wrapped</option>` : B}${e.has_user_wrapped ? L`<option value="user">My Wrapped</option>` : B}
                    </select></label
                  >
                  <label
                    >Period<select
                      .value=${this._kind}
                      @change=${(e) => {
			this._kind = e.target.value, this._recap = null;
		}}
                    >
                      <option value="year">Year</option>
                      <option value="month">Month</option>
                      <option value="custom">Custom dates</option>
                    </select></label
                  >
                  ${this._kind === "custom" ? B : L`<label
                          >Year<input
                            type="number"
                            min="2000"
                            max=${(/* @__PURE__ */ new Date()).getFullYear()}
                            .value=${String(this._year)}
                            @change=${(e) => {
			this._year = Number(e.target.value), this._recap = null;
		}}
                        /></label>`}
                  ${this._kind === "month" ? L`<label
                          >Month<select
                            .value=${String(this._month)}
                            @change=${(e) => {
			this._month = Number(e.target.value), this._recap = null;
		}}
                          >
                            ${Array.from({ length: 12 }, (e, t) => L`<option value=${t + 1}>${new Date(2025, t, 1).toLocaleString(this.hass?.language, { month: "long" })}</option>`)}
                          </select></label
                        >` : B}
                  ${this._kind === "custom" ? L`<label
                            >From<input
                              type="date"
                              .value=${this._start}
                              @change=${(e) => {
			this._start = e.target.value, this._recap = null;
		}} /></label
                          ><label
                            >Through<input
                              type="date"
                              .value=${this._end}
                              @change=${(e) => {
			this._end = e.target.value, this._recap = null;
		}}
                          /></label>` : B}
                  ${e.is_admin ? L`<button
                          class="view"
                          @click=${() => {
			this._view = this._view === "story" ? "status" : "story", this._view === "status" && this._refreshStatus();
		}}
                        >
                          ${this._view === "story" ? "Generation status" : "Back to story"}
                        </button>` : B}
                </div>
                <div ?hidden=${this._view !== "story"}>
                  ${t ? L`<ha-wrapped-tile
                          .suspended=${this._view !== "story"}
                          .hass=${this.hass}
                          scope=${this._scope}
                          .request=${t}
                          mode="story"
                          ?can-generate=${this._scope === "user" || e.can_generate_home}
                          @recap-loaded=${(e) => {
			this._recap = e.detail;
		}}
                        ></ha-wrapped-tile>` : L`<p>Choose a valid date range.</p>`}
                </div>
                ${this._view === "status" && e.is_admin ? this._adminStatus() : B}` : L`<p role="status">Loading Wrapped…</p>`}
      </main>`;
	}
}, Ee = {
	ATTRIBUTE: 1,
	CHILD: 2,
	PROPERTY: 3,
	BOOLEAN_ATTRIBUTE: 4,
	EVENT: 5,
	ELEMENT: 6
}, De = (e) => (...t) => ({
	_$litDirective$: e,
	values: t
}), Oe = class {
	constructor(e) {}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AT(e, t, n) {
		this._$Ct = e, this._$AM = t, this._$Ci = n;
	}
	_$AS(e, t) {
		return this.update(e, t);
	}
	update(e, t) {
		return this.render(...t);
	}
}, ke = "important", Ae = " !" + ke, je = De(class extends Oe {
	constructor(e) {
		if (super(e), e.type !== Ee.ATTRIBUTE || e.name !== "style" || e.strings?.length > 2) throw Error("The `styleMap` directive must be used in the `style` attribute and must be the only part in the attribute.");
	}
	render(e) {
		return Object.keys(e).reduce((t, n) => {
			let r = e[n];
			return r == null ? t : t + `${n = n.includes("-") ? n : n.replace(/(?:^(webkit|moz|ms|o)|)(?=[A-Z])/g, "-$&").toLowerCase()}:${r};`;
		}, "");
	}
	update(e, [t]) {
		let { style: n } = e.element;
		if (this.ft === void 0) return this.ft = new Set(Object.keys(t)), this.render(t);
		for (let e of this.ft) t[e] ?? (this.ft.delete(e), e.includes("-") ? n.removeProperty(e) : n[e] = null);
		for (let e in t) {
			let r = t[e];
			if (r != null) {
				this.ft.add(e);
				let t = typeof r == "string" && r.endsWith(Ae);
				e.includes("-") || t ? n.setProperty(e, t ? r.slice(0, -11) : r, t ? ke : "") : n[e] = r;
			}
		}
		return z;
	}
}), Q = (e, t = "en") => new Intl.NumberFormat(t, {
	maximumFractionDigits: 2,
	notation: Math.abs(e) >= 1e4 ? "compact" : "standard"
}).format(e), Me = (e) => Array.isArray(e) ? e.flatMap((e) => typeof e != "object" || !e || !("label" in e) || !("value" in e) || typeof e.label != "string" || typeof e.value != "number" || !Number.isFinite(e.value) ? [] : [{
	label: e.label,
	value: e.value
}]) : [], Ne = (e, t, n) => L`<details class="data-table">
    <summary>Chart values</summary>
    <table>
      <thead>
        <tr>
          <th>Period</th>
          <th>Value</th>
        </tr>
      </thead>
      <tbody>
        ${e.map((e) => L`<tr>
              <th>${e.label}</th>
              <td>${Q(e.value, n)} ${t}</td>
            </tr>`)}
      </tbody>
    </table>
  </details>`;
function Pe(e, t, n, r) {
	let i = e.fact, a = i?.unit === "count" ? "" : i?.unit ?? "", o = Me(e.data ?? i?.details.ranking ?? i?.details.monthly);
	if (e.visual === "summary_grid") return L`<div class="summary">
      ${t.filter((t) => e.card_ids?.includes(t.id)).map((e) => L`<button
              class="summary-item"
              @click=${() => {
		r(e.id);
	}}
            >
              <span>${e.headline}</span>
              <strong
                >${e.fact ? Q(e.fact.value, n) : ""}
                ${e.fact?.unit === "count" ? "" : e.fact?.unit}</strong
              >
            </button>`)}
    </div>`;
	if (e.visual === "ranked_list" || e.visual === "zone_list") return L`<ol class="ranking">
      ${o.slice(0, e.visual === "ranked_list" ? 5 : o.length).map((e) => L`<li>
              <span>${e.label}</span
              ><strong>${Q(e.value, n)} ${a}</strong>
            </li>`)}
    </ol>`;
	if ([
		"monthly_bars",
		"heat_strip",
		"clock"
	].includes(e.visual)) {
		if (!o.length) return L`<p>No chart data for this period.</p>`;
		let t = Math.max(...o.map((e) => Math.abs(e.value)), 1);
		return e.visual === "clock" ? L`<div class="clock">
          ${R`<svg viewBox="0 0 240 240" role="img" aria-label="Activity by hour; values below">
        ${o.slice(0, 24).map((e, n) => {
			let r = n / 24 * Math.PI * 2 - Math.PI / 2, i = 54 + Math.abs(e.value) / t * 44;
			return R`<line x1=${120 + Math.cos(r) * 50} y1=${120 + Math.sin(r) * 50}
            x2=${120 + Math.cos(r) * i} y2=${120 + Math.sin(r) * i} stroke="currentColor" stroke-width="7"><title>${e.label}: ${e.value}</title></line>`;
		})}<text x="120" y="21" text-anchor="middle">00</text><text x="220" y="125" text-anchor="middle">06</text>
        <text x="120" y="230" text-anchor="middle">12</text><text x="20" y="125" text-anchor="middle">18</text></svg>`}
        </div>
        ${Ne(o, a, n)}` : L`${i && e.visual === "monthly_bars" ? L`<p class="chart-total">${Q(i.value, n)} ${a}</p>` : B}
      <div
        class="bars ${e.visual === "heat_strip" ? "heat" : ""}"
        aria-hidden="true"
      >
        ${o.map((e) => L`<div class="bar-column">
              <div
                class="bar"
                style=${je({
			"--height": `${String(Math.abs(e.value) / t * 100)}%`,
			"--strength": String(.15 + Math.abs(e.value) / t * .85)
		})}
              ></div>
              <span
                >${e.label.match(/^\d{4}-\d{2}$/) ? e.label.slice(-2) : e.label}</span
              >
            </div>`)}
      </div>
      ${Ne(o, a, n)}`;
	}
	if (e.visual === "comparison" && i) {
		let e = i.details.minimum, t = typeof e == "number" ? e : i.comparison;
		return L`<div class="comparison">
        <div>
          <span>${typeof e == "number" ? "Low" : "Previous period"}</span>
          <strong
            >${t === null ? "Unavailable" : Q(t, n)}
            ${a}</strong
          >
        </div>
        <div>
          <span>${typeof e == "number" ? "High" : "This period"}</span
          ><strong>${Q(i.value, n)} ${a}</strong>
        </div>
      </div>
      ${typeof i.details.maximum_date == "string" && typeof i.details.minimum_date == "string" ? L`<p class="detail">High on ${i.details.maximum_date}; low on ${i.details.minimum_date}.</p>` : B}`;
	}
	return i ? L`<p class="metric">
      ${Q(i.value, n)} <span>${a}</span>
    </p>` : e.visual === "archetype" ? L`<div class="archetype-mark" aria-hidden="true">
      ${R`<svg viewBox="0 0 80 80"><path d="M12 34 40 10 68 34v35H12Z M31 69V45h18v24" fill="none" stroke="currentColor" stroke-width="4"/></svg>`}
    </div>` : B;
}
// src/tile.ts
var Fe = class extends Y {
	constructor(...e) {
		super(...e), this.scope = "user", this.request = { year: (/* @__PURE__ */ new Date()).getFullYear() }, this.mode = "teaser", this.canGenerate = !1, this.suspended = !1, this._recap = null, this._job = null, this._error = "", this._loading = !0, this._pending = !1, this._key = "", this._epoch = 0, this._owner = "";
	}
	static {
		this.properties = {
			hass: { attribute: !1 },
			scope: { type: String },
			request: { attribute: !1 },
			mode: { type: String },
			canGenerate: {
				type: Boolean,
				attribute: "can-generate"
			},
			suspended: { type: Boolean },
			_recap: { state: !0 },
			_job: { state: !0 },
			_error: { state: !0 },
			_loading: { state: !0 },
			_pending: { state: !0 }
		};
	}
	static {
		this.styles = [Z, o`
      :host {
        display: block;
      }
      .teaser {
        background: var(--wrapped-ink);
        color: var(--wrapped-cream);
        padding: 24px;
        border-radius: 16px;
      }
      h2 {
        font-size: 25px;
        line-height: 1.2;
        margin: 0 0 12px;
        font-weight: 800;
        text-wrap: balance;
      }
      p {
        line-height: 1.5;
        margin: 8px 0 16px;
      }
      .top {
        font-size: 36px;
        font-weight: 800;
      }
      button {
        font: inherit;
        border: 1px solid var(--divider-color, #a1a7b2);
        border-radius: 8px;
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color, #14213d);
        padding: 11px 16px;
        cursor: pointer;
        min-height: 44px;
      }
      button:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      button:disabled {
        opacity: 0.5;
        cursor: progress;
      }
      .actions {
        display: flex;
        align-items: center;
        gap: 16px;
        flex-wrap: wrap;
        margin-top: 18px;
      }
      progress {
        accent-color: var(--wrapped-knot);
        max-width: 100%;
      }
      .error {
        color: var(--error-color, #b00020);
      }
    `];
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._epoch++, this._closeSubscription(), this._key = "";
	}
	_closeSubscription() {
		this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = void 0, this._connection = void 0;
	}
	willUpdate() {
		let e = this.hass;
		if (!e) return;
		(this._connection !== e.connection || this._owner !== e.user.id) && (this._closeSubscription(), this._connection = e.connection, this._owner = e.user.id, this._unsubscribe = ye(e, (e) => {
			e.scope !== this.scope || !xe(e, this.request) || e.scope === "user" && e.user_id !== this.hass?.user.id || (this._job = e, e.state === "ready" && this._load(), e.state === "error" && (this._error = "Generation failed. Try again or check Home Assistant's logs."));
		}), this._unsubscribe.catch((e) => {
			this.isConnected && (this._error = X(e));
		}));
		let t = `${e.user.id}:${this.scope}:${JSON.stringify(this.request)}`;
		t !== this._key && (this._key = t, this._recap = null, this._job = null, this._load());
	}
	async _load() {
		if (!this.hass) return;
		let e = ++this._epoch;
		this._loading = !0;
		try {
			let t = await _e(this.hass, this.scope, this.request);
			if (e !== this._epoch || !this.isConnected) return;
			this._recap = t, this._error = "", this.dispatchEvent(new CustomEvent("recap-loaded", {
				detail: t,
				bubbles: !0,
				composed: !0
			}));
		} catch (t) {
			e === this._epoch && (this._error = X(t));
		} finally {
			e === this._epoch && (this._loading = !1);
		}
	}
	async _generate() {
		if (!this.hass || this._pending) return;
		this._pending = !0, this._error = "";
		let e = this._key;
		try {
			let t = await ve(this.hass, this.scope, this.request);
			if (e !== this._key) return;
			this._job = t, t.state === "ready" && await this._load();
		} catch (t) {
			e === this._key && (this._error = X(t));
		} finally {
			this._pending = !1;
		}
	}
	render() {
		let e = this._recap, t = this._pending || this._job?.state === "generating", n = e?.cards.find((e) => e.fact)?.fact;
		return L`${this._error ? L`<p class="error" role="alert">
              ${this._error}
              <button
                @click=${() => {
			this._load();
		}}
              >
                Retry
              </button>
            </p>` : B}
      ${this._loading ? L`<p role="status">Loading your recap…</p>` : e && this.mode === "story" ? L`<ha-wrapped-story
                .cards=${e.cards}
                .language=${this.hass?.language ?? "en"}
                .suspended=${this.suspended}
              ></ha-wrapped-story>` : L`<section class="teaser">
                <h2>
                  ${this.scope === "home" ? "Home Wrapped" : "My Wrapped"}
                </h2>
                <p>${Se(this.request, this.hass?.language)}</p>
                ${n ? L`<p>${n.label}</p>
                        <p class="top">
                          ${Q(n.value, this.hass?.language)}
                          ${n.unit === "count" ? "" : n.unit}
                        </p>` : L`<p>
                        ${e ? "No insights have enough recorded data for this period." : "Choose a period and generate your recap when you are ready."}
                      </p>`}
              </section>`}
      <div class="actions">
        ${this.canGenerate ? L`<button
                ?disabled=${t}
                @click=${() => {
			this._generate();
		}}
              >
                ${e ? "Regenerate recap" : "Generate recap"}
              </button>` : B}
        ${t ? L`<label>Generating <progress max="1" value=${this._job?.progress ?? 0}></progress></label>` : B}
      </div>`;
	}
}, Ie = class extends Y {
	constructor(...e) {
		super(...e), this.cards = [], this.language = "en", this.reducedMotion = !1, this.suspended = !1, this._index = 0, this._playing = !1, this._systemReduced = !1, this._held = !1, this._resume = !1, this._motionChanged = (e) => {
			this._systemReduced = e.matches;
		}, this._key = (e) => {
			let t = e.composedPath()[0];
			t instanceof HTMLInputElement || t instanceof HTMLSelectElement || e.altKey || e.ctrlKey || e.metaKey || (e.key === "ArrowRight" && (e.preventDefault(), this._advance(1)), e.key === "ArrowLeft" && (e.preventDefault(), this._advance(-1)), e.key === " " && !(t instanceof HTMLButtonElement) && (e.preventDefault(), this._toggle()));
		};
	}
	static {
		this.properties = {
			cards: { attribute: !1 },
			language: { type: String },
			reducedMotion: { type: Boolean },
			suspended: { type: Boolean },
			_index: { state: !0 },
			_playing: { state: !0 },
			_systemReduced: { state: !0 }
		};
	}
	static {
		this.styles = [Z, o`
      :host {
        display: block;
        color: var(--wrapped-cream);
        font-family: var(
          --paper-font-body1_-_font-family,
          "Segoe UI",
          sans-serif
        );
      }
      * {
        box-sizing: border-box;
      }
      ::selection {
        background: var(--wrapped-gold);
        color: var(--wrapped-ink);
      }
      .surface {
        background: var(--wrapped-ink);
        border-radius: 24px;
        padding: clamp(22px, 5vw, 56px);
        min-height: 440px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        position: relative;
        touch-action: pan-y;
        overflow-wrap: anywhere;
      }
      .surface.ribbon {
        background: var(--wrapped-ribbon);
        color: var(--wrapped-ink);
      }
      .surface.gold {
        background: var(--wrapped-gold);
        color: var(--wrapped-ink);
      }
      .position {
        display: flex;
        gap: 12px;
        align-items: center;
        margin: 0 0 12px;
        font-size: 14px;
        color: var(--primary-text-color, #14213d);
      }
      .position span { flex:0 0 auto; white-space:nowrap; }
      progress {
        flex:1;
        width:auto;
        height: 5px;
        accent-color: var(--wrapped-knot);
        border: 0;
        appearance:none;
        background:var(--divider-color,#a4a9b2);
      }
      progress::-webkit-progress-bar { background:var(--divider-color,#a4a9b2); }
      progress::-webkit-progress-value { background:var(--wrapped-knot); }
      progress::-moz-progress-bar { background:var(--wrapped-knot); }
      h2 {
        font-size: clamp(27px, 4vw, 52px);
        line-height: 1.12;
        font-weight: 800;
        margin: 0 0 24px;
        max-width: 18ch;
        text-wrap: balance;
      }
      .metric {
        font-size: clamp(48px, 9vw, 96px);
        line-height: 1.05;
        font-weight: 800;
        margin: 4px 0 20px;
        font-variant-numeric: tabular-nums;
      }
      .metric span {
        /* The unit inherits a 48px minimum metric size: .35em is at least 16.8px. */
        --slop-allow: tiny-body-text;
        font-size: 0.35em;
        font-weight: 600;
      }
      .chart-total {
        font-size: 36px;
        font-weight: 800;
        margin: 0;
        font-variant-numeric: tabular-nums;
      }
      .copy,
      .detail {
        font-size: 16px;
        line-height: 1.5;
        margin: 8px 0 0;
        max-width: 60ch;
      }
      .coverage {
        margin-top: 32px;
        font-size: 13px;
        line-height: 1.5;
        max-width: 65ch;
      }
      .controls {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 16px;
        color: var(--primary-text-color, #14213d);
      }
      button {
        font: inherit;
        border: 1px solid var(--divider-color, #b4b6be);
        border-radius: 8px;
        background: var(--card-background-color, #fff);
        color: var(--primary-text-color, #14213d);
        padding: 11px 15px;
        min-height: 44px;
        cursor: pointer;
      }
      button:hover {
        border-color: currentColor;
      }
      button:disabled {
        opacity: 0.5;
        cursor: default;
      }
      button:focus-visible,
      summary:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      .motion {
        display: flex;
        align-items: center;
        gap: 7px;
        margin-left: auto;
        font-size: 13px;
        min-height: 44px;
      }
      input {
        accent-color: var(--wrapped-knot);
        width: 18px;
        height: 18px;
      }
      .comparison {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 24px;
      }
      .comparison span {
        display: block;
        margin-bottom: 8px;
        font-size: 15px;
      }
      .comparison strong {
        font-size: clamp(24px, 5vw, 48px);
        font-variant-numeric: tabular-nums;
      }
      .ranking {
        padding: 0;
        list-style-position: inside;
        margin: 0;
      }
      .ranking li {
        padding: 12px 0;
        display: flex;
        gap: 18px;
        justify-content: space-between;
        border-bottom: 1px solid currentColor;
        line-height: 1.4;
      }
      .ranking strong {
        white-space: nowrap;
        font-variant-numeric: tabular-nums;
      }
      .summary {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
        gap: 16px 24px;
      }
      .summary-item {
        background: transparent;
        color: inherit;
        border: 0;
        border-radius: 0;
        border-bottom: 1px solid currentColor;
        padding: 12px 0;
        text-align: left;
      }
      .summary-item span {
        display: block;
        font-size: 14px;
        line-height: 1.5;
      }
      .summary-item strong {
        display: block;
        font-size: 26px;
        margin-top: 6px;
      }
      .bars {
        height: 180px;
        display: flex;
        align-items: stretch;
        gap: 5px;
        margin: 18px 0;
      }
      .bar-column {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        text-align: center;
      }
      .bar {
        height: var(--height);
        background: currentColor;
        min-height: 1px;
      }
      .bar-column span {
        font-size: 11px;
        line-height: 1.4;
        padding-top: 7px;
        overflow: hidden;
      }
      .heat {
        height: 64px;
      }
      .heat .bar {
        height: 32px;
        opacity: var(--strength);
      }
      .clock {
        max-width: 260px;
        margin: 0 auto;
      }
      svg {
        width: 100%;
        display: block;
      }
      svg text {
        fill: currentColor;
        font: 12px sans-serif;
      }
      .archetype-mark {
        width: 80px;
        margin-bottom: 16px;
      }
      details {
        margin-top: 16px;
        font-size: 14px;
      }
      summary {
        cursor: pointer;
        padding: 8px 0;
      }
      table {
        width: 100%;
        border-collapse: collapse;
      }
      th,
      td {
        text-align: left;
        padding: 8px 0;
        border-bottom: 1px solid currentColor;
      }
      td {
        text-align: right;
      }
      @media (max-width: 480px) {
        .surface {
          min-height: 400px;
          border-radius: 16px;
        }
        .motion {
          margin-left: 0;
        }
        .summary {
          grid-template-columns: 1fr 1fr;
        }
      }
      @media (prefers-reduced-motion: reduce) {
        * {
          scroll-behavior: auto;
        }
      }
    `];
	}
	connectedCallback() {
		super.connectedCallback(), this.setAttribute("tabindex", "0"), this.setAttribute("role", "region"), this.setAttribute("aria-label", "Wrapped story"), this.addEventListener("keydown", this._key), this._media = matchMedia("(prefers-reduced-motion: reduce)"), this._systemReduced = this._media.matches, this._media.addEventListener("change", this._motionChanged);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.removeEventListener("keydown", this._key), this._media?.removeEventListener("change", this._motionChanged), clearTimeout(this._timer), clearTimeout(this._hold), this._playing = !1;
	}
	updated(e) {
		e.has("cards") && (this._index = 0, this._playing = !1), clearTimeout(this._timer), (this.reducedMotion || this._systemReduced || this.suspended) && (this._playing = !1), this._playing && this._index < this.cards.length - 1 && (this._timer = setTimeout(() => {
			this._advance(1);
		}, 6e3));
	}
	_advance(e) {
		this._index = Math.max(0, Math.min(this.cards.length - 1, this._index + e)), this._index === this.cards.length - 1 && (this._playing = !1);
	}
	_toggle() {
		this.reducedMotion || this._systemReduced || (this._index === this.cards.length - 1 && (this._index = 0), this._playing = !this._playing);
	}
	_pointerDown(e) {
		e.composedPath().some((e) => e instanceof HTMLElement && ["BUTTON", "SUMMARY"].includes(e.tagName)) || (this._down = {
			x: e.clientX,
			y: e.clientY
		}, this._held = !1, this._resume = this._playing, this._hold = setTimeout(() => {
			this._held = !0, this._playing = !1;
		}, 250));
	}
	_pointerUp(e) {
		if (clearTimeout(this._hold), !this._down) return;
		let t = e.clientX - this._down.x, n = e.clientY - this._down.y;
		if (this._down = void 0, this._held) {
			this._playing = this._resume;
			return;
		}
		if (Math.abs(n) > Math.abs(t) && Math.abs(n) > 30) return;
		if (Math.abs(t) > 40) {
			this._advance(t < 0 ? 1 : -1);
			return;
		}
		let r = e.currentTarget instanceof HTMLElement ? e.currentTarget.getBoundingClientRect() : null;
		this._advance(r && e.clientX - r.left < r.width / 3 ? -1 : 1);
	}
	render() {
		let e = this.cards[this._index];
		if (!e) return L`<p>No story cards are available for this period.</p>`;
		let t = e.fact?.coverage.fraction, n = e.visual === "intro" || e.visual === "outro" ? "ribbon" : e.visual === "archetype" ? "gold" : "";
		return L`<div class="position">
        <span aria-live="polite"
          >${this._index + 1} / ${this.cards.length}</span
        >
        <progress
          aria-label="Story position"
          max=${this.cards.length}
          value=${this._index + 1}
        ></progress>
      </div>
      <article
        class="surface ${n}"
        @pointerdown=${(e) => {
			this._pointerDown(e);
		}}
        @pointerup=${(e) => {
			this._pointerUp(e);
		}}
        @pointercancel=${() => {
			clearTimeout(this._hold), this._down = void 0, this._playing = this._resume;
		}}
      >
        <h2>${e.headline}</h2>
        ${Pe(e, this.cards, this.language, (e) => {
			this._index = Math.max(0, this.cards.findIndex((t) => t.id === e));
		})}
        ${e.subline && !e.fact ? L`<p class="copy">${e.subline}</p>` : B}
        ${e.fact ? L`<footer class="coverage">
                ${t === null ? "Historical completeness unknown." : `${String(Math.round((t ?? 0) * 100))}% of period hours recorded.`}
                ${e.fact.coverage.note}
                ${typeof e.fact.details.method == "string" ? L`<br />${e.fact.details.method}` : B}
              </footer>` : B}
      </article>
      <nav class="controls" aria-label="Story navigation">
        <button
          @click=${() => {
			this._advance(-1);
		}}
          ?disabled=${this._index === 0}
        >
          Previous
        </button>
        <button
          @click=${() => {
			this._toggle();
		}}
          ?disabled=${this.reducedMotion || this._systemReduced}
        >
          ${this._playing ? "Pause" : "Play story"}
        </button>
        <button
          @click=${() => {
			this._advance(1);
		}}
          ?disabled=${this._index >= this.cards.length - 1}
        >
          Next
        </button>
        <label class="motion"
          ><input
            type="checkbox"
            .checked=${this.reducedMotion || this._systemReduced}
            ?disabled=${this._systemReduced}
            @change=${(e) => {
			this.reducedMotion = e.target.checked;
		}}
          />Reduced motion</label
        >
      </nav>`;
	}
}, $ = (e, t) => {
	customElements.get(e) || customElements.define(e, t);
};
$("ha-wrapped-tile", Fe), $("ha-wrapped-panel", Te), $("ha-wrapped-card", Ce), $("ha-wrapped-card-editor", we), $("ha-wrapped-story", Ie), window.customCards ??= [], window.customCards.some((e) => e.type === "ha-wrapped-card") || window.customCards.push({
	type: "ha-wrapped-card",
	name: "HA Wrapped",
	description: "Your Wrapped recap, with a link to the full story.",
	preview: !1
});
