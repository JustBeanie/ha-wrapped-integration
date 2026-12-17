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
})(e) : e, { is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: f, getOwnPropertySymbols: p, getPrototypeOf: m } = Object, h = globalThis, g = h.trustedTypes, ee = g ? g.emptyScript : "", te = h.reactiveElementPolyfillSupport, _ = (e, t) => e, ne = {
	toAttribute(e, t) {
		switch (t) {
			case Boolean:
				e = e ? ee : null;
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
}, re = (e, t) => !l(e, t), ie = {
	attribute: !0,
	type: String,
	converter: ne,
	reflect: !1,
	useDefault: !1,
	hasChanged: re
};
Symbol.metadata ??= Symbol("metadata"), h.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var v = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = ie) {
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
		return this.elementProperties.get(e) ?? ie;
	}
	static _$Ei() {
		if (this.hasOwnProperty(_("elementProperties"))) return;
		let e = m(this);
		e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
	}
	static finalize() {
		if (this.hasOwnProperty(_("finalized"))) return;
		if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(_("properties"))) {
			let e = this.properties, t = [...f(e), ...p(e)];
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
			let i = (n.converter?.toAttribute === void 0 ? ne : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? ne : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? re)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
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
v.elementStyles = [], v.shadowRootOptions = { mode: "open" }, v[_("elementProperties")] = /* @__PURE__ */ new Map(), v[_("finalized")] = /* @__PURE__ */ new Map(), te?.({ ReactiveElement: v }), (h.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var ae = globalThis, oe = (e) => e, y = ae.trustedTypes, se = y ? y.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, ce = "$lit$", b = `lit$${Math.random().toFixed(9).slice(2)}$`, le = "?" + b, ue = `<${le}>`, x = document, S = () => x.createComment(""), C = (e) => e === null || typeof e != "object" && typeof e != "function", de = Array.isArray, fe = (e) => de(e) || typeof e?.[Symbol.iterator] == "function", pe = "[ 	\n\f\r]", w = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, me = /-->/g, he = />/g, T = RegExp(`>|${pe}(?:([^\\s"'>=/]+)(${pe}*=${pe}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`, "g"), ge = /'/g, _e = /"/g, ve = /^(?:script|style|textarea|title)$/i, ye = (e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}), E = ye(1), D = ye(2), O = Symbol.for("lit-noChange"), k = Symbol.for("lit-nothing"), be = /* @__PURE__ */ new WeakMap(), A = x.createTreeWalker(x, 129);
function xe(e, t) {
	if (!de(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return se === void 0 ? t : se.createHTML(t);
}
var Se = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = w;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, c = o.exec(n), c !== null);) u = o.lastIndex, o === w ? c[1] === "!--" ? o = me : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = T) : (ve.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = T) : o = he : o === T ? c[0] === ">" ? (o = i ?? w, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? T : c[3] === "\"" ? _e : ge) : o === _e || o === ge ? o = T : o === me || o === he ? o = w : (o = T, i = void 0);
		let d = o === T && e[t + 1].startsWith("/>") ? " " : "";
		a += o === w ? n + ue : l >= 0 ? (r.push(s), n.slice(0, l) + ce + n.slice(l) + b + d) : n + b + (l === -2 ? t : d);
	}
	return [xe(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, Ce = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = Se(t, n);
		if (this.el = e.createElement(l, r), A.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = A.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(ce)) {
					let t = u[o++], n = i.getAttribute(e).split(b), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? Te : r[1] === "?" ? Ee : r[1] === "@" ? De : N
					}), i.removeAttribute(e);
				} else e.startsWith(b) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (ve.test(i.tagName)) {
					let e = i.textContent.split(b), t = e.length - 1;
					if (t > 0) {
						i.textContent = y ? y.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], S()), A.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], S());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === le) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(b, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += b.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = x.createElement("template");
		return n.innerHTML = e, n;
	}
};
function j(e, t, n = e, r) {
	if (t === O) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = C(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e), i._$AT(e, n, r)), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = j(e, i._$AS(e, t.values), i, r)), t;
}
var we = class {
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
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? x).importNode(t, !0);
		A.currentNode = r;
		let i = A.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new M(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new Oe(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = A.nextNode(), a++);
		}
		return A.currentNode = x, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, M = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = k, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
		e = j(this, e, t), C(e) ? e === k || e == null || e === "" ? (this._$AH !== k && this._$AR(), this._$AH = k) : e !== this._$AH && e !== O && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? fe(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== k && C(this._$AH) ? this._$AA.nextSibling.data = e : this.T(x.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = Ce.createElement(xe(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new we(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = be.get(e.strings);
		return t === void 0 && be.set(e.strings, t = new Ce(e)), t;
	}
	k(t) {
		de(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(S()), this.O(S()), this, this.options)) : r = n[i], r._$AI(a), i++;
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
}, N = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = k, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = k;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = j(this, e, t, 0), a = !C(e) || e !== this._$AH && e !== O, a && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) s = j(this, r[n + o], t, o), s === O && (s = this._$AH[o]), a ||= !C(s) || s !== this._$AH[o], s === k ? e = k : e !== k && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === k ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, Te = class extends N {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === k ? void 0 : e;
	}
}, Ee = class extends N {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== k);
	}
}, De = class extends N {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = j(this, e, t, 0) ?? k) === O) return;
		let n = this._$AH, r = e === k && n !== k || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== k && (n === k || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, Oe = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		j(this, e);
	}
}, ke = {
	M: ce,
	P: b,
	A: le,
	C: 1,
	L: Se,
	R: we,
	D: fe,
	V: j,
	I: M,
	H: N,
	N: Ee,
	U: De,
	B: Te,
	F: Oe
};
(0, ae.litHtmlPolyfillSupport)?.(Ce, M), (ae.litHtmlVersions ??= []).push("3.3.3");
var Ae = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new M(t.insertBefore(S(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, je = globalThis, P = class extends v {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Ae(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return O;
	}
};
P._$litElement$ = !0, P.finalized = !0, je.litElementHydrateSupport?.({ LitElement: P }), (0, je.litElementPolyfillSupport)?.({ LitElement: P }), (je.litElementVersions ??= []).push("4.2.2");
// src/api.ts
var Me = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/info" }), Ne = async (e, t, n) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/recap/get",
	scope: t,
	...n
})).recap, Pe = async (e, t, n) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/generate",
	scope: t,
	...n
})).job, Fe = (e, t, n = () => void 0) => e.connection.subscribeMessage((e) => {
	e.privacy_changed && n(), e.job && t(e.job);
}, { type: "ha_wrapped/subscribe" }), Ie = async (e, t) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/cancel",
	job_id: t.job_id,
	scope: t.scope,
	year: t.year,
	...t.user_id ? { user_id: t.user_id } : {},
	...t.month === void 0 ? {} : { month: t.month },
	...t.start ? {
		start: t.start,
		end: t.end
	} : {}
})).cancel_requested, Le = (e, t) => e?.job_id === t.job_id && (e.finished !== null || e.progress > t.progress || e.cancel_requested && !t.cancel_requested || !e.can_cancel && t.can_cancel) ? e : t, Re = (e, t) => e.connection.sendMessagePromise({
	type: "ha_wrapped/privacy/set",
	opted_out: t
}), F = (e) => typeof e == "object" && e && "message" in e ? String(e.message) : "Wrapped could not load. Check the connection and try again.", ze = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/sources/get" }), Be = (e, t) => e.connection.sendMessagePromise({
	type: "ha_wrapped/sources/set",
	...t
}), Ve = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/status" }), He = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/notifications/get" }), Ue = (e, t) => e.connection.sendMessagePromise({
	type: "ha_wrapped/notifications/set",
	targets: t
}), We = (e) => new URLSearchParams(e.replace(/^#/, "")).get("card") ?? void 0, Ge = (e, t) => {
	let n = new URLSearchParams(e), r = n.get("scope"), i = n.get("year") ?? "", a = Number(i);
	if (r !== "home" && r !== "user" || !/^\d{4}$/.test(i) || a < 2e3 || a > (/* @__PURE__ */ new Date()).getFullYear()) return null;
	let o = { year: a }, s = n.get("month"), c = n.get("start"), l = n.get("end");
	if (s !== null) {
		if (!/^(?:[1-9]|1[0-2])$/.test(s) || c !== null || l !== null) return null;
		o.month = Number(s);
	} else if (c !== null || l !== null) {
		let e = (e) => e !== null && /^\d{4}-\d{2}-\d{2}$/.test(e) && Number.isFinite(Date.parse(e)) && new Date(e).toISOString().slice(0, 10) === e;
		if (!e(c) || !e(l) || c >= l || Number(c.slice(0, 4)) !== a || Date.parse(l) - Date.parse(c) > 316224e5) return null;
		o.start = c, o.end = l;
	}
	return {
		scope: r === "home" && !t.can_view_home ? "user" : r,
		request: o
	};
}, Ke = (e, t) => e.year === t.year && e.month === t.month && e.start === t.start && e.end === t.end, qe = (e, t = "en") => {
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
}, Je = (e, t, n) => e.connection.sendMessagePromise({
	type: "ha_wrapped/narration/preview",
	scope: t,
	...n
}), I = o`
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
var Ye = class extends P {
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
		this.styles = [I, o`
      :host {
        display: block;
      }
      .body {
        padding: 16px;
      }
      .error {
        color: var(--error-color, #b00020);
        padding: 16px;
      }
    `];
	}
	connectedCallback() {
		super.connectedCallback(), this._connection || this.requestUpdate();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = void 0, this._owner = "", this._connection = void 0;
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
		if (e.controls !== void 0 && !["playback", "none"].includes(e.controls)) throw Error("Choose controls playback or none.");
		if (e.period && (!Number.isInteger(e.period.year) || e.period.year < 2e3)) throw Error("Choose a valid period year.");
		this._config = { ...e };
	}
	getCardSize() {
		return this._config.mode === "story" ? 8 : 3;
	}
	willUpdate() {
		let e = this.hass;
		!e || this._owner === e.user.id && this._connection === e.connection || (this._owner = e.user.id, this._connection = e.connection, this._info = null, this._error = "", this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = Fe(e, () => void 0, () => {
			this._info = null, this._refreshInfo(e);
		}), this._unsubscribe.catch((e) => {
			this._error = F(e);
		}), this._refreshInfo(e));
	}
	async _refreshInfo(e) {
		await Me(e).then((t) => {
			this.hass?.user.id === e.user.id && this.hass.connection === e.connection && this.isConnected && (this._info = t);
		}).catch((t) => {
			this.hass?.user.id === e.user.id && this.hass.connection === e.connection && (this._error = F(t));
		});
	}
	render() {
		if (this._error) return E`<ha-card
        ><p class="error" role="alert">${this._error}</p></ha-card
      >`;
		let e = this._info;
		if (!this.hass || !e) return E`<ha-card
        ><p class="body" role="status">Loading Wrapped…</p></ha-card
      >`;
		let t = this._config.scope === "home" ? "home" : "user";
		return (t === "home" ? e.can_view_home : e.has_user_wrapped) ? E`<ha-card
      ><div class="body">
        <ha-wrapped-tile
          .hass=${this.hass}
          scope=${t}
          .request=${this._config.period ?? { year: e.default_year }}
          mode=${this._config.mode ?? "teaser"}
          .controls=${this._config.controls ?? "playback"}
          .autoplay=${this._config.autoplay ?? !1}
          ?can-generate=${t === "user" || e.can_generate_home}
          in-card
          .engine=${e.engine ?? 0}
        ></ha-wrapped-tile></div
    ></ha-card>` : E`${k}`;
	}
}, Xe = class extends P {
	constructor(...e) {
		super(...e), this._config = Ye.getStubConfig();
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
		return E`<label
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
      ${this._config.mode === "story" ? E`<label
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
              >` : k}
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
      ${this._config.period?.month ? E`<label
              >Month<select
                .value=${String(this._config.period.month)}
                @change=${(e) => {
			this._change({ period: {
				year: this._config.period?.year ?? (/* @__PURE__ */ new Date()).getFullYear(),
				month: Number(e.target.value)
			} });
		}}
              >
                ${Array.from({ length: 12 }, (e, t) => E`<option value=${t + 1}>${new Date(2025, t, 1).toLocaleString(void 0, { month: "long" })}</option>`)}
              </select></label
            >` : k}
      ${this._config.period?.start ? E`<label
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
              /></label>` : k}`;
	}
}, L = {
	ATTRIBUTE: 1,
	CHILD: 2,
	PROPERTY: 3,
	BOOLEAN_ATTRIBUTE: 4,
	EVENT: 5,
	ELEMENT: 6
}, Ze = (e) => (...t) => ({
	_$litDirective$: e,
	values: t
}), Qe = class {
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
}, { I: $e } = ke, et = (e) => e.strings === void 0, tt = {}, nt = (e, t = tt) => e._$AH = t, R = Ze(class extends Qe {
	constructor(e) {
		if (super(e), e.type !== L.PROPERTY && e.type !== L.ATTRIBUTE && e.type !== L.BOOLEAN_ATTRIBUTE) throw Error("The `live` directive is not allowed on child or event bindings");
		if (!et(e)) throw Error("`live` bindings can only contain a single expression");
	}
	render(e) {
		return e;
	}
	update(e, [t]) {
		if (t === O || t === k) return t;
		let n = e.element, r = e.name;
		if (e.type === L.PROPERTY) {
			if (t === n[r]) return O;
		} else if (e.type === L.BOOLEAN_ATTRIBUTE) {
			if (!!t === n.hasAttribute(r)) return O;
		} else if (e.type === L.ATTRIBUTE && n.getAttribute(r) === t + "") return O;
		return nt(e), t;
	}
}), rt = class extends P {
	constructor(...e) {
		super(...e), this.enabled = !0, this.revision = 0, this._data = null, this._loading = !0, this._saving = !1, this._error = "", this._note = "", this._wanted = null, this._retry = null, this._owner = "", this._revision = -1, this._enabled = !0, this._epoch = 0;
	}
	static {
		this.properties = {
			hass: { attribute: !1 },
			enabled: { type: Boolean },
			revision: { type: Number },
			_data: { state: !0 },
			_loading: { state: !0 },
			_saving: { state: !0 },
			_error: { state: !0 },
			_note: { state: !0 }
		};
	}
	static {
		this.styles = o`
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
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._epoch++, this._connection = void 0;
	}
	willUpdate() {
		let e = this.hass;
		if (!e) return;
		let t = this._owner !== e.user.id || this._connection !== e.connection, n = this._enabled !== this.enabled;
		(t || n || this._revision !== this.revision) && (this._owner = e.user.id, this._connection = e.connection, this._revision = this.revision, this._enabled = this.enabled, (t || n) && (this._data = null, this._saving = !1, this._wanted = null, this._retry = null, this._note = ""), this._saving || this._load());
	}
	async _load() {
		let e = this.hass;
		if (!e) return;
		let t = ++this._epoch;
		this._loading = !0, this._error = "";
		try {
			let n = await ze(e);
			t === this._epoch && this.isConnected && (this._data = n);
		} catch (e) {
			t === this._epoch && (this._error = F(e));
		} finally {
			t === this._epoch && (this._loading = !1);
		}
	}
	async _save(e) {
		let t = this.hass;
		if (!t || !this.enabled || !this._data?.enabled || this._saving) return;
		let n = this._epoch;
		this._saving = !0, this._wanted = e, this._retry = null, this._error = this._note = "";
		try {
			let r = await Be(t, e);
			if (n !== this._epoch || !this.isConnected) return;
			this._data = {
				...this._data,
				sources: r
			}, this._note = "Your sources were saved. Regenerate your recap to use them.";
		} catch (t) {
			if (n !== this._epoch) return;
			this._error = F(t), this._retry = e;
		} finally {
			n === this._epoch && (this._saving = !1, this._wanted = null);
		}
	}
	_list(e, t) {
		let n = e === "calendar" ? "calendars" : "todos", r = this._data?.candidates.filter((t) => t.domain === e) ?? [];
		return E`<fieldset ?disabled=${this._saving}>
      <legend>
        ${e === "calendar" ? "Your calendars" : "Your to-do lists"}
      </legend>
      ${r.length ? r.map((e) => E`<label
                  ><input
                    type="checkbox"
                    .checked=${R(t[n].includes(e.entity_id))}
                    @change=${(r) => {
			let i = r.target.checked;
			this._save({
				...t,
				[n]: i ? [...t[n], e.entity_id] : t[n].filter((t) => t !== e.entity_id)
			});
		}}
                  />${e.name}</label
                >`) : E`<p>
              No readable ${e === "calendar" ? "calendars" : "to-do lists"}
              are available.
            </p>`}
    </fieldset>`;
	}
	render() {
		let e = this._wanted ?? this._data?.sources;
		return E`<h3>Sources for My Wrapped</h3>
      ${!this.enabled || this._data?.enabled === !1 ? E`<p>
              Your personal sources are off while your data is excluded from
              Wrapped.
            </p>` : this._loading ? E`<p role="status">Loading your sources…</p>` : e ? E`
                  <p>
                    Person and phone data use Home Assistant’s user mapping.
                    Choose only calendars and lists that belong to you. No
                    titles or coordinates are saved in your recap.
                  </p>
                  ${this._list("calendar", e)}
                  <p>
                    Calendar counts show scheduled events, without assuming you
                    attended. To-do counts include retained items with a dated
                    completion.
                  </p>
                  ${this._list("todo", e)}
                  <label
                    ><input
                      type="checkbox"
                      .checked=${R(e.share_manual_actions)}
                      ?disabled=${this._saving}
                      aria-describedby="share-explanation"
                      @change=${(t) => {
			this._save({
				...e,
				share_manual_actions: t.target.checked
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
                ` : k}
      <p role="status">${this._saving ? "Saving your sources…" : this._note}</p>
      ${this._error ? E`<p class="error" role="alert">${this._error}</p>
              <button
                ?disabled=${this._saving}
                @click=${() => {
			this._retry ? this._save(this._retry) : this._load();
		}}
              >
                ${this._retry ? "Retry saving sources" : "Retry loading sources"}
              </button>` : k}`;
	}
};
customElements.define("ha-wrapped-sources", rt);
// src/notifications.ts
var it = class extends P {
	constructor(...e) {
		super(...e), this.enabled = !0, this.revision = 0, this._data = null, this._loading = !0, this._saving = !1, this._error = "", this._note = "", this._wanted = null, this._retry = null, this._owner = "", this._revision = -1, this._enabled = !0, this._epoch = 0;
	}
	static {
		this.properties = {
			hass: { attribute: !1 },
			enabled: { type: Boolean },
			revision: { type: Number },
			_data: { state: !0 },
			_loading: { state: !0 },
			_saving: { state: !0 },
			_error: { state: !0 },
			_note: { state: !0 }
		};
	}
	static {
		this.styles = [rt.styles, o`
      input[aria-disabled="true"] {
        opacity: 0.5;
        cursor: progress;
      }
    `];
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._epoch++, this._connection = void 0;
	}
	willUpdate() {
		let e = this.hass;
		!e || this._owner === e.user.id && this._connection === e.connection && this._revision === this.revision && this._enabled === this.enabled || (this._owner = e.user.id, this._connection = e.connection, this._revision = this.revision, this._enabled = this.enabled, this._data = null, this._saving = !1, this._wanted = this._retry = null, this._note = "", this._load());
	}
	async _load() {
		let e = this.hass;
		if (!e) return;
		let t = ++this._epoch;
		this._loading = !0, this._error = "";
		try {
			let n = await He(e);
			t === this._epoch && this.isConnected && (this._data = n);
		} catch (e) {
			t === this._epoch && (this._error = F(e));
		} finally {
			t === this._epoch && (this._loading = !1);
		}
	}
	async _save(e) {
		let t = this.hass;
		if (!t || !this.enabled || !this._data?.enabled || this._saving) return;
		let n = this._epoch;
		this._saving = !0, this._wanted = e, this._retry = null, this._error = this._note = "";
		try {
			let r = await Ue(t, e);
			if (n !== this._epoch || !this.isConnected) return;
			this._data = {
				...this._data,
				targets: r.targets
			}, this._note = r.targets.length ? "Ready notifications are on for your selected devices." : "Ready notifications are off.";
		} catch (t) {
			if (n !== this._epoch) return;
			this._error = F(t), this._retry = e;
		} finally {
			n === this._epoch && (this._saving = !1, this._wanted = null);
		}
	}
	render() {
		let e = this._wanted ?? this._data?.targets ?? [];
		return E`<h3>Ready notifications</h3>
      ${!this.enabled || this._data?.enabled === !1 ? E`<p>
              Notifications are off while your data is excluded from Wrapped.
            </p>` : this._loading ? E`<p role="status">Loading your notification settings…</p>` : this._data ? E`
                  <p>
                    Choose your Companion app devices. Notifications contain a
                    link to Wrapped, with no recap details. Leave all devices
                    unchecked to keep notifications off.
                  </p>
                  ${this._data.candidates.length ? E`<fieldset aria-busy=${this._saving}>
                          <legend>Notify these devices</legend>
                          ${this._data.candidates.map((t) => E`<label
                                ><input
                                  type="checkbox"
                                  aria-disabled=${this._saving}
                                  @click=${(e) => {
			this._saving && e.preventDefault();
		}}
                                  .checked=${R(e.includes(t.id))}
                                  @change=${(n) => {
			let r = n.target.checked;
			this._save(r ? [...e, t.id] : e.filter((e) => e !== t.id));
		}}
                                />${t.name}</label
                              >`)}
                        </fieldset>` : E`<p>
                          No registered Companion app devices are available for
                          your account. Register your phone in the Companion app
                          to enable notifications.
                        </p>`}
                ` : k}
      <p role="status">
        ${this._saving ? "Saving your notification settings…" : this._note}
      </p>
      ${this._error ? E`<p class="error" role="alert">${this._error}</p>
              <button
                ?disabled=${this._saving}
                @click=${() => {
			this._retry === null ? this._load() : this._save(this._retry);
		}}
              >
                ${this._retry === null ? "Retry loading notifications" : "Retry saving notifications"}
              </button>` : k}`;
	}
};
customElements.get("ha-wrapped-notifications") || customElements.define("ha-wrapped-notifications", it);
// src/panel.ts
var at = {
	ok: "AI copy accepted for every card",
	partial: "AI copy accepted for some cards",
	fallback: "every AI card failed the checks, so the plain copy is shown",
	timeout: "the AI Task entity timed out, so the plain copy is shown",
	error: "the AI Task entity returned an error, so the plain copy is shown",
	unavailable: "the AI Task entity was unavailable, so the plain copy is shown"
}, ot = class extends P {
	constructor(...e) {
		super(...e), this.narrow = !1, this._info = null, this._error = "", this._scope = "home", this._year = (/* @__PURE__ */ new Date()).getFullYear(), this._kind = "year", this._month = 1, this._start = "2025-01-01", this._end = "2025-12-31", this._view = "story", this._recap = null, this._status = null, this._preview = null, this._savingPrivacy = !1, this._privacyNote = "", this._retryPrivacy = !1, this._privacyError = "", this._card = We(window.location.hash), this._hashChanged = () => {
			this._card = We(window.location.hash);
		}, this._requestedOptOut = !1, this._owner = "", this._statusEpoch = 0;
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
			_status: { state: !0 },
			_preview: { state: !0 },
			_savingPrivacy: { state: !0 },
			_privacyNote: { state: !0 },
			_retryPrivacy: { state: !0 },
			_privacyError: { state: !0 },
			_card: { state: !0 }
		};
	}
	static {
		this.styles = [I, o`
      .preview {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
        max-height: 24em;
        overflow: auto;
        padding: 0.75em;
        border: 1px solid var(--divider-color, #ccc);
        font-size: 0.85em;
      }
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
      button:disabled {
        opacity: 0.5;
        cursor: progress;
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
      .privacy {
        margin-bottom: 16px;
      }
      .privacy summary {
        cursor: pointer;
        min-height: 44px;
        padding: 12px 0;
      }
      .privacy p {
        max-width: 65ch;
      }
      .consent {
        flex-direction: row;
        align-items: center;
        font-size: 16px;
        min-height: 44px;
        cursor: pointer;
      }
      .consent input {
        width: 24px;
        min-height: 24px;
        margin: 10px 8px 10px 0;
        flex: none;
        accent-color: var(--wrapped-knot);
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
	connectedCallback() {
		super.connectedCallback(), this._hashChanged(), window.addEventListener("hashchange", this._hashChanged), this._connection || this.requestUpdate();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.removeEventListener("hashchange", this._hashChanged), this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = void 0, this._connection = void 0, this._statusEpoch++;
	}
	willUpdate() {
		let e = this.hass;
		if (!e || this._owner === e.user.id && this._connection === e.connection) return;
		this._owner = e.user.id, this._statusEpoch++, this._connection = e.connection, this._info = null, this._recap = null, this._status = null, this._savingPrivacy = !1, this._privacyNote = "", this._retryPrivacy = !1, this._requestedOptOut = !1, this._privacyError = "", this._error = "";
		let t = e.user.id, n = () => this.isConnected && this.hass?.connection === e.connection && this.hass.user.id === t;
		Me(e).then((n) => {
			if (this.hass?.user.id !== t || this.hass.connection !== e.connection || !this.isConnected) return;
			this._info = n, this._year = n.default_year, this._scope = n.can_view_home ? "home" : "user", this._start = `${String(n.default_year)}-01-01`, this._end = `${String(n.default_year)}-12-31`;
			let r = Ge(window.location.search, n);
			if (r) {
				if (this._scope = r.scope, this._year = r.request.year, r.request.month !== void 0) this._kind = "month", this._month = r.request.month;
				else if (r.request.start && r.request.end) {
					this._kind = "custom", this._start = r.request.start;
					let e = /* @__PURE__ */ new Date(`${r.request.end}T00:00:00Z`);
					e.setUTCDate(e.getUTCDate() - 1), this._end = e.toISOString().slice(0, 10);
				} else this._kind = "year";
			}
			n.is_admin && this._refreshStatus();
		}).catch((e) => {
			this.hass?.user.id === t && (this._error = F(e));
		}), this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = Fe(e, () => {
			n() && this._view === "status" && this._info?.is_admin && this._refreshStatus();
		}, () => {
			n() && this._refreshPrivacy();
		}), this._unsubscribe.catch((e) => {
			n() && (this._error = F(e));
		});
	}
	async _refreshPrivacy() {
		let e = this.hass;
		if (e) {
			this._recap = null;
			try {
				let t = await Me(e);
				this.hass?.user.id === e.user.id && this.hass.connection === e.connection && this.isConnected && (this._info = t);
			} catch (t) {
				this.hass?.connection === e.connection && (this._error = F(t));
			}
		}
	}
	async _setOptOut(e) {
		await this._saveOptOut(e.target.checked);
	}
	async _saveOptOut(e) {
		let t = this.hass;
		if (t && !this._savingPrivacy) {
			this._requestedOptOut = e, this._savingPrivacy = !0, this._privacyNote = "", this._retryPrivacy = !1, this._error = "", this._privacyError = "";
			try {
				await Re(t, e), this.hass?.user.id === t.user.id && this.hass.connection === t.connection && (this._privacyNote = "Your preference was saved.");
			} catch (e) {
				this.hass?.user.id === t.user.id && this.hass.connection === t.connection && (this._privacyError = F(e), this._retryPrivacy = !0);
			} finally {
				this.hass?.user.id === t.user.id && this.hass.connection === t.connection && (await this._refreshPrivacy(), this._savingPrivacy = !1);
			}
		}
	}
	_privacyControls(e) {
		return E`<details class="privacy">
      <summary>My Wrapped privacy</summary>
      <label class="consent"
        ><input
          type="checkbox"
          .checked=${R(this._savingPrivacy ? this._requestedOptOut : e.user_opted_out)}
          ?disabled=${this._savingPrivacy}
          @change=${(e) => {
			this._setOptOut(e);
		}}
          aria-describedby="privacy-explanation"
        />Don’t generate mine</label
      >
      <p id="privacy-explanation">
        Opting out removes your saved personal recaps and leaves your person,
        phone data and attributed actions out of new recaps. Home Wrapped needs
        regeneration after privacy changes.
      </p>
      ${e.user_excluded_by_admin ? E`<p>An administrator has also excluded your data from Wrapped. Changing this preference does not override that exclusion.</p>` : k}
      <p role="status">
        ${this._savingPrivacy ? "Saving your preference…" : this._privacyNote}
      </p>
      ${this._privacyError ? E`<p class="error" role="alert">${this._privacyError}</p>` : k}
      ${this._retryPrivacy ? E`<button
              ?disabled=${this._savingPrivacy}
              @click=${() => {
			this._saveOptOut(this._requestedOptOut);
		}}
            >
              Retry saving privacy preference
            </button>` : k}
      <ha-wrapped-sources
        .hass=${this.hass}
        .enabled=${e.has_user_wrapped}
        .revision=${e.privacy_revision}
      ></ha-wrapped-sources>
      <ha-wrapped-notifications
        .hass=${this.hass}
        .enabled=${e.has_user_wrapped}
        .revision=${e.privacy_revision}
      ></ha-wrapped-notifications>
    </details>`;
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
		if (!e || !this._info?.is_admin) return;
		let t = e.user.id, n = ++this._statusEpoch, r = () => this.isConnected && this._statusEpoch === n && this.hass?.connection === e.connection && this.hass.user.id === t && !!this._info?.is_admin;
		try {
			let t = await Ve(e);
			r() && (this._status = t);
			let n = this._period(), i = n ? await Je(e, this._scope, n) : null;
			r() && (this._preview = i);
		} catch (e) {
			r() && (this._error = F(e));
		}
	}
	async _regenerate() {
		let e = this._period();
		if (this.hass && e && this._info?.is_admin) try {
			await Pe(this.hass, this._scope, e), await this._refreshStatus();
		} catch (e) {
			this._error = F(e);
		}
	}
	_adminStatus() {
		let e = this._recap, t = this._status;
		return E`<section aria-label="Generation status">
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
      ${t?.jobs.map((e) => E`<section
            aria-label=${`${e.scope === "home" ? "Home" : "Personal"} ${qe(e, this.hass?.language)} generation`}
          >
            <h2>
              ${e.scope === "home" ? "Home" : "Personal"}
              ${qe(e, this.hass?.language)}
            </h2>
            <ha-wrapped-job-controls
              .hass=${this.hass}
              .job=${e}
              .canStop=${!0}
              @refresh-job=${() => {
			this._refreshStatus();
		}}
            ></ha-wrapped-job-controls>
          </section>`)}
      ${t?.recovery?.restoring ? E`<p role="status">Checking interrupted generation before resuming…</p>` : k}
      ${t?.recovery?.error ? E`<p class="error" role="alert">${t.recovery.error}</p>` : k}
      ${t?.recorder ? E`<h2>Recorder</h2>
              <dl>
                <dt>Database</dt>
                <dd>${t.recorder.dialect}</dd>
                <dt>Schema</dt>
                <dd>
                  ${t.recorder.schema_version}
                  (${t.recorder.schema_supported ? "supported" : "detailed counting disabled"})
                </dd>
              </dl>` : k}
      <h2>Coverage</h2>
      ${e ? E`<h3>By source</h3>
              <dl>
                ${Array.from(new Set(e.cards.flatMap((e) => e.fact?.sources ?? []))).map((t) => {
			let n = e.cards.flatMap((e) => e.fact?.sources.includes(t) ? [e.fact] : []).map((e) => e.coverage.fraction);
			return E`<dt>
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
              <h3>By insight</h3>` : k}
      ${e ? E`<dl>
              ${e.cards.filter((e) => e.fact).map((e) => E`<dt>${e.headline}</dt>
                      <dd>
                        ${e.fact?.coverage.fraction === null ? "Completeness unknown" : `${String(Math.round((e.fact?.coverage.fraction ?? 0) * 100))}% of hours`}.
                        ${e.fact?.coverage.note}
                      </dd>`)}
            </dl>` : E`<p>Load a recap in the story view to inspect its coverage.</p>`}
      <h2>Skipped insights</h2>
      ${e && Object.keys(e.skipped).length ? E`<dl>
              ${Object.entries(e.skipped).map(([e, t]) => E`<dt>${e.replaceAll("_", " ")}</dt>
                    <dd>${t}</dd>`)}
            </dl>` : E`<p>No skipped insight details are available.</p>`}
      ${e && Object.keys(e.unavailable).length ? E`<h2>Unavailable sources</h2>
              <dl>
                ${Object.entries(e.unavailable).map(([e, t]) => E`<dt>${e}</dt>
                      <dd>${t}</dd>`)}
              </dl>` : k}
      <h2>AI send preview</h2>
      ${this._narrationStatus(e)}
      <p>Use Regenerate recap in the story view to make a new version.</p>
    </section>`;
	}
	_narrationStatus(e) {
		let t = this._preview, n = e?.narration;
		return t?.enabled ? E`${n ? E`<p>
            This version's narration:
            ${at[n.status]}${n.fallback?.length ? ` (${String(n.fallback.length)} cards kept plain copy)` : ""}.
          </p>` : k}
    ${t.preview ? E`<p>
              Regenerating sends this to
              <code>${t.preview.entity_id}</code>, and nothing else:
            </p>
            <pre class="preview">${t.preview.instructions}</pre>` : E`<p>Load a recap with insights to see what would be sent.</p>`}` : E`<p>
        AI narration is off. Nothing is sent to an AI Task entity. Choose one in
        HA Wrapped's options to turn it on.
      </p>`;
	}
	render() {
		let e = this._info, t = this._period();
		return E`<header>
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button
        ><span>Wrapped</span>
      </header>
      <main>
        ${this._error ? E`<p class="error" role="alert">
                ${this._error}
                <button
                  @click=${() => {
			this._connection = void 0, this._error = "", this.requestUpdate();
		}}
                >
                  Retry connection
                </button>
              </p>` : k}
        ${e ? E`<div class="toolbar">
                  <label
                    >Recap<select
                      .value=${this._scope}
                      @change=${(e) => {
			this._scope = e.target.value, this._recap = null;
		}}
                    >
                      ${e.can_view_home ? E`<option value="home">Home Wrapped</option>` : k}${e.can_set_privacy ? E`<option value="user">${e.has_user_wrapped ? "My Wrapped" : "My Wrapped (off)"}</option>` : k}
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
                  ${this._kind === "custom" ? k : E`<label
                          >Year<input
                            type="number"
                            min="2000"
                            max=${(/* @__PURE__ */ new Date()).getFullYear()}
                            .value=${String(this._year)}
                            @change=${(e) => {
			this._year = Number(e.target.value), this._recap = null;
		}}
                        /></label>`}
                  ${this._kind === "month" ? E`<label
                          >Month<select
                            .value=${String(this._month)}
                            @change=${(e) => {
			this._month = Number(e.target.value), this._recap = null;
		}}
                          >
                            ${Array.from({ length: 12 }, (e, t) => E`<option value=${t + 1} .selected=${this._month === t + 1}>${new Date(2025, t, 1).toLocaleString(this.hass?.language, { month: "long" })}</option>`)}
                          </select></label
                        >` : k}
                  ${this._kind === "custom" ? E`<label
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
                          /></label>` : k}
                  ${e.is_admin ? E`<button
                          class="view"
                          @click=${() => {
			this._view = this._view === "story" ? "status" : "story", this._view === "status" && this._refreshStatus();
		}}
                        >
                          ${this._view === "story" ? "Generation status" : "Back to story"}
                        </button>` : k}
                </div>
                ${e.can_set_privacy ? this._privacyControls(e) : k}
                <div ?hidden=${this._view !== "story"}>
                  ${(this._scope === "home" ? e.can_view_home : e.has_user_wrapped) ? t ? E`<ha-wrapped-tile
                            .suspended=${this._view !== "story"}
                            .hass=${this.hass}
                            scope=${this._scope}
                            .request=${t}
                            mode="story"
                            .start=${this._card}
                            .engine=${e.engine ?? 0}
                            ?can-generate=${this._scope === "user" || e.can_generate_home}
                            @recap-loaded=${(e) => {
			this._recap = e.detail;
		}}
                          ></ha-wrapped-tile>` : E`<p>Choose a valid date range.</p>` : E`<p>
                          ${this._scope === "home" ? "Home Wrapped is available to administrators." : "My Wrapped is off."}
                        </p>`}
                </div>
                ${this._view === "status" && e.is_admin ? this._adminStatus() : k}` : E`<p role="status">Loading Wrapped…</p>`}
      </main>`;
	}
}, st = (e) => e ?? k, ct = (e) => !(!e?.narration || e.narration.status !== "ok" && e.narration.status !== "partial" || !e.cards.some((e) => e.ai));
function lt(e) {
	let t = e.cards.map((e) => {
		if (!e.ai) return e;
		let t = e.ai.subline ?? e.subline;
		return {
			...e,
			headline: e.ai.headline ?? e.headline,
			...t === void 0 ? {} : { subline: t },
			narrated: !0
		};
	}), n = e.narration?.order ?? [], r = new Map(n.map((e, t) => [e, t])), i = t.filter((e) => r.has(e.id));
	i.sort((e, t) => (r.get(e.id) ?? 0) - (r.get(t.id) ?? 0));
	let a = 0;
	return t.map((e) => r.has(e.id) ? i[a++] ?? e : e);
}
// node_modules/lit-html/directives/style-map.js
var ut = "important", dt = " !" + ut, ft = Ze(class extends Qe {
	constructor(e) {
		if (super(e), e.type !== L.ATTRIBUTE || e.name !== "style" || e.strings?.length > 2) throw Error("The `styleMap` directive must be used in the `style` attribute and must be the only part in the attribute.");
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
				let t = typeof r == "string" && r.endsWith(dt);
				e.includes("-") || t ? n.setProperty(e, t ? r.slice(0, -11) : r, t ? ut : "") : n[e] = r;
			}
		}
		return O;
	}
}), z = (e, t = "en") => new Intl.NumberFormat(t, {
	maximumFractionDigits: Math.abs(e) >= 100 ? 0 : Math.abs(e) >= 10 ? 1 : 2,
	notation: Math.abs(e) >= 1e4 ? "compact" : "standard"
}).format(e), B = (e, t = "en") => e.display_value ?? (e.fact ? z(e.fact.value, t) : ""), V = (e) => e.display_unit ?? (e.fact?.unit === "count" ? "" : e.fact?.unit ?? ""), H = (e) => e.fact?.unit === "minutes after midnight" ? `Home time · ${e.fact.period.timezone}` : "", pt = (e) => Array.isArray(e) ? e.flatMap((e) => typeof e != "object" || !e || !("label" in e) || !("value" in e) || typeof e.label != "string" || typeof e.value != "number" || !Number.isFinite(e.value) ? [] : [{
	label: e.label,
	value: e.value
}]) : [], mt = (e, t, n) => E`<details class="data-table">
    <summary>Chart values</summary>
    <table>
      <thead>
        <tr>
          <th>Period</th>
          <th>Value</th>
        </tr>
      </thead>
      <tbody>
        ${e.map((e) => E`<tr>
              <th>${e.label}</th>
              <td>${z(e.value, n)} ${t}</td>
            </tr>`)}
      </tbody>
    </table>
  </details>`;
function ht(e, t, n, r) {
	let i = e.fact, a = V(e), o = pt(e.data ?? i?.details.ranking ?? i?.details.monthly);
	if (e.visual === "summary_grid") return E`<div class="summary">
      ${t.filter((t) => e.card_ids?.includes(t.id)).map((e) => E`<button
              class="summary-item"
              @click=${() => {
		r(e.id);
	}}
            >
              <span>${e.headline}</span>
              <strong
                >${B(e, n)} ${V(e)}</strong
              >
              ${H(e) ? E`<span>${H(e)}</span>` : k}
            </button>`)}
    </div>
    ${e.achievements?.length ? E`<ul class="achievements" aria-label="Achievements">
            ${e.achievements.map((e) => E`<li title=${e.subline} data-achievement=${e.id}>
                  ${e.headline}
                </li>`)}
          </ul>` : k}`;
	if (e.visual === "ranked_list" || e.visual === "zone_list") return E`<ol class="ranking">
      ${o.slice(0, e.visual === "ranked_list" ? 5 : o.length).map((e) => E`<li>
              <span>${e.label}</span
              ><strong>${z(e.value, n)} ${a}</strong>
            </li>`)}
    </ol>`;
	if ([
		"monthly_bars",
		"heat_strip",
		"clock"
	].includes(e.visual)) {
		if (!o.length) return E`<p>No chart data for this period.</p>`;
		let t = Math.max(...o.map((e) => Math.abs(e.value)), 1);
		return e.visual === "clock" ? E`<div class="clock">
          ${D`<svg viewBox="0 0 240 240" role="img" aria-label="Activity by hour; values below">
        ${o.slice(0, 24).map((e, n) => {
			let r = n / 24 * Math.PI * 2 - Math.PI / 2, i = 54 + Math.abs(e.value) / t * 44;
			return D`<line x1=${120 + Math.cos(r) * 50} y1=${120 + Math.sin(r) * 50}
            x2=${120 + Math.cos(r) * i} y2=${120 + Math.sin(r) * i} stroke="currentColor" stroke-width="7"><title>${e.label}: ${e.value}</title></line>`;
		})}<text x="120" y="21" text-anchor="middle">00</text><text x="220" y="125" text-anchor="middle">06</text>
        <text x="120" y="230" text-anchor="middle">12</text><text x="20" y="125" text-anchor="middle">18</text></svg>`}
        </div>
        ${mt(o, a, n)}` : E`${i && e.visual === "monthly_bars" ? E`<p class="chart-total">${z(i.value, n)} ${a}</p>` : k}
      <div
        class="bars ${e.visual === "heat_strip" ? "heat" : ""}"
        aria-hidden="true"
      >
        ${o.map((e) => E`<div class="bar-column">
              <div
                class="bar"
                style=${ft({
			"--height": `${String(Math.abs(e.value) / t * 100)}%`,
			"--strength": String(.15 + Math.abs(e.value) / t * .85)
		})}
              ></div>
              <span
                >${e.label.match(/^\d{4}-\d{2}$/) ? e.label.slice(-2) : e.label}</span
              >
            </div>`)}
      </div>
      ${mt(o, a, n)}`;
	}
	if (e.visual === "comparison" && i) {
		let e = i.details.minimum, t = typeof e == "number" ? e : i.comparison;
		return E`<div class="comparison">
        <div>
          <span>${typeof e == "number" ? "Low" : "Previous period"}</span>
          <strong
            >${t === null ? "Unavailable" : z(t, n)}
            ${a}</strong
          >
        </div>
        <div>
          <span>${typeof e == "number" ? "High" : "This period"}</span
          ><strong>${z(i.value, n)} ${a}</strong>
        </div>
      </div>
      ${typeof i.details.maximum_date == "string" && typeof i.details.minimum_date == "string" ? E`<p class="detail">High on ${i.details.maximum_date}; low on ${i.details.minimum_date}.</p>` : k}`;
	}
	return i ? E`<p class="metric">
        <span class="value">${B(e, n)}</span>
        <span class="unit">${a}</span>
      </p>
      ${H(e) ? E`<p class="detail">${H(e)}</p>` : k}` : e.visual === "archetype" ? E`<div class="archetype-mark" aria-hidden="true">
      ${D`<svg viewBox="0 0 80 80"><path d="M40 4 47 33 76 40 47 47 40 76 33 47 4 40 33 33Z" fill="currentColor"/></svg>`}
    </div>` : k;
}
// src/tile.ts
var gt = class extends P {
	constructor(...e) {
		super(...e), this.scope = "user", this.request = { year: (/* @__PURE__ */ new Date()).getFullYear() }, this.mode = "teaser", this.canGenerate = !1, this.suspended = !1, this.controls = "playback", this.autoplay = !1, this.inCard = !1, this.engine = 0, this._recap = null, this._job = null, this._error = "", this._loading = !0, this._pending = !1, this._jobError = "", this._plain = !1, this._session = 0, this._jobRevision = 0, this._statusEpoch = 0, this._key = "", this._epoch = 0, this._owner = "";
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
			controls: { type: String },
			autoplay: { type: Boolean },
			inCard: {
				type: Boolean,
				attribute: "in-card"
			},
			engine: { type: Number },
			start: { attribute: !1 },
			_recap: { state: !0 },
			_job: { state: !0 },
			_error: { state: !0 },
			_loading: { state: !0 },
			_pending: { state: !0 },
			_jobError: { state: !0 },
			_plain: { state: !0 }
		};
	}
	static {
		this.styles = [I, o`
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
      /* Controls handed to the story's "More options" menu look like menu items. */
      [slot="menu"] {
        display: flex;
        align-items: center;
        gap: 10px;
        width: 100%;
        text-align: left;
        border: 0;
        border-radius: 10px;
        background: transparent;
        color: inherit;
        padding: 10px 12px;
        min-height: 44px;
        font-size: 15px;
      }
      p.note[slot="menu"] {
        margin: 0;
        font-size: 13px;
        opacity: 0.8;
        min-height: 0;
      }
      a.open:not([slot]) {
        display: inline-block;
        padding: 12px 0;
        font-weight: 700;
        color: var(--primary-color, #14213d);
      }
      a.open:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      a[slot="menu"] {
        color: inherit;
        font-weight: inherit;
        text-decoration: none;
      }
      button[slot="menu"]:hover,
      a[slot="menu"]:hover {
        background: var(--secondary-background-color, #eef0f3);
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
	_storyCards(e) {
		return this._plain || !ct(e) ? e.cards : (this._narrated?.recap !== e && (this._narrated = {
			recap: e,
			cards: lt(e)
		}), this._narrated.cards);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._epoch++, this._session++, this._closeSubscription(), this._key = "";
	}
	_closeSubscription() {
		this._unsubscribe?.then((e) => e()).catch(() => void 0), this._unsubscribe = void 0, this._connection = void 0;
	}
	willUpdate() {
		let e = this.hass;
		if (!e) return;
		if (this._connection !== e.connection || this._owner !== e.user.id) {
			this._session++, this._key = "", this._closeSubscription(), this._connection = e.connection, this._owner = e.user.id;
			let t = e.user.id, n = () => this.isConnected && this.hass?.connection === e.connection && this.hass.user.id === t;
			this._unsubscribe = Fe(e, (e) => {
				n() && e.scope === this.scope && Ke(e, this.request) && (e.scope !== "user" || e.user_id === this.hass?.user.id) && (this._jobRevision++, this._job = Le(this._job, e), e.state === "ready" && this._load(), e.state === "error" && (this._error = "Generation failed. Try again or check Home Assistant's logs."));
			}, () => {
				n() && (this._recap = null, this._job = null, this._load());
			}), this._unsubscribe.catch((e) => {
				n() && (this._error = F(e));
			});
		}
		let t = `${e.user.id}:${this.scope}:${JSON.stringify(this.request)}`;
		t !== this._key && (this._session++, this._key = t, this._recap = null, this._job = null, this._pending = !1, this._jobError = "", this._load(), this._refreshJob());
	}
	async _refreshJob() {
		let e = this.hass;
		if (!e) return;
		let t = this._session, n = this._jobRevision, r = e.user.id, i = ++this._statusEpoch, a = () => this.isConnected && this._session === t && this.hass?.user.id === r && this._statusEpoch === i && this.hass.connection === e.connection;
		try {
			let t = await Ve(e);
			if (!a()) return;
			if (n === this._jobRevision) {
				let e = t.jobs.find((e) => e.scope === this.scope && Ke(e, this.request) && (e.scope === "home" || e.user_id === this.hass?.user.id));
				this._job = e ? Le(this._job, e) : null;
			}
			this._jobError = "";
		} catch {
			a() && (this._jobError = "Generation status could not be loaded. Try again.");
		}
	}
	async _load() {
		if (!this.hass) return;
		let e = ++this._epoch;
		this._loading = !0;
		try {
			let t = await Ne(this.hass, this.scope, this.request);
			if (e !== this._epoch || !this.isConnected) return;
			this._recap = t, this._error = "", this.dispatchEvent(new CustomEvent("recap-loaded", {
				detail: t,
				bubbles: !0,
				composed: !0
			}));
		} catch (t) {
			e === this._epoch && (this._error = F(t));
		} finally {
			e === this._epoch && (this._loading = !1);
		}
	}
	async _generate() {
		if (!this.hass || this._pending) return;
		this._pending = !0, this._error = "";
		let e = this._session, t = this._jobRevision;
		try {
			let n = await Pe(this.hass, this.scope, this.request);
			if (e !== this._session || !this.isConnected) return;
			(t === this._jobRevision || this._job?.job_id === n.job_id) && (this._job = Le(this._job, n)), n.state === "ready" && await this._load();
		} catch (t) {
			e === this._session && (this._error = F(t));
		} finally {
			e === this._session && (this._pending = !1);
		}
	}
	_saveMedia() {
		let e = this.hass;
		if (!e?.fetchWithAuth) return;
		if (this._saver?.hass === e) return this._saver.save;
		let t = e.fetchWithAuth.bind(e), n = async (e, { title: n, names: r }) => {
			let i = new URLSearchParams({
				scope: this.scope,
				year: String(this.request.year),
				title: n,
				names: r ? "1" : "0"
			});
			this.request.month !== void 0 && i.set("month", String(this.request.month)), this.request.start && i.set("start", this.request.start), this.request.end && i.set("end", this.request.end);
			let a = await t(`/api/ha_wrapped/media?${i.toString()}`, {
				method: "POST",
				body: e,
				headers: { "Content-Type": e.type }
			});
			if (!a.ok) throw Error(a.status === 413 ? "That file is too large to save to Media." : "This image could not be saved to Media. Try again.");
		};
		return this._saver = {
			hass: e,
			save: n
		}, n;
	}
	_openLink(e) {
		return E`<a
      class="open"
      slot=${st(e)}
      href="/wrapped"
      @click=${(e) => {
			e.preventDefault(), history.pushState(null, "", "/wrapped"), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
		}}
      >Open Wrapped</a
    >`;
	}
	_generateButton(e, t) {
		return E`<button
      slot=${st(t)}
      ?disabled=${e}
      @click=${() => {
			this._generate();
		}}
    >
      ${this._recap ? "Regenerate recap" : "Generate recap"}
    </button>`;
	}
	render() {
		let e = this._recap, t = this._pending || this._job?.state === "generating", n = e?.cards.find((e) => e.fact), r = !!e && this.mode === "story" && !this._loading;
		return E`${this._error ? E`<p class="error" role="alert">
              ${this._error}
              <button
                @click=${() => {
			this._load();
		}}
              >
                Retry
              </button>
            </p>` : k}
      ${this._loading ? E`<p role="status">Loading your recap…</p>` : e && this.mode === "story" ? E`<ha-wrapped-story
                .cards=${this._storyCards(e)}
                .language=${this.hass?.language ?? "en"}
                .suspended=${this.suspended}
                .controls=${this.controls}
                .autoplay=${this.autoplay}
                .start=${this.start}
                .saveMedia=${this._saveMedia()}
                >${ct(e) ? E`<label slot="menu">
                        <input
                          type="checkbox"
                          .checked=${!this._plain}
                          @change=${(e) => {
			this._plain = !e.target.checked;
		}}
                        />
                        AI narration
                      </label>` : k}${this.canGenerate && (e.engine ?? 0) < this.engine ? E`<p slot="menu" class="note">
                        New in this version: regenerate for the latest cards.
                      </p>` : k}${this.canGenerate ? this._generateButton(t, "menu") : k}${this.inCard ? this._openLink("menu") : k}</ha-wrapped-story
              >` : E`<section class="teaser">
                <h2>
                  ${this.scope === "home" ? "Home Wrapped" : "My Wrapped"}
                </h2>
                <p>${qe(this.request, this.hass?.language)}</p>
                ${n ? E`<p>${n.headline}</p>
                        <p class="top">
                          ${B(n, this.hass?.language)}
                          ${V(n)}
                        </p>
                        ${H(n) ? E`<p>${H(n)}</p>` : k}` : E`<p>
                        ${e ? "No insights have enough recorded data for this period." : "Choose a period and generate your recap when you are ready."}
                      </p>`}
              </section>`}
      <div class="actions">
        ${this.canGenerate && !r ? this._generateButton(t) : k}
        ${this.inCard && !r ? this._openLink() : k}
        ${this._pending && !this._job ? E`<p role="status">Starting generation…</p>` : k}
      </div>
      ${this.inCard && r && this._job?.state === "ready" ? k : E`<ha-wrapped-job-controls
              .hass=${this.hass}
              .job=${this._job}
              .canStop=${this.canGenerate}
              @refresh-job=${() => {
			this._refreshJob();
		}}
            ></ha-wrapped-job-controls>`}
      ${this._jobError ? E`<p class="error" role="alert">
              ${this._jobError}
              <button
                @click=${() => {
			this._refreshJob();
		}}
              >
                Retry generation status
              </button>
            </p>` : k}`;
	}
}, _t = Ze(class extends Qe {
	constructor() {
		super(...arguments), this.key = k;
	}
	render(e, t) {
		return this.key = e, t;
	}
	update(e, [t, n]) {
		return t !== this.key && (nt(e), this.key = t), n;
	}
}), vt = [I, o`
    :host {
      display: block;
      color: var(--wrapped-cream);
      font-family: var(
        --paper-font-body1_-_font-family,
        "Segoe UI",
        sans-serif
      );
      --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
    }
    * {
      box-sizing: border-box;
    }
    .no-cards {
      color: var(--primary-text-color, var(--wrapped-ink));
      font-size: 16px;
      line-height: 1.5;
    }
    ::selection {
      background: var(--wrapped-gold);
      color: var(--wrapped-ink);
    }
    .stage {
      position: relative;
      /* An entering slide starts offset and tilted; it must never widen the page. */
      overflow-x: clip;
      overflow-clip-margin: 6px;
    }

    /* Colour worlds. */
    .surface {
      background: var(--bg);
      color: var(--fg);
      border-radius: 28px;
      padding: clamp(24px, 5vw, 56px);
      /* One steady height for most cards, so the buttons below don't jump around. */
      min-height: clamp(460px, 64vh, 640px);
      display: flex;
      flex-direction: column;
      justify-content: center;
      position: relative;
      isolation: isolate;
      overflow: hidden;
      touch-action: pan-y;
      overflow-wrap: anywhere;
    }
    .glow {
      position: absolute;
      z-index: -1;
      width: 70%;
      aspect-ratio: 1;
      border-radius: 50%;
      filter: blur(56px);
      opacity: 0.45;
      pointer-events: none;
    }
    .glow.a {
      background: var(--glow-a);
      top: -30%;
      right: -20%;
      animation: drift-a 16s ease-in-out infinite alternate;
    }
    .glow.b {
      background: var(--glow-b);
      bottom: -35%;
      left: -25%;
      animation: drift-b 19s ease-in-out infinite alternate;
    }
    .ring {
      position: absolute;
      z-index: -1;
      width: 58%;
      aspect-ratio: 1;
      border: clamp(18px, 4vw, 40px) solid var(--ring);
      border-radius: 50%;
      right: -18%;
      bottom: -26%;
      pointer-events: none;
      animation: spin 40s linear infinite;
      border-left-color: transparent;
    }
    .surface.odd .ring {
      right: auto;
      left: -22%;
      top: -30%;
      bottom: auto;
    }
    .giant {
      position: absolute;
      z-index: -1;
      right: -0.06em;
      bottom: -0.2em;
      font-size: clamp(140px, 30vw, 300px);
      font-weight: 900;
      line-height: 1;
      letter-spacing: -0.06em;
      color: transparent;
      -webkit-text-stroke: 2px var(--ring);
      pointer-events: none;
      user-select: none;
    }

    /* Entrances: the whole card slides in, then its parts rise in turn. */
    .surface.enter {
      animation: enter-next 560ms var(--ease-out) both;
    }
    .surface.enter.back {
      animation-name: enter-back;
    }
    .surface.enter > :not(.glow, .ring, .giant) {
      animation: rise 620ms var(--ease-out) both;
    }
    .surface.enter > h2 {
      animation-delay: 90ms;
    }
    .surface.enter > :nth-child(n + 6) {
      animation-delay: 180ms;
    }
    .surface.enter > .fun,
    .surface.enter > .traits {
      animation-delay: 300ms;
    }
    .surface.enter > .metric {
      animation: pop 700ms var(--ease-out) 160ms both;
    }

    .kicker {
      font-size: 13px;
      font-weight: 800;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      margin: 0 0 14px;
      opacity: 0.85;
    }
    h2 {
      font-size: clamp(28px, 4.4vw, 54px);
      line-height: 1.08;
      font-weight: 900;
      letter-spacing: -0.02em;
      margin: 0 0 22px;
      max-width: 17ch;
      text-wrap: balance;
    }
    .surface.opening h2,
    .surface.archetype h2 {
      font-size: clamp(40px, 8vw, 88px);
      max-width: 12ch;
    }
    .metric {
      font-size: clamp(56px, 11vw, 120px);
      line-height: 1;
      font-weight: 900;
      letter-spacing: -0.04em;
      margin: 4px 0 18px;
      font-variant-numeric: tabular-nums;
    }
    .metric .unit {
      /* The unit inherits a 56px minimum metric size: .3em is at least 16.8px. */
      --slop-allow: tiny-body-text;
      font-size: 0.3em;
      font-weight: 700;
      letter-spacing: 0;
    }
    .chart-total {
      font-size: 40px;
      font-weight: 900;
      margin: 0;
      font-variant-numeric: tabular-nums;
    }
    .copy,
    .detail {
      font-size: 17px;
      line-height: 1.5;
      margin: 8px 0 0;
      max-width: 52ch;
    }
    .fun {
      font-size: clamp(18px, 2.4vw, 24px);
      line-height: 1.35;
      font-weight: 700;
      margin: 6px 0 0;
      max-width: 30ch;
      text-wrap: pretty;
    }
    .traits {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      list-style: none;
      padding: 0;
      margin: 22px 0 0;
    }
    .achievements {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      list-style: none;
      padding: 0;
      margin: 14px 0 0;
    }
    .achievements li {
      border: 2px solid currentColor;
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 13px;
      font-weight: 800;
    }
    .achievements li::before {
      content: "★ ";
    }
    .traits li {
      border: 2px solid currentColor;
      border-radius: 999px;
      padding: 6px 14px;
      font-size: 15px;
      font-weight: 800;
    }
    /* Guess the number: a slider stands in for the headline until revealed. */
    .guess {
      margin: 4px 0 18px;
      max-width: 30rem;
    }
    .guess label {
      display: block;
      font-size: 17px;
      font-weight: 700;
      margin-bottom: 10px;
    }
    .guess .guess-value {
      margin: 0;
      font-size: clamp(36px, 7vw, 64px);
      font-weight: 900;
      letter-spacing: -0.03em;
      line-height: 1.1;
      font-variant-numeric: tabular-nums;
    }
    .guess input[type="range"] {
      width: 100%;
      height: 44px;
      margin: 6px 0;
      accent-color: currentColor;
    }
    .guess .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 8px;
    }
    .guess button {
      font: inherit;
      font-weight: 800;
      min-height: 44px;
      padding: 10px 22px;
      border-radius: 999px;
      cursor: pointer;
      border: 2px solid currentColor;
      background: transparent;
      color: inherit;
    }
    .guess button.reveal {
      background: var(--fg);
      color: var(--bg);
      border-color: var(--fg);
    }
    .guess-result {
      font-size: 17px;
      font-weight: 700;
      line-height: 1.45;
      margin: 0 0 6px;
    }
    .coverage {
      margin-top: 28px;
      font-size: 13px;
      line-height: 1.5;
      max-width: 65ch;
      opacity: 0.8;
    }

    /* Story-style progress: one segment per card. */
    .position {
      display: flex;
      gap: 12px;
      align-items: center;
      margin: 0 0 12px;
      font-size: 13px;
      font-weight: 700;
      color: var(--primary-text-color, #14213d);
    }
    .position > span {
      flex: 0 0 auto;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    .segments {
      flex: 1;
      display: flex;
      gap: 4px;
    }
    .segments i {
      flex: 1;
      height: 5px;
      border-radius: 3px;
      background: var(--divider-color, #c8cad0);
      overflow: hidden;
    }
    .segments i::after {
      content: "";
      display: block;
      height: 100%;
      width: 0;
      background: var(--wrapped-knot);
    }
    .segments i.done::after {
      width: 100%;
    }
    .segments i.run::after {
      animation: fill var(--advance) linear both;
    }
    .segments.away i.run::after {
      animation-play-state: paused;
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
    }
    button:focus-visible,
    summary:focus-visible,
    input:focus-visible {
      outline: 3px solid var(--wrapped-knot);
      outline-offset: 3px;
    }
    }
    input {
      accent-color: var(--wrapped-knot);
      width: 18px;
      height: 18px;
    }

    /* Visuals. */
    .comparison {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 24px;
    }
    .comparison span {
      display: block;
      margin-bottom: 8px;
      font-size: 15px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }
    .comparison strong {
      font-size: clamp(30px, 6vw, 60px);
      font-weight: 900;
      font-variant-numeric: tabular-nums;
    }
    .ranking {
      padding: 0;
      margin: 0;
      list-style: none;
      counter-reset: rank;
    }
    .ranking li {
      counter-increment: rank;
      padding: 12px 0;
      display: flex;
      gap: 14px;
      align-items: baseline;
      border-bottom: 1px solid
        color-mix(in srgb, currentColor 30%, transparent);
      line-height: 1.4;
      font-size: 17px;
    }
    .ranking li::before {
      content: counter(rank);
      font-weight: 900;
      font-size: 22px;
      min-width: 1.4ch;
    }
    .ranking li:first-child {
      font-size: 22px;
      font-weight: 800;
    }
    .ranking li span {
      flex: 1;
    }
    .ranking strong {
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .surface.enter .ranking li {
      animation: rise 520ms var(--ease-out) both;
    }
    .surface.enter .ranking li:nth-child(2) {
      animation-delay: 220ms;
    }
    .surface.enter .ranking li:nth-child(3) {
      animation-delay: 290ms;
    }
    .surface.enter .ranking li:nth-child(4) {
      animation-delay: 360ms;
    }
    .surface.enter .ranking li:nth-child(5) {
      animation-delay: 430ms;
    }
    .summary {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 10px;
    }
    .summary-item {
      font: inherit;
      background: color-mix(in srgb, currentColor 10%, transparent);
      color: inherit;
      border: 0;
      border-radius: 16px;
      padding: 14px 16px;
      text-align: left;
      cursor: pointer;
    }
    .summary-item:hover {
      background: color-mix(in srgb, currentColor 18%, transparent);
    }
    .summary-item span {
      display: block;
      font-size: 14px;
      line-height: 1.4;
    }
    .summary-item strong {
      display: block;
      font-size: 26px;
      font-weight: 900;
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
      border-radius: 6px 6px 2px 2px;
      transform-origin: bottom;
    }
    .surface.enter .bar {
      animation: grow 720ms var(--ease-out) 200ms both;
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
      border-radius: 4px;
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
    .surface.enter .clock line {
      animation: rise 500ms var(--ease-out) both;
    }
    .archetype-mark {
      width: 72px;
      margin-bottom: 18px;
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

    @keyframes enter-next {
      from {
        opacity: 0;
        transform: translateX(10%) scale(0.94) rotate(1.5deg);
      }
    }
    @keyframes enter-back {
      from {
        opacity: 0;
        transform: translateX(-10%) scale(0.94) rotate(-1.5deg);
      }
    }
    @keyframes rise {
      from {
        opacity: 0;
        transform: translateY(18px);
      }
    }
    @keyframes pop {
      0% {
        opacity: 0;
        transform: scale(0.6);
      }
      60% {
        opacity: 1;
        transform: scale(1.06);
      }
    }
    @keyframes grow {
      from {
        transform: scaleY(0);
      }
    }
    @keyframes fill {
      to {
        width: 100%;
      }
    }
    @keyframes drift-a {
      to {
        transform: translate(-22%, 18%) scale(1.15);
      }
    }
    @keyframes drift-b {
      to {
        transform: translate(20%, -14%) scale(0.9);
      }
    }
    @keyframes spin {
      to {
        transform: rotate(360deg);
      }
    }

    /* Still mode: no entrances, drifts, spins or count-ups. */
    .still .surface,
    .still .surface *,
    .still .glow,
    .still .ring {
      animation: none !important;
      transition: none !important;
    }
    @media (prefers-reduced-motion: reduce) {
      * {
        animation: none !important;
        transition: none !important;
        scroll-behavior: auto;
      }
    }
    @media (max-width: 480px) {
      .surface {
        min-height: 420px;
        border-radius: 20px;
      }
      .summary {
        grid-template-columns: 1fr 1fr;
      }
    }
  `], yt = o`
  :host {
    display: contents;
  }
  * {
    box-sizing: border-box;
  }
  ::selection {
    background: var(--wrapped-gold);
    color: var(--wrapped-ink);
  }
    /* Playback controls: previous, play, next, and a menu for the rest. */
    .controls {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      margin-top: 14px;
      position: relative;
      color: var(--primary-text-color, #14213d);
    }
    .controls button {
      width: 48px;
      height: 48px;
      border-radius: 50%;
      border: 0;
      padding: 0;
      display: grid;
      place-items: center;
      cursor: pointer;
      color: inherit;
      /* A tint of the theme's own text colour reads in light and dark themes alike. */
      background: color-mix(in srgb, currentColor 12%, transparent);
      transition: transform 160ms var(--ease-out);
    }
    .controls button.play {
      width: 56px;
      height: 56px;
      background: var(--wrapped-knot);
      color: #fff;
    }
    .controls button:hover:not(:disabled) {
      transform: scale(1.06);
    }
    .controls button:active:not(:disabled) {
      transform: scale(0.94);
    }
    .controls svg {
      width: 26px;
      height: 26px;
    }
    .controls .more {
      position: absolute;
      right: 0;
      background: transparent;
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
    }
    button:focus-visible,
    summary:focus-visible,
    input:focus-visible {
      outline: 3px solid var(--wrapped-knot);
      outline-offset: 3px;
    }
    .menu {
      position: absolute;
      right: 0;
      bottom: calc(100% + 8px);
      z-index: 2;
      min-width: 240px;
      white-space: nowrap;
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding: 8px;
      border-radius: 16px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color, #14213d);
      box-shadow: 0 8px 24px rgb(0 0 0 / 0.18);
      animation: rise 180ms var(--ease-out) both;
    }
    .menu[hidden] {
      display: none;
    }
    .menu > button,
    ::slotted(button) {
      font: inherit;
      text-align: left;
      border: 0;
      border-radius: 10px;
      padding: 10px 12px;
      min-height: 44px;
      background: transparent;
      color: inherit;
      cursor: pointer;
    }
    .menu > button:hover {
      background: var(--secondary-background-color, #eef0f3);
    }
    .menu label,
    ::slotted(label) {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 12px;
      min-height: 44px;
      font-size: 15px;
    }
    input {
      accent-color: var(--wrapped-knot);
      width: 18px;
      height: 18px;
  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(18px);
    }
  }

  /* Still mode: the menu opens without rising. */
  :host([still]) .menu {
    animation: none !important;
    transition: none !important;
  }
  @media (prefers-reduced-motion: reduce) {
    * {
      animation: none !important;
      transition: none !important;
      scroll-behavior: auto;
    }
  }
`, U = "#14213d", W = "#fff6e9", G = "#ff6b57", K = "#ffb627", bt = "rgba(20, 33, 61, 0.17)", q = "rgba(255, 246, 233, 0.16)", xt = {
	coral: {
		background: G,
		text: U,
		glowA: K,
		glowB: "#7b2cbf",
		ring: bt
	},
	sun: {
		background: K,
		text: U,
		glowA: G,
		glowB: "#fff1c7",
		ring: bt
	},
	lagoon: {
		background: "#0b4f57",
		text: W,
		glowA: "#2ec4b6",
		glowB: "#7ae7c7",
		ring: q
	},
	grape: {
		background: "#34195f",
		text: W,
		glowA: "#9d4edd",
		glowB: G,
		ring: q
	},
	cherry: {
		background: "#a3262b",
		text: W,
		glowA: K,
		glowB: "#ff8fab",
		ring: q
	},
	sky: {
		background: "#173f73",
		text: W,
		glowA: "#4cc9f0",
		glowB: K,
		ring: q
	},
	lime: {
		background: "#c8f04a",
		text: U,
		glowA: "#2ec4b6",
		glowB: "#fffbe0",
		ring: bt
	},
	night: {
		background: U,
		text: W,
		glowA: "#2ec4b6",
		glowB: G,
		ring: q
	}
}, St = {
	opening: "coral",
	energy: "sun",
	comfort: "lagoon",
	activity: "grape",
	automation: "grape",
	media: "cherry",
	presence: "sky",
	social: "sky",
	devices: "night",
	system: "night",
	chores: "lime",
	health: "lime",
	fun: "lime",
	archetype: "sun",
	summary: "night"
}, Ct = (e) => St[e.visual === "intro" || e.visual === "outro" ? "opening" : e.visual === "archetype" ? "archetype" : e.visual === "summary_grid" ? "summary" : e.category ?? ""] ?? "night", wt = (e) => xt[Ct(e)] ?? xt.night, Tt = (e) => e.visual === "intro" ? e.period?.start.slice(0, 4) ?? "" : "", Et = (e) => e[0]?.headline === "My Wrapped" ? "Your personality" : "Your home's personality", Dt = 6e3, Ot = 900;
function kt(e) {
	let t = Math.max(e * 3, 1), n = 10 ** Math.floor(Math.log10(t)), r = ([
		1,
		2,
		2.5,
		5,
		10
	].find((e) => e * n >= t) ?? 10) * n, i = r >= 100 ? r / 100 : r / 50;
	return {
		max: r,
		step: i,
		start: Math.round(r / 2 / i) * i
	};
}
var At = (e, t, n) => new Intl.NumberFormat(t, { maximumFractionDigits: +(n < 1) }).format(e), jt = class extends P {
	constructor(...e) {
		super(...e), this.cards = [], this.language = "en", this.reducedMotion = !1, this.suspended = !1, this.controls = "playback", this.autoplay = !1, this._index = 0, this._playing = !1, this._systemReduced = !1, this._menu = !1, this._guess = "pending", this._guessed = 0, this._guessResume = !1, this._direction = 1, this._shown = -1, this._count = 0, this._held = !1, this._resume = !1, this._away = !1, this._offscreen = !1, this._sighted = 0, this._sight = () => {
			let e = document.hidden || this._offscreen;
			e !== this._away && (e || (this._sighted += 1), this._away = e);
		}, this._motionChanged = (e) => {
			this._systemReduced = e.matches;
		}, this._outside = (e) => {
			this._menu && !e.composedPath().includes(this) && (this._menu = !1);
		}, this._key = (e) => {
			let t = e.composedPath();
			if (t.some((e) => e instanceof HTMLDialogElement)) return;
			if (e.key === "Escape" && this._menu) {
				e.preventDefault(), this._closeMenu();
				return;
			}
			let n = t[0];
			n instanceof HTMLInputElement || n instanceof HTMLSelectElement || e.altKey || e.ctrlKey || e.metaKey || (e.key === "ArrowRight" && (e.preventDefault(), this._advance(1)), e.key === "ArrowLeft" && (e.preventDefault(), this._advance(-1)), e.key === " " && !(n instanceof HTMLButtonElement) && (e.preventDefault(), this._toggle()));
		};
	}
	static {
		this.properties = {
			cards: { attribute: !1 },
			language: { type: String },
			reducedMotion: { type: Boolean },
			suspended: { type: Boolean },
			controls: { type: String },
			autoplay: { type: Boolean },
			saveMedia: { attribute: !1 },
			start: { attribute: !1 },
			_index: { state: !0 },
			_playing: { state: !0 },
			_systemReduced: { state: !0 },
			_menu: { state: !0 },
			_away: { state: !0 },
			_guess: { state: !0 },
			_guessed: { state: !0 }
		};
	}
	static {
		this.styles = vt;
	}
	get _still() {
		return this.reducedMotion || this._systemReduced;
	}
	connectedCallback() {
		super.connectedCallback(), this.setAttribute("tabindex", "0"), this.setAttribute("role", "region"), this.setAttribute("aria-label", "Wrapped story"), this.addEventListener("keydown", this._key), document.addEventListener("pointerdown", this._outside), this._media = matchMedia("(prefers-reduced-motion: reduce)"), this._systemReduced = this._media.matches, this._media.addEventListener("change", this._motionChanged), document.addEventListener("visibilitychange", this._sight), typeof IntersectionObserver == "function" && (this._observer = new IntersectionObserver((e) => {
			let t = e[e.length - 1];
			t && (this._offscreen = !t.isIntersecting, this._sight());
		}), this._observer.observe(this)), this._sight();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.removeEventListener("keydown", this._key), document.removeEventListener("pointerdown", this._outside), this._media?.removeEventListener("change", this._motionChanged), document.removeEventListener("visibilitychange", this._sight), this._observer?.disconnect(), this._observer = void 0, this._offscreen = !1, clearTimeout(this._timer), clearTimeout(this._hold), cancelAnimationFrame(this._count), this._playing = !1;
	}
	willUpdate(e) {
		if (e.has("cards")) {
			this._index = this._startIndex(), this._playing = this.autoplay, this._shown = -1, this._guess = "pending", this._guessResume = !1;
			let e = this._guessCard();
			e && (this._guessed = kt(e.fact?.value ?? 0).start);
		} else e.has("autoplay") && (this._playing = this.autoplay), e.has("start") && this.start !== void 0 && this._go(this._startIndex());
	}
	_startIndex() {
		return Math.max(0, this.cards.findIndex((e) => e.id === this.start));
	}
	updated() {
		clearTimeout(this._timer), (this._still || this.suspended || this._menu) && (this._playing = !1), this._playing && this._guessing(this.cards[this._index]) && (this._playing = !1, this._guessResume = !0);
		let e = this._playing && !this._away;
		e && this._index < this.cards.length - 1 ? this._timer = setTimeout(() => {
			this._advance(1);
		}, Dt) : e && this.autoplay && this.cards.length > 1 && (this._timer = setTimeout(() => {
			this._direction = 1, this._index = 0;
		}, Dt)), this._shown !== this._index && (this._shown = this._index, this._countUp());
	}
	_countUp() {
		cancelAnimationFrame(this._count);
		let e = this.cards[this._index], t = e?.fact?.value, n = [...this.renderRoot.querySelector(".metric .value")?.childNodes ?? []].filter((e) => e instanceof Text).find((e) => e.data.trim() !== "");
		if (this._still || !n || e?.display_value !== void 0 || typeof t != "number" || !Number.isFinite(t) || Math.abs(t) < 2) return;
		let r = n.data, i = +!Number.isInteger(t), a = new Intl.NumberFormat(this.language, {
			maximumFractionDigits: i,
			minimumFractionDigits: i
		}), o = Math.abs(t) >= 1e4, s = performance.now(), c = (e) => {
			let i = Math.min(1, (e - s) / Ot);
			if (i >= 1 || !n.isConnected || this._still) {
				n.data = r;
				return;
			}
			let l = 1 - (1 - i) ** 3;
			n.data = o ? new Intl.NumberFormat(this.language, {
				notation: "compact",
				maximumFractionDigits: 1
			}).format(t * l) : a.format(t * l), this._count = requestAnimationFrame(c);
		};
		this._count = requestAnimationFrame(c);
	}
	_guessCard() {
		if (!(this.autoplay || this.controls === "none")) return this.cards.find((e) => e.visual === "big_number" && e.display_value === void 0 && typeof e.fact?.value == "number" && Number.isFinite(e.fact.value) && e.fact.value >= 2);
	}
	_guessing(e) {
		return e !== void 0 && this._guess === "pending" && this._guessCard()?.id === e.id;
	}
	_answer(e) {
		this._guess = e, this._guessResume && !this._still && (this._playing = !0), this._guessResume = !1, this.updateComplete.then(() => {
			this.focus(), this._countUp();
		});
	}
	_guessPanel(e) {
		let t = kt(e.fact?.value ?? 0), n = V(e), r = `${At(this._guessed, this.language, t.step)} ${n}`;
		return E`<div class="guess">
      <label for="guess">Guess the number first</label>
      <p class="guess-value" aria-hidden="true">${r}</p>
      <input
        id="guess"
        type="range"
        min="0"
        max=${t.max}
        step=${t.step}
        .value=${String(this._guessed)}
        aria-valuetext=${r}
        @input=${(e) => {
			this._guessed = Number(e.target.value);
		}}
        @keydown=${(e) => {
			e.key === "Enter" && (e.preventDefault(), this._answer("revealed"));
		}}
      />
      <div class="actions">
        <button
          class="reveal"
          @click=${() => {
			this._answer("revealed");
		}}
        >
          Reveal
        </button>
        <button
          class="skip"
          @click=${() => {
			this._answer("skipped");
		}}
        >
          Skip
        </button>
      </div>
    </div>`;
	}
	_guessResult(e) {
		if (this._guess !== "revealed" || this._guessCard()?.id !== e.id) return k;
		let t = e.fact?.value ?? 0, n = kt(t).step, r = Math.abs(this._guessed - t) / t, i = r <= .1 ? "Spot on!" : r <= .3 ? "So close!" : this._guessed > t ? "Too high!" : "Too low!", a = V(e);
		return E`<p class="guess-result" role="status">
      ${i} You guessed ${At(this._guessed, this.language, n)}
      ${a}. It was ${B(e, this.language)} ${a}.
    </p>`;
	}
	_go(e) {
		let t = Math.max(0, Math.min(this.cards.length - 1, e));
		t !== this._index && (this._direction = t > this._index ? 1 : -1, this._index = t, this._index === this.cards.length - 1 && !this.autoplay && (this._playing = !1));
	}
	_advance(e) {
		this._go(this._index + e);
	}
	_toggle() {
		this._still || (this._index === this.cards.length - 1 && (this._direction = -1, this._index = 0), this._playing = !this._playing);
	}
	get _controlsElement() {
		return this.renderRoot.querySelector("ha-wrapped-story-controls");
	}
	_openMenu() {
		this._menu = !0, this.updateComplete.then(() => this._controlsElement?.focusMenu());
	}
	_closeMenu() {
		this._menu = !1, this.updateComplete.then(() => {
			this._controlsElement?.focusMore();
		});
	}
	_pointerDown(e) {
		e.composedPath().some((e) => e instanceof HTMLElement && [
			"BUTTON",
			"SUMMARY",
			"INPUT"
		].includes(e.tagName)) || (this._down = {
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
	_surface(e) {
		let t = e.fact?.coverage.fraction, n = e.visual === "archetype" ? Et(this.cards) : "", r = Tt(e), i = wt(e);
		return E`<article
      style=${ft({
			"--bg": i.background,
			"--fg": i.text,
			"--glow-a": i.glowA,
			"--glow-b": i.glowB,
			"--ring": i.ring
		})}
      data-world=${Ct(e)}
      class="surface ${this._shown === -1 && this._index === 0 ? "" : "enter"} ${this._direction < 0 ? "back" : ""} ${this._index % 2 ? "odd" : ""} ${e.visual === "archetype" ? "archetype" : ""} ${e.visual === "intro" || e.visual === "outro" ? "opening" : ""}"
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
      <div class="glow a" aria-hidden="true"></div>
      <div class="glow b" aria-hidden="true"></div>
      <div class="ring" aria-hidden="true"></div>
      ${r ? E`<div class="giant" aria-hidden="true">${r}</div>` : k}
      ${n ? E`<p class="kicker">${n}</p>` : k}
      <h2>${e.headline}</h2>
      ${this._guessing(e) ? this._guessPanel(e) : ht(e, this.cards, this.language, (e) => {
			this._go(this.cards.findIndex((t) => t.id === e));
		})}
      ${this._guessResult(e)}
      ${e.fun && !e.narrated ? E`<p class="fun">${e.fun}</p>` : k}
      ${e.subline && (!e.fact || e.narrated) ? E`<p class="copy">${e.subline}</p>` : k}
      ${e.traits?.length ? E`<ul class="traits" aria-label="Also">
              ${e.traits.map((e) => E`<li>Also: ${e}</li>`)}
            </ul>` : k}
      ${e.fact ? E`<footer class="coverage">
              ${t === null ? "Historical completeness unknown." : `${String(Math.round((t ?? 0) * 100))}% of period hours recorded.`}
              ${e.fact.coverage.note}
              ${typeof e.fact.details.method == "string" ? E`<br />${e.fact.details.method}` : k}
            </footer>` : k}
    </article>`;
	}
	render() {
		let e = this.cards[this._index];
		return e ? E`<div class="stage ${this._still ? "still" : ""}">
      <div class="position">
        <div
          class="segments ${this._away ? "away" : ""}"
          role="img"
          aria-label=${`Card ${String(this._index + 1)} of ${String(this.cards.length)}`}
          style=${`--advance: ${String(Dt)}ms`}
        >
          ${this.cards.map((e, t) => _t(`${String(t)}-${String(t === this._index && this._playing)}-${String(this._sighted)}`, E`<i
                class=${t < this._index ? "done" : t === this._index ? this._playing ? "run" : "done" : ""}
              ></i>`))}
        </div>
        <span aria-live="polite"
          >${this._index + 1} / ${this.cards.length}<span class="sr-only"
            >: ${e.headline}</span
          ></span
        >
      </div>
      ${_t(this._index, this._surface(e))}
      ${this.controls === "none" ? k : this._controls(e)}
      <ha-wrapped-video
        .cards=${this.cards}
        .save=${this.saveMedia}
        .reduced=${this._still}
        language=${this.language}
      ></ha-wrapped-video>
      <ha-wrapped-share
        .cards=${this.cards}
        .save=${this.saveMedia}
        language=${this.language}
      ></ha-wrapped-share>
    </div>` : E`<p class="no-cards">
        No story cards are available for this period.
      </p>`;
	}
	_controls(e) {
		return E`<ha-wrapped-story-controls
      .index=${this._index}
      .count=${this.cards.length}
      .playing=${this._playing}
      .still=${this._still}
      .systemReduced=${this._systemReduced}
      .open=${this._menu}
      @story-step=${(e) => {
			this._advance(e.detail);
		}}
      @story-toggle=${() => {
			this._toggle();
		}}
      @story-menu=${() => {
			this._menu ? this._closeMenu() : this._openMenu();
		}}
      @story-share=${async () => {
			this._playing = !1, this._menu = !1, this._controlsElement?.focusMore(), await this.renderRoot.querySelector("ha-wrapped-share")?.open(e);
		}}
      @story-video=${async () => {
			this._playing = !1, this._menu = !1, this._controlsElement?.focusMore(), await this.renderRoot.querySelector("ha-wrapped-video")?.open();
		}}
      @story-reduced-motion=${(e) => {
			this.reducedMotion = e.detail;
		}}
      ><slot name="menu" slot="menu"></slot
    ></ha-wrapped-story-controls>`;
	}
}, J = 1080, Y = 1350, Mt = {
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
}, Nt = (e) => Array.isArray(e) ? e.flatMap((e) => typeof e == "object" && e && "label" in e && "value" in e && typeof e.label == "string" && typeof e.value == "number" && Number.isFinite(e.value) ? [{
	label: e.label,
	value: e.value
}] : []) : [];
function Pt(e, t, n, r = []) {
	let i = Nt(e.fact?.details.ranking), a = e.visual === "zone_list", o = a || !e.data && i.length > 0, s = a && i.length ? i : e.data ? Nt(e.data) : o ? i : Nt(e.fact?.details.monthly), c = {
		value: e.fact ? B(e, n) : "",
		unit: e.fact ? V(e) : "",
		context: e.visual === "comparison" && typeof e.fact?.details.minimum == "number" ? `Low ${z(e.fact.details.minimum, n)} ${V(e)} · High ${B(e, n)} ${V(e)}` : H(e),
		ranked: o,
		world: wt(e),
		kicker: e.visual === "archetype" ? Et(r) : "",
		giant: Tt(e),
		fun: e.fun && !e.narrated ? e.fun : "",
		subline: e.subline && !e.fact ? e.subline : "",
		traits: e.traits ?? []
	};
	if (t || !e.fact) return {
		...c,
		headline: e.headline,
		rows: s
	};
	let l = e.share;
	return {
		...c,
		headline: l?.headline ?? Mt[e.category ?? ""] ?? "An insight from this year",
		rows: o ? s.map((e, t) => ({
			label: l?.rows[t] ?? `${a ? "Place" : "Item"} ${String(t + 1)}`,
			value: e.value
		})) : s
	};
}
var Ft = "system-ui, -apple-system, \"Segoe UI\", Roboto, sans-serif", X = Ft, It = [
	"--ha-font-family-body",
	"--paper-font-body1_-_font-family",
	"--primary-font-family"
];
function Lt(e) {
	if (!e) return !1;
	try {
		return document.fonts.check(`16px ${e}`);
	} catch {
		return !1;
	}
}
function Rt(e) {
	let t = getComputedStyle(e), n = It.map((e) => t.getPropertyValue(e).trim()).find(Boolean) ?? "";
	return X = Lt(n) ? `${n}, ${Ft}` : Ft, X;
}
var Z = 88, zt = 904;
function Bt(e, t) {
	let n = /^#([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(e);
	if (n) {
		let [e, r, i] = n.slice(1).map((e) => parseInt(e, 16));
		return `rgba(${String(e)}, ${String(r)}, ${String(i)}, ${String(t)})`;
	}
	return e.replace(/[\d.]+\)$/, `${String(t)})`);
}
function Vt(e, t, n, r) {
	let i = t.split(/\s+/).filter(Boolean), a = [], o = "";
	for (let t of i) {
		let i = o ? `${o} ${t}` : t;
		if (e.measureText(i).width > n && o) {
			if (a.push(o), o = t, a.length === r) return a;
		} else o = i;
	}
	return o && a.length < r && a.push(o), a;
}
function Ht(e, t, n) {
	e.fillStyle = t.background, e.fillRect(0, 0, J, Y);
	for (let [n, r, i] of [[
		t.glowA,
		J * .95,
		Y * .02
	], [
		t.glowB,
		J * .02,
		Y * 1.02
	]]) {
		let t = e.createRadialGradient(r, i, 0, r, i, 760);
		t.addColorStop(0, Bt(n, .6)), t.addColorStop(1, Bt(n, 0)), e.fillStyle = t, e.fillRect(0, 0, J, Y);
	}
	e.strokeStyle = t.ring, e.lineWidth = 72, e.beginPath(), n ? e.arc(60, 120, 330, -.25 * Math.PI, 1.25 * Math.PI, !0) : e.arc(1040, 1200, 330, .75 * Math.PI, 2.25 * Math.PI), e.stroke();
}
function Ut(e, t, n, r) {
	e.fillStyle = t.text, e.globalAlpha = .85, e.font = `800 32px ${X}`, e.textAlign = "left", e.beginPath(), e.arc(99, 1272, 11, 0, Math.PI * 2), e.fill(), e.fillText(r(n), 124, 1254), e.globalAlpha = 1;
}
function Wt(e, t, n, r, i = 1) {
	e.width = J, e.height = Y;
	let a = e.getContext("2d");
	if (!a) return [];
	let o = [], s = (e) => (e && o.push(e), e), c = t.world;
	Ht(a, c, t.ranked), a.textBaseline = "top", t.giant && (a.font = `900 400px ${X}`, a.textAlign = "right", a.strokeStyle = c.ring, a.lineWidth = 4, a.strokeText(t.giant, 1100, 880), a.textAlign = "left");
	let l = !t.value && !t.rows.length, u = `900 ${l ? "112px" : "80px"} ${X}`, d = l ? 118 : 88;
	a.font = u;
	let f = Vt(a, t.headline, zt, 4), p = [[t.fun, `700 46px ${X}`], [t.subline, `500 40px ${X}`]].flatMap(([e, t]) => (a.font = t, Vt(a, e, 844, 3).map((e) => ({
		part: e,
		font: t
	})))), m = t.ranked ? t.rows.slice(0, 5) : t.rows.slice(0, 24), h = (t.kicker ? 64 : 0) + f.length * d + 36 + (t.value ? 220 : 0) + (t.context ? 64 : 0) + (m.length ? t.ranked ? m.length * 92 + 20 : 380 : 0) + p.length * 58 + (p.length ? 20 : 0) + (t.traits.length ? 100 : 0), g = Math.max(128, (1190 - h) / 2);
	a.fillStyle = c.text, t.kicker && (a.font = `800 30px ${X}`, a.globalAlpha = .85, a.fillText(s(t.kicker.toUpperCase()), Z, g), a.globalAlpha = 1, g += 64), a.font = u;
	for (let e of f) a.fillText(e, Z, g), g += d;
	if (s(t.headline), g += 36, t.value) {
		a.font = `900 200px ${X}`, a.fillText(s(t.value), 82, g);
		let e = a.measureText(t.value).width;
		a.font = `700 60px ${X}`, a.fillText(s(t.unit), Z + e + 18, g + 118), g += 220;
	}
	if (t.context && (a.font = `500 36px ${X}`, a.fillText(s(t.context), Z, g), g += 64), m.length) {
		let e = Math.max(...m.map((e) => Math.abs(e.value)), 1);
		if (t.ranked) m.forEach((e, t) => {
			let n = t === 0 ? 48 : 40;
			a.font = `900 ${String(n)}px ${X}`, a.fillText(String(t + 1), Z, g), a.font = `${t === 0 ? "800" : "500"} ${String(n)}px ${X}`;
			let i = Vt(a, s(e.label), 574, 1)[0] ?? "";
			a.fillText(i, 152, g), a.textAlign = "right", a.font = `800 ${String(n)}px ${X}`, a.fillText(s(z(e.value, r)), 992, g), a.textAlign = "left", a.globalAlpha = .3, a.fillRect(Z, g + 70, zt, 2), a.globalAlpha = 1, g += 92;
		}), g += 20;
		else {
			let t = m.length > 12 ? 6 : 12, n = (zt - t * (m.length - 1)) / m.length;
			m.forEach((r, o) => {
				let c = Math.max(4, Math.abs(r.value) / e * 320 * i), l = Z + o * (n + t);
				if (a.beginPath(), a.roundRect(l, g + 380 - 60 - c, n, c, [
					Math.min(12, n / 3),
					Math.min(12, n / 3),
					3,
					3
				]), a.fill(), m.length <= 12) {
					a.font = `500 26px ${X}`, a.textAlign = "center";
					let e = /^\d{4}-\d{2}$/.test(r.label) ? r.label.slice(-2) : r.label;
					a.fillText(s(e), l + n / 2, g + 380 - 44), a.textAlign = "left";
				}
			}), g += 380;
		}
	}
	p.length && (g += 20);
	for (let { part: e, font: t } of p) a.font = t, a.fillText(e, Z, g), g += 58;
	if (s(t.fun), s(t.subline), t.traits.length) {
		g += 24;
		let e = Z;
		a.font = `800 34px ${X}`, a.lineWidth = 4, a.strokeStyle = c.text;
		for (let n of t.traits) {
			let t = s(`Also: ${n}`), r = a.measureText(t).width + 52;
			if (e + r > 992) break;
			a.beginPath(), a.roundRect(e, g, r, 64, 32), a.stroke(), a.fillText(t, e + 26, g + 14), e += r + 16;
		}
	}
	return Ut(a, c, n, s), o;
}
function Gt(e, t, n, r) {
	e.width = J, e.height = Y;
	let i = e.getContext("2d");
	if (!i) return [];
	let a = [], o = (e) => (e && a.push(e), e), s = xt.night;
	Ht(i, s, !1), i.textBaseline = "top", i.fillStyle = s.text, i.font = `900 72px ${X}`, i.fillText(o(t), Z, 96);
	let c = n.slice(0, 14), l = Math.max(1, Math.ceil(c.length / 2)), u = Math.min(220, (960 - 16 * (l - 1)) / l);
	return c.forEach((e, t) => {
		let n = Z + t % 2 * 460, r = 220 + Math.floor(t / 2) * (u + 16);
		i.fillStyle = Bt(e.world.background, .92), i.beginPath(), i.roundRect(n, r, 444, u, 24), i.fill(), e.world.background === s.background && (i.fillStyle = "rgba(255, 255, 255, 0.08)", i.fill(), i.strokeStyle = Bt(e.world.text, .28), i.lineWidth = 2, i.stroke()), i.fillStyle = e.world.text;
		let a = Math.min(24, u * .14);
		i.font = `500 ${String(Math.min(28, u * .2))}px ${X}`, Vt(i, o(e.headline), 444 - a * 2, 2).forEach((e, t) => {
			i.fillText(e, n + a, r + a + t * Math.min(34, u * .24));
		}), i.font = `900 ${String(Math.min(52, u * .34))}px ${X}`, i.textBaseline = "bottom", i.fillText(o(`${e.value} ${e.unit}`.trim()), n + a, r + u - a), i.textBaseline = "top";
	}), Ut(i, s, r, o), a;
}
var Kt = (e) => new Promise((t, n) => {
	e.toBlob((e) => {
		e ? t(e) : n(/* @__PURE__ */ Error("The image could not be created."));
	}, "image/png");
}), qt = o`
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
`, Jt = class extends P {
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
		this.styles = qt;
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
		let n = document.createElement("canvas");
		Rt(this), this._saved = "";
		let r;
		if (this._grid) {
			let e = this._summary, t = e?.card_ids ?? [], i = this.cards.filter((e) => t.includes(e.id)).map((e) => Pt(e, this._names, this.language, this.cards));
			this._title = e?.headline ?? "My year at a glance", r = Gt(n, this._title, i, this.footer);
		} else {
			let t = Pt(e, this._names, this.language, this.cards);
			this._title = t.headline, r = Wt(n, t, this.footer, this.language);
		}
		let i;
		try {
			i = await Kt(n);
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
		return E`<dialog
      aria-labelledby="share-title"
      @close=${() => {
			this._close();
		}}
    >
      <h2 id="share-title">Share image</h2>
      ${this._url ? E`<img src=${this._url} alt=${this._alt} />` : E`<p class="note">Drawing the image…</p>`}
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
        ${this._summary ? E`<label
                ><input
                  type="checkbox"
                  .checked=${this._grid}
                  @change=${async (e) => {
			this._grid = e.target.checked, await this._draw();
		}}
                />Summary grid</label
              >` : k}
      </fieldset>
      ${this._error ? E`<p role="alert">${this._error}</p>` : k}
      ${this._saved === "saved" ? E`<p role="status" class="note">
              Saved to Media. Find it under Media → HA Wrapped.
            </p>` : k}
      <div class="actions">
        <button
          @click=${() => {
			this._close();
		}}
        >
          Close
        </button>
        ${this._canShare ? E`<button
                @click=${async () => {
			await this._share();
		}}
              >
                Share
              </button>` : k}
        ${this.save ? E`<button
                ?disabled=${!this._url || this._saved !== ""}
                @click=${async () => {
			await this._saveToMedia();
		}}
              >
                ${this._saved === "saving" ? "Saving…" : "Save to Media"}
              </button>` : k}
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
}, Yt = J, Xt = 1920, Zt = 30, Qt = 15e5, $t = .45, en = .9, tn = .3, nn = 80, rn = [
	"video/webm;codecs=vp9",
	"video/webm;codecs=vp8",
	"video/webm",
	"video/mp4;codecs=avc1",
	"video/mp4"
];
function an() {
	if (typeof MediaRecorder < "u" && typeof HTMLCanvasElement.prototype.captureStream == "function") return rn.find((e) => MediaRecorder.isTypeSupported(e));
}
var on = (e) => Math.min(1, Math.max(0, e)), sn = (e) => 1 - (1 - e) ** 3;
function cn(e, t, n) {
	if (t >= 1) return e;
	let r = new Intl.NumberFormat(n).formatToParts(12345.6), i = r.find((e) => e.type === "group")?.value ?? ",", a = r.find((e) => e.type === "decimal")?.value ?? ".", o = /\d(?:[\d\s\u00a0\u202f.,'\u2019]*\d)?/.exec(e);
	if (!o) return e;
	let s = o[0], c = s.includes(i), l = s.split(i).join("").replace(a, "."), u = Number(l);
	if (!Number.isFinite(u)) return e;
	let d = l.includes(".") ? l.split(".")[1]?.length ?? 0 : 0, f = new Intl.NumberFormat(n, {
		minimumFractionDigits: d,
		maximumFractionDigits: d,
		useGrouping: c
	}).format(u * on(t));
	return e.slice(0, o.index) + f + e.slice(o.index + s.length);
}
function ln(e, t, n, r) {
	let { footer: i, language: a, time: o, secondsPerCard: s, reduced: c } = r, l = Math.min(n.length - 1, Math.floor(o / s)), u = n[l];
	if (!u) return;
	let d = (o - l * s) / s * 3, f = on(d / $t), p = l === n.length - 1 ? 1 : on((3 - d) / tn), m = c ? 1 : sn(on(d / en));
	Wt(t, {
		...u,
		value: cn(u.value, m, a)
	}, i, a, m), e.globalAlpha = 1, e.fillStyle = u.world.background, e.fillRect(0, 0, Yt, Xt), e.globalAlpha = Math.min(c ? f : sn(f), p);
	let h = c ? 0 : (1 - sn(f)) * nn;
	e.drawImage(t, 0, (Xt - Y) / 2 + h), e.globalAlpha = 1;
}
async function un(e, t) {
	let n = an();
	if (!n || !e.length) throw Error("This browser can't record video. Try a recent Chrome, Edge or Safari.");
	let r = t.secondsPerCard ?? 3, i = document.createElement("canvas");
	i.width = Yt, i.height = Xt;
	let a = i.getContext("2d");
	if (!a) throw Error("This browser can't draw the video.");
	let o = document.createElement("canvas"), s = i.captureStream(0), [c] = s.getVideoTracks(), l = (n) => {
		ln(a, o, e, {
			...t,
			time: n,
			secondsPerCard: r
		}), c?.requestFrame();
	};
	l(0);
	let u = new MediaRecorder(s, {
		mimeType: n,
		videoBitsPerSecond: Qt
	}), d = [];
	u.ondataavailable = (e) => {
		e.data.size && d.push(e.data);
	};
	let f = new Promise((e) => {
		u.onstop = () => {
			e();
		};
	}), p = e.length * r, m = new Promise((e) => {
		u.onstart = () => {
			e();
		};
	});
	u.start(1e3), await m;
	let h = performance.now();
	try {
		await new Promise((e, n) => {
			let r = () => {
				if (t.signal?.aborted) {
					n(new DOMException("Recording cancelled", "AbortError"));
					return;
				}
				let i = Math.min(p, (performance.now() - h) / 1e3);
				l(i), t.onProgress?.(i / p), i >= p ? e() : setTimeout(r, 1e3 / Zt);
			};
			r();
		});
	} finally {
		u.stop(), await f;
		for (let e of s.getTracks()) e.stop();
	}
	let g = new Blob(d, { type: n.replace(/;.*$/, "") });
	if (!g.size) throw Error("The recording came out empty. Try again, or try another browser.");
	return g;
}
// src/video-dialog.ts
var dn = class e extends P {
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
		this.styles = [qt, o`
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
		return an() !== void 0;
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
		this._reset(), Rt(this);
		let t = this._cards.map((e) => Pt(e, this._names, this.language, this.cards)), n = document.createElement("canvas");
		this._transcript = t.map((e) => Wt(n, e, this.footer, this.language).join(" · ")).join(" / ");
		let r = new AbortController();
		this._abort = r, this._stage = "recording";
		try {
			let n = await un(t, {
				footer: this.footer,
				language: this.language,
				reduced: this.reduced,
				secondsPerCard: e.secondsPerCard,
				signal: r.signal,
				onProgress: (e) => {
					this._progress = e;
				}
			});
			if (r.signal.aborted) return;
			this._blob = n, this._url = URL.createObjectURL(n), this._stage = "done";
		} catch (e) {
			if (r.signal.aborted) return;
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
		let t = Math.round(this._cards.length * e.secondsPerCard);
		return E`<dialog
      aria-labelledby="video-title"
      @close=${() => {
			this._close();
		}}
    >
      <h2 id="video-title">Export video</h2>
      ${this._stage === "done" ? E`<video
              src=${this._url}
              controls
              playsinline
              aria-label=${this._transcript}
            ></video>` : E`<p class="note">
              A ${t}-second vertical video of the whole story (1080 ×
              1920), recorded on this device. Keep this tab open while it
              records.
            </p>`}
      ${this._stage === "recording" ? E`<label
              >Recording <progress max="1" .value=${this._progress}></progress
            ></label>` : k}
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
      ${this._error ? E`<p role="alert">${this._error}</p>` : k}
      ${this._saved === "saved" ? E`<p role="status" class="note">
              Saved to Media. Find it under Media → HA Wrapped.
            </p>` : k}
      <div class="actions">
        <button
          @click=${() => {
			this._close();
		}}
        >
          ${this._stage === "recording" ? "Cancel" : "Close"}
        </button>
        ${this._stage === "done" ? E`${this._canShare ? E`<button
                        @click=${async () => {
			await this._share();
		}}
                      >
                        Share
                      </button>` : k}
                ${this.save ? E`<button
                        ?disabled=${this._saved !== ""}
                        @click=${async () => {
			await this._saveToMedia();
		}}
                      >
                        ${this._saved === "saving" ? "Saving…" : "Save to Media"}
                      </button>` : k}
                <button
                  class="primary"
                  @click=${() => {
			this._download();
		}}
                >
                  Download video
                </button>` : E`<button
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
}, fn = (e) => E`${D`<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d=${e} fill="currentColor"/></svg>`}`, Q = {
	previous: "M15.4 5.4 14 4l-8 8 8 8 1.4-1.4L8.8 12z",
	next: "M8.6 18.6 10 20l8-8-8-8-1.4 1.4 6.6 6.6z",
	play: "M8 5v14l11-7z",
	pause: "M7 5h4v14H7zm6 0h4v14h-4z",
	more: "M6 10.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3z"
}, pn = class extends P {
	constructor(...e) {
		super(...e), this.index = 0, this.count = 0, this.playing = !1, this.still = !1, this.systemReduced = !1, this.open = !1;
	}
	static {
		this.properties = {
			index: { type: Number },
			count: { type: Number },
			playing: { type: Boolean },
			still: {
				type: Boolean,
				reflect: !0
			},
			systemReduced: { type: Boolean },
			open: { type: Boolean }
		};
	}
	static {
		this.styles = yt;
	}
	focusMore() {
		this.renderRoot.querySelector("button.more")?.focus();
	}
	async focusMenu() {
		await this.updateComplete, this.renderRoot.querySelector(".menu > button, .menu input")?.focus();
	}
	_emit(e, t) {
		this.dispatchEvent(new CustomEvent(e, { detail: t }));
	}
	render() {
		return E`<nav class="controls" aria-label="Story navigation">
      <button
        aria-label="Previous"
        title="Previous"
        @click=${() => {
			this._emit("story-step", -1);
		}}
        ?disabled=${this.index === 0}
      >
        ${fn(Q.previous)}
      </button>
      <button
        class="play"
        aria-label=${this.playing ? "Pause" : "Play story"}
        title=${this.playing ? "Pause" : "Play story"}
        @click=${() => {
			this._emit("story-toggle");
		}}
        ?disabled=${this.still}
      >
        ${fn(this.playing ? Q.pause : Q.play)}
      </button>
      <button
        aria-label="Next"
        title="Next"
        @click=${() => {
			this._emit("story-step", 1);
		}}
        ?disabled=${this.index >= this.count - 1}
      >
        ${fn(Q.next)}
      </button>
      <button
        class="more"
        aria-label="More options"
        title="More options"
        aria-expanded=${this.open ? "true" : "false"}
        @click=${() => {
			this._emit("story-menu");
		}}
      >
        ${fn(Q.more)}
      </button>
      <div
        class="menu"
        role="group"
        aria-label="More options"
        ?hidden=${!this.open}
      >
        <button
          @click=${() => {
			this._emit("story-share");
		}}
        >
          Share image
        </button>
        ${dn.supported ? E`<button
              @click=${() => {
			this._emit("story-video");
		}}
            >
              Export video
            </button>` : k}
        <label
          ><input
            type="checkbox"
            .checked=${this.still}
            ?disabled=${this.systemReduced}
            @change=${(e) => {
			this._emit("story-reduced-motion", e.target.checked);
		}}
          />Reduced motion</label
        >
        <slot name="menu"></slot>
      </div>
    </nav>`;
	}
}, mn = class extends P {
	constructor(...e) {
		super(...e), this.job = null, this.canStop = !1, this._pending = !1, this._accepted = !1, this._stale = !1, this._error = "", this._key = "", this._epoch = 0;
	}
	static {
		this.properties = {
			hass: { attribute: !1 },
			job: { attribute: !1 },
			canStop: {
				type: Boolean,
				attribute: !1
			},
			_pending: { state: !0 },
			_accepted: { state: !0 },
			_stale: { state: !0 },
			_error: { state: !0 }
		};
	}
	static {
		this.styles = [I, o`
      :host {
        display: block;
      }
      .controls {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 12px;
      }
      p {
        margin: 10px 0;
        line-height: 1.5;
        overflow-wrap: anywhere;
      }
      progress {
        accent-color: var(--wrapped-knot);
        max-width: 100%;
      }
      button {
        font: inherit;
        color: var(--primary-text-color, #14213d);
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #a1a7b2);
        border-radius: 8px;
        padding: 11px 16px;
        min-height: 44px;
        cursor: pointer;
      }
      button:hover {
        border-color: var(--primary-text-color, #14213d);
      }
      button:focus-visible {
        outline: 3px solid var(--wrapped-knot);
        outline-offset: 3px;
      }
      button:disabled {
        opacity: 0.5;
        cursor: progress;
      }
      .error {
        color: var(--error-color, #b00020);
      }
    `];
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._epoch++, this._connection = void 0;
	}
	willUpdate() {
		let e = `${this.hass?.user.id ?? ""}:${this.job?.job_id ?? ""}`;
		(e !== this._key || this._connection !== this.hass?.connection) && (this._key = e, this._connection = this.hass?.connection, this._epoch++, this._pending = !1, this._accepted = !1, this._stale = !1, this._error = "");
	}
	_refresh() {
		this.dispatchEvent(new CustomEvent("refresh-job", {
			bubbles: !0,
			composed: !0
		}));
	}
	async _stop() {
		let e = this.hass, t = this.job;
		if (!e || !t || !this.canStop || this._pending) return;
		let n = this._epoch, r = e.user.id, i = () => this.isConnected && this._epoch === n && this.hass?.user.id === r && this.hass.connection === e.connection && this.job?.job_id === t.job_id;
		this._pending = !0, this._error = "";
		try {
			let n = await Ie(e, t);
			if (!i()) return;
			this._accepted = n, this._stale = !n, this._refresh();
		} catch (e) {
			i() && (this._error = F(e));
		} finally {
			i() && (this._pending = !1);
		}
	}
	render() {
		let e = this.job;
		if (!e) return E`${k}`;
		let t = e.state === "generating", n = e.cancel_requested || this._accepted, r = this._pending ? "Saving stop request…" : t ? n ? "Stopping generation. Waiting for current work to finish." : e.can_cancel ? this._stale ? "This attempt has changed. Refresh its status." : e.resumed ? "Resumed generation after restart." : "Generating recap." : "Finishing and saving the recap. Stopping is unavailable." : e.state === "cancelled" ? "Generation stopped." : e.state === "ready" ? "Recap ready." : "Generation failed. Try generating again.", i = !!this._error && e.state === "cancelled";
		return E`<p role="status">${r}</p>
      <div class="controls">
        ${t ? E`<label
                >Generation progress
                <progress max="1" value=${e.progress}></progress>
                ${new Intl.NumberFormat(this.hass?.language ?? "en", { style: "percent" }).format(e.progress)}
              </label>` : k}
        ${this.canStop && (e.can_cancel || this._pending || n && t || i) ? E`<button
                ?disabled=${this._pending || n && !i || this._stale}
                @click=${() => {
			this._stop();
		}}
              >
                ${i ? "Retry saving stop" : "Stop generation"}
              </button>` : k}
        ${this._stale && t && e.can_cancel ? E`<button
                @click=${() => {
			this._refresh();
		}}
              >
                Refresh generation status
              </button>` : k}
      </div>
      ${this._error ? E`<p class="error" role="alert">${this._error}</p>` : k}`;
	}
}, $ = (e, t) => {
	customElements.get(e) || customElements.define(e, t);
};
$("ha-wrapped-tile", gt), $("ha-wrapped-panel", ot), $("ha-wrapped-card", Ye), $("ha-wrapped-card-editor", Xe), $("ha-wrapped-story", jt), $("ha-wrapped-story-controls", pn), $("ha-wrapped-job-controls", mn), $("ha-wrapped-share", Jt), $("ha-wrapped-video", dn), window.customCards ??= [], window.customCards.some((e) => e.type === "ha-wrapped-card") || window.customCards.push({
	type: "ha-wrapped-card",
	name: "HA Wrapped",
	description: "Your Wrapped recap, with a link to the full story.",
	preview: !1
});
