// node_modules/@lit/reactive-element/css-tag.js
var f = globalThis, re = f.ShadowRoot && (f.ShadyCSS === void 0 || f.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, ae = Symbol(), le = /* @__PURE__ */ new WeakMap(), i = class {
	constructor(e, t, n) {
		if (this._$cssResult$ = !0, n !== ae) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
		this.cssText = e, this.t = t;
	}
	get styleSheet() {
		let e = this.o, t = this.t;
		if (re && e === void 0) {
			let n = t !== void 0 && t.length === 1;
			n && (e = le.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), n && le.set(t, e));
		}
		return e;
	}
	toString() {
		return this.cssText;
	}
}, a = (e) => new i(typeof e == "string" ? e : e + "", void 0, ae), o = (e, ...t) => new i(e.length === 1 ? e[0] : t.reduce((t, n, r) => t + ((e) => {
	if (!0 === e._$cssResult$) return e.cssText;
	if (typeof e == "number") return e;
	throw Error("Value passed to 'css' function must be a 'css' function result: " + e + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
})(n) + e[r + 1], e[0]), e, ae), s = (e, t) => {
	if (re) e.adoptedStyleSheets = t.map((e) => e instanceof CSSStyleSheet ? e : e.styleSheet);
	else for (let n of t) {
		let t = document.createElement("style"), r = f.litNonce;
		r !== void 0 && t.setAttribute("nonce", r), t.textContent = n.cssText, e.appendChild(t);
	}
}, c = re ? (e) => e : (e) => e instanceof CSSStyleSheet ? ((e) => {
	let t = "";
	for (let n of e.cssRules) t += n.cssText;
	return a(t);
})(e) : e, 
// node_modules/@lit/reactive-element/reactive-element.js
{ is: l, defineProperty: u, getOwnPropertyDescriptor: d, getOwnPropertyNames: ee, getOwnPropertySymbols: te, getPrototypeOf: ne } = Object, e = globalThis, t = e.trustedTypes, ie = t ? t.emptyScript : "", n = e.reactiveElementPolyfillSupport, p = (e, t) => e, oe = {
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
}, se = (e, t) => !l(e, t), ce = {
	attribute: !0,
	type: String,
	converter: oe,
	reflect: !1,
	useDefault: !1,
	hasChanged: se
};
Symbol.metadata ??= Symbol("metadata"), e.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
var m = class extends HTMLElement {
	static addInitializer(e) {
		this._$Ei(), (this.l ??= []).push(e);
	}
	static get observedAttributes() {
		return this.finalize(), this._$Eh && [...this._$Eh.keys()];
	}
	static createProperty(e, t = ce) {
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
		return this.elementProperties.get(e) ?? ce;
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
			let i = (n.converter?.toAttribute === void 0 ? oe : n.converter).toAttribute(t, n.type);
			this._$Em = e, i == null ? this.removeAttribute(r) : this.setAttribute(r, i), this._$Em = null;
		}
	}
	_$AK(e, t) {
		let n = this.constructor, r = n._$Eh.get(e);
		if (r !== void 0 && this._$Em !== r) {
			let e = n.getPropertyOptions(r), i = typeof e.converter == "function" ? { fromAttribute: e.converter } : e.converter?.fromAttribute === void 0 ? oe : e.converter;
			this._$Em = r;
			let a = i.fromAttribute(t, e.type);
			this[r] = a ?? this._$Ej?.get(r) ?? a, this._$Em = null;
		}
	}
	requestUpdate(e, t, n, r = !1, i) {
		if (e !== void 0) {
			let a = this.constructor;
			if (!1 === r && (i = this[e]), n ??= a.getPropertyOptions(e), !((n.hasChanged ?? se)(i, t) || n.useDefault && n.reflect && i === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, n)))) return;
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
			(e = this.shouldUpdate(t)) ? (this.willUpdate(t), this._$EO?.forEach((e) => e.hostUpdate?.()), this.update(t)) : this._$EM();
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
m.elementStyles = [], m.shadowRootOptions = { mode: "open" }, m[p("elementProperties")] = /* @__PURE__ */ new Map(), m[p("finalized")] = /* @__PURE__ */ new Map(), n?.({ ReactiveElement: m }), (e.reactiveElementVersions ??= []).push("2.1.2");
// node_modules/lit-html/lit-html.js
var r = globalThis, ue = (e) => e, h = r.trustedTypes, de = h ? h.createPolicy("lit-html", { createHTML: (e) => e }) : void 0, g = "$lit$", _ = `lit$${Math.random().toFixed(9).slice(2)}$`, et = "?" + _, tt = `<${et}>`, v = document, y = () => v.createComment(""), b = (e) => e === null || typeof e != "object" && typeof e != "function", nt = Array.isArray, rt = (e) => nt(e) || typeof e?.[Symbol.iterator] == "function", it = "[ 	\n\f\r]", x = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, at = /-->/g, ot = />/g, S = RegExp(`>|${it}(?:([^\\s"'>=/]+)(${it}*=${it}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), st = /'/g, ct = /"/g, lt = /^(?:script|style|textarea|title)$/i, ut = (e) => (t, ...n) => ({
	_$litType$: e,
	strings: t,
	values: n
}), C = ut(1), w = ut(2), T = Symbol.for("lit-noChange"), E = Symbol.for("lit-nothing"), dt = /* @__PURE__ */ new WeakMap(), D = v.createTreeWalker(v, 129);
function en(e, t) {
	if (!nt(e) || !e.hasOwnProperty("raw")) throw Error("invalid template strings array");
	return de === void 0 ? t : de.createHTML(t);
}
var tn = (e, t) => {
	let n = e.length - 1, r = [], i, a = t === 2 ? "<svg>" : t === 3 ? "<math>" : "", o = x;
	for (let t = 0; t < n; t++) {
		let n = e[t], s, c, l = -1, u = 0;
		for (; u < n.length && (o.lastIndex = u, (c = o.exec(n)) !== null);) u = o.lastIndex, o === x ? c[1] === "!--" ? o = at : c[1] === void 0 ? c[2] === void 0 ? c[3] !== void 0 && (o = S) : (lt.test(c[2]) && (i = RegExp("</" + c[2], "g")), o = S) : o = ot : o === S ? c[0] === ">" ? (o = i ?? x, l = -1) : c[1] === void 0 ? l = -2 : (l = o.lastIndex - c[2].length, s = c[1], o = c[3] === void 0 ? S : c[3] === "\"" ? ct : st) : o === ct || o === st ? o = S : o === at || o === ot ? o = x : (o = S, i = void 0);
		let d = o === S && e[t + 1].startsWith("/>") ? " " : "";
		a += o === x ? n + tt : l >= 0 ? (r.push(s), n.slice(0, l) + g + n.slice(l) + _ + d) : n + _ + (l === -2 ? t : d);
	}
	return [en(e, a + (e[n] || "<?>") + (t === 2 ? "</svg>" : t === 3 ? "</math>" : "")), r];
}, O = class e {
	constructor({ strings: t, _$litType$: n }, r) {
		let i;
		this.parts = [];
		let a = 0, o = 0, s = t.length - 1, c = this.parts, [l, u] = tn(t, n);
		if (this.el = e.createElement(l, r), D.currentNode = this.el.content, n === 2 || n === 3) {
			let e = this.el.content.firstChild;
			e.replaceWith(...e.childNodes);
		}
		for (; (i = D.nextNode()) !== null && c.length < s;) {
			if (i.nodeType === 1) {
				if (i.hasAttributes()) for (let e of i.getAttributeNames()) if (e.endsWith(g)) {
					let t = u[o++], n = i.getAttribute(e).split(_), r = /([.?@])?(.*)/.exec(t);
					c.push({
						type: 1,
						index: a,
						name: r[2],
						strings: n,
						ctor: r[1] === "." ? rn : r[1] === "?" ? an : r[1] === "@" ? on : j
					}), i.removeAttribute(e);
				} else e.startsWith(_) && (c.push({
					type: 6,
					index: a
				}), i.removeAttribute(e));
				if (lt.test(i.tagName)) {
					let e = i.textContent.split(_), t = e.length - 1;
					if (t > 0) {
						i.textContent = h ? h.emptyScript : "";
						for (let n = 0; n < t; n++) i.append(e[n], y()), D.nextNode(), c.push({
							type: 2,
							index: ++a
						});
						i.append(e[t], y());
					}
				}
			} else if (i.nodeType === 8) {
				if (i.data === et) c.push({
					type: 2,
					index: a
				});
				else {
					let e = -1;
					for (; (e = i.data.indexOf(_, e + 1)) !== -1;) c.push({
						type: 7,
						index: a
					}), e += _.length - 1;
				}
			}
			a++;
		}
	}
	static createElement(e, t) {
		let n = v.createElement("template");
		return n.innerHTML = e, n;
	}
};
function k(e, t, n = e, r) {
	if (t === T) return t;
	let i = r === void 0 ? n._$Cl : n._$Co?.[r], a = b(t) ? void 0 : t._$litDirective$;
	return i?.constructor !== a && (i?._$AO?.(!1), a === void 0 ? i = void 0 : (i = new a(e))._$AT(e, n, r), r === void 0 ? n._$Cl = i : (n._$Co ??= [])[r] = i), i !== void 0 && (t = k(e, i._$AS(e, t.values), i, r)), t;
}
var nn = class {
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
		let { el: { content: t }, parts: n } = this._$AD, r = (e?.creationScope ?? v).importNode(t, !0);
		D.currentNode = r;
		let i = D.nextNode(), a = 0, o = 0, s = n[0];
		for (; s !== void 0;) {
			if (a === s.index) {
				let t;
				s.type === 2 ? t = new A(i, i.nextSibling, this, e) : s.type === 1 ? t = new s.ctor(i, s.name, s.strings, this, e) : s.type === 6 && (t = new sn(i, this, e)), this._$AV.push(t), s = n[++o];
			}
			a !== s?.index && (i = D.nextNode(), a++);
		}
		return D.currentNode = v, r;
	}
	p(e) {
		let t = 0;
		for (let n of this._$AV) n !== void 0 && (n.strings === void 0 ? n._$AI(e[t]) : (n._$AI(e, n, t), t += n.strings.length - 2)), t++;
	}
}, A = class e {
	get _$AU() {
		return this._$AM?._$AU ?? this._$Cv;
	}
	constructor(e, t, n, r) {
		this.type = 2, this._$AH = E, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = n, this.options = r, this._$Cv = r?.isConnected ?? !0;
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
		e = k(this, e, t), b(e) ? e === E || e == null || e === "" ? (this._$AH !== E && this._$AR(), this._$AH = E) : e !== this._$AH && e !== T && this._(e) : e._$litType$ === void 0 ? e.nodeType === void 0 ? rt(e) ? this.k(e) : this._(e) : this.T(e) : this.$(e);
	}
	O(e) {
		return this._$AA.parentNode.insertBefore(e, this._$AB);
	}
	T(e) {
		this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
	}
	_(e) {
		this._$AH !== E && b(this._$AH) ? this._$AA.nextSibling.data = e : this.T(v.createTextNode(e)), this._$AH = e;
	}
	$(e) {
		let { values: t, _$litType$: n } = e, r = typeof n == "number" ? this._$AC(e) : (n.el === void 0 && (n.el = O.createElement(en(n.h, n.h[0]), this.options)), n);
		if (this._$AH?._$AD === r) this._$AH.p(t);
		else {
			let e = new nn(r, this), n = e.u(this.options);
			e.p(t), this.T(n), this._$AH = e;
		}
	}
	_$AC(e) {
		let t = dt.get(e.strings);
		return t === void 0 && dt.set(e.strings, t = new O(e)), t;
	}
	k(t) {
		nt(this._$AH) || (this._$AH = [], this._$AR());
		let n = this._$AH, r, i = 0;
		for (let a of t) i === n.length ? n.push(r = new e(this.O(y()), this.O(y()), this, this.options)) : r = n[i], r._$AI(a), i++;
		i < n.length && (this._$AR(r && r._$AB.nextSibling, i), n.length = i);
	}
	_$AR(e = this._$AA.nextSibling, t) {
		for (this._$AP?.(!1, !0, t); e !== this._$AB;) {
			let t = ue(e).nextSibling;
			ue(e).remove(), e = t;
		}
	}
	setConnected(e) {
		this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
	}
}, j = class {
	get tagName() {
		return this.element.tagName;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	constructor(e, t, n, r, i) {
		this.type = 1, this._$AH = E, this._$AN = void 0, this.element = e, this.name = t, this._$AM = r, this.options = i, n.length > 2 || n[0] !== "" || n[1] !== "" ? (this._$AH = Array(n.length - 1).fill(/* @__PURE__ */ new String()), this.strings = n) : this._$AH = E;
	}
	_$AI(e, t = this, n, r) {
		let i = this.strings, a = !1;
		if (i === void 0) e = k(this, e, t, 0), (a = !b(e) || e !== this._$AH && e !== T) && (this._$AH = e);
		else {
			let r = e, o, s;
			for (e = i[0], o = 0; o < i.length - 1; o++) (s = k(this, r[n + o], t, o)) === T && (s = this._$AH[o]), a ||= !b(s) || s !== this._$AH[o], s === E ? e = E : e !== E && (e += (s ?? "") + i[o + 1]), this._$AH[o] = s;
		}
		a && !r && this.j(e);
	}
	j(e) {
		e === E ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
	}
}, rn = class extends j {
	constructor() {
		super(...arguments), this.type = 3;
	}
	j(e) {
		this.element[this.name] = e === E ? void 0 : e;
	}
}, an = class extends j {
	constructor() {
		super(...arguments), this.type = 4;
	}
	j(e) {
		this.element.toggleAttribute(this.name, !!e && e !== E);
	}
}, on = class extends j {
	constructor(e, t, n, r, i) {
		super(e, t, n, r, i), this.type = 5;
	}
	_$AI(e, t = this) {
		if ((e = k(this, e, t, 0) ?? E) === T) return;
		let n = this._$AH, r = e === E && n !== E || e.capture !== n.capture || e.once !== n.once || e.passive !== n.passive, i = e !== E && (n === E || r);
		r && this.element.removeEventListener(this.name, this, n), i && this.element.addEventListener(this.name, this, e), this._$AH = e;
	}
	handleEvent(e) {
		typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
	}
}, sn = class {
	constructor(e, t, n) {
		this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = n;
	}
	get _$AU() {
		return this._$AM._$AU;
	}
	_$AI(e) {
		k(this, e);
	}
}, cn = {
	M: g,
	P: _,
	A: et,
	C: 1,
	L: tn,
	R: nn,
	D: rt,
	V: k,
	I: A,
	H: j,
	N: an,
	U: on,
	B: rn,
	F: sn
};
(0, r.litHtmlPolyfillSupport)?.(O, A), (r.litHtmlVersions ??= []).push("3.3.3");
var ln = (e, t, n) => {
	let r = n?.renderBefore ?? t, i = r._$litPart$;
	if (i === void 0) {
		let e = n?.renderBefore ?? null;
		r._$litPart$ = i = new A(t.insertBefore(y(), e), e, void 0, n ?? {});
	}
	return i._$AI(e), i;
}, 
// node_modules/lit-element/lit-element.js
M = globalThis, N = class extends m {
	constructor() {
		super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
	}
	createRenderRoot() {
		let e = super.createRenderRoot();
		return this.renderOptions.renderBefore ??= e.firstChild, e;
	}
	update(e) {
		let t = this.render();
		this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = ln(t, this.renderRoot, this.renderOptions);
	}
	connectedCallback() {
		super.connectedCallback(), this._$Do?.setConnected(!0);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._$Do?.setConnected(!1);
	}
	render() {
		return T;
	}
};
N._$litElement$ = !0, N.finalized = !0, M.litElementHydrateSupport?.({ LitElement: N }), (0, M.litElementPolyfillSupport)?.({ LitElement: N }), (M.litElementVersions ??= []).push("4.2.2");
// src/api.ts
var un = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/info" }), dn = async (e, t, n) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/recap/get",
	scope: t,
	...n
})).recap, er = async (e, t, n) => (await e.connection.sendMessagePromise({
	type: "ha_wrapped/generate",
	scope: t,
	...n
})).job, tr = (e, t, n = () => void 0) => e.connection.subscribeMessage((e) => {
	e.privacy_changed && n(), e.job && t(e.job);
}, { type: "ha_wrapped/subscribe" }, { resubscribe: !1 }), nr = async (e, t) => (await e.connection.sendMessagePromise({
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
})).cancel_requested, rr = (e, t) => e?.job_id === t.job_id && (e.finished !== null || e.progress > t.progress || e.cancel_requested && !t.cancel_requested || !e.can_cancel && t.can_cancel) ? e : t, ir = (e, t) => e.connection.sendMessagePromise({
	type: "ha_wrapped/privacy/set",
	opted_out: t
}), P = (e) => typeof e == "object" && e && "message" in e ? String(e.message) : "Wrapped could not load. Check the connection and try again.", ar = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/sources/get" }), or = (e, t) => e.connection.sendMessagePromise({
	type: "ha_wrapped/sources/set",
	...t
}), sr = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/status" }), cr = (e) => e.connection.sendMessagePromise({ type: "ha_wrapped/notifications/get" }), lr = (e, t) => e.connection.sendMessagePromise({
	type: "ha_wrapped/notifications/set",
	targets: t
}), ur = (e) => new URLSearchParams(e.replace(/^#/, "")).get("card") ?? void 0, dr = (e, t) => {
	let n = new URLSearchParams({
		scope: e,
		year: String(t.year)
	});
	return t.month !== void 0 && n.set("month", String(t.month)), t.start && n.set("start", t.start), t.end && n.set("end", t.end), n;
}, ei = (e, t) => {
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
}, ti = (e, t) => e.year === t.year && e.month === t.month && e.start === t.start && e.end === t.end, F = (e, t = "en") => {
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
}, ni = (e, t, { language: n = "en", automatic: r = !1, canGenerate: i = !1 } = {}) => {
	let a = e.cards.find((e) => e.period)?.period?.end;
	if (!a || Date.parse(e.generated) >= Date.parse(a)) return "";
	let o = new Date(e.generated).toLocaleDateString(n, { dateStyle: "long" }), s = F(t, n);
	if (Date.parse(a) <= Date.now()) return `Made on ${o}, before ${s} was over.${i ? " Regenerate for the full story." : ""}`;
	let c = !t.month && !t.start;
	return `The story so far, made on ${o}.${r && c ? ` The final ${s} recap is made automatically once the year is over.` : ""}`;
}, ri = (e, t, n) => e.connection.sendMessagePromise({
	type: "ha_wrapped/narration/preview",
	scope: t,
	...n
}), 
// src/live.ts
ii = [
	1,
	2,
	4,
	8,
	15,
	30,
	30,
	30,
	30,
	30
].map((e) => e * 1e3), ai = 3, oi = (e) => typeof e == "object" && e && "code" in e ? e.code : e;
function I(e, t) {
	let { connection: n } = e, r = 0, i = 0, a = !1, o, s, c = (e) => {
		e().catch(() => void 0);
	}, l = () => {
		let n = r;
		tr(e, (e) => {
			n === r && t.job(e);
		}, () => {
			n === r && t.privacy();
		}).then((e) => {
			n === r ? (s = e, i = 0, a && t.live(), a = !1) : c(e);
		}, (e) => {
			if (n !== r) return;
			a = !0;
			let s = oi(e);
			if (s === ai) return;
			let c = s === "not_loaded" || s === "unknown_command" ? ii[i++] : void 0;
			c === void 0 ? t.failed(e) : o = setTimeout(l, c);
		});
	}, u = () => {
		r++, clearTimeout(o), s = void 0, i = 0, a = !0, l();
	};
	return n.addEventListener("ready", u), l(), () => {
		r++, clearTimeout(o), n.removeEventListener("ready", u), s && c(s), s = void 0;
	};
}
// src/styles.ts
var L = o`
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
  @media (forced-colors: active) {
    button {
      border: 1px solid ButtonText;
    }
    button:focus-visible {
      outline-color: Highlight;
    }
  }
`;
// src/card.ts
var si = class extends N {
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
		this.styles = [L, o`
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
      @media (forced-colors: active) {
        button:focus-visible {
          outline-color: Highlight;
        }
      }
    `];
	}
	connectedCallback() {
		super.connectedCallback(), this._connection || this.requestUpdate();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._stopJobs?.(), this._stopJobs = void 0, this._owner = "", this._connection = void 0;
	}
	static getStubConfig() {
		return {
			type: "custom:ha-wrapped-card",
			scope: "me",
			mode: "teaser"
		};
	}
	static async getConfigElement() {
		let { WrappedCardEditor: e } = await import("./card-editor-Be6b7aa1.js");
		return customElements.get("ha-wrapped-card-editor") || customElements.define("ha-wrapped-card-editor", e), document.createElement("ha-wrapped-card-editor");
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
		!e || this._owner === e.user.id && this._connection === e.connection || (this._owner = e.user.id, this._connection = e.connection, this._info = null, this._error = "", this._stopJobs?.(), this._stopJobs = I(e, {
			job: () => void 0,
			privacy: () => {
				this._info = null, this._refreshInfo(e);
			},
			live: () => {
				this._refreshInfo(e);
			},
			failed: (e) => {
				this._error = P(e);
			}
		}), this._refreshInfo(e));
	}
	async _refreshInfo(e) {
		await un(e).then((t) => {
			this.hass?.user.id === e.user.id && this.hass.connection === e.connection && this.isConnected && (this._info = t, this._error = "");
		}).catch((t) => {
			this.hass?.user.id === e.user.id && this.hass.connection === e.connection && (this._error = P(t));
		});
	}
	render() {
		let e = this._info;
		if (this._error && !e) return C`<ha-card
        ><p class="error" role="alert">
          ${this._error}
          <button
            @click=${() => {
			this._connection = void 0, this._error = "", this.requestUpdate();
		}}
          >
            Retry
          </button>
        </p></ha-card
      >`;
		if (!this.hass || !e) return C`<ha-card
        ><p class="body" role="status">Loading Wrapped…</p></ha-card
      >`;
		let t = this._config.scope === "home" ? "home" : "user";
		return (t === "home" ? e.can_view_home : e.has_user_wrapped) ? C`<ha-card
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
          .automatic=${e.auto_generate ?? !1}
        ></ha-wrapped-tile></div
    ></ha-card>` : C`${E}`;
	}
}, 
// node_modules/lit-html/directive.js
R = {
	ATTRIBUTE: 1,
	CHILD: 2,
	PROPERTY: 3,
	BOOLEAN_ATTRIBUTE: 4,
	EVENT: 5,
	ELEMENT: 6
}, ci = (e) => (...t) => ({
	_$litDirective$: e,
	values: t
}), li = class {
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
}, 
// node_modules/lit-html/directive-helpers.js
{ I: ui } = cn, di = {}, ea = (e, t = di) => e._$AH = t, 
// node_modules/lit-html/directives/live.js
z = ci(class extends li {
	constructor(e) {
		if (super(e), e.type !== R.PROPERTY && e.type !== R.ATTRIBUTE && e.type !== R.BOOLEAN_ATTRIBUTE) throw Error("The `live` directive is not allowed on child or event bindings");
		if (e.strings !== void 0) throw Error("`live` bindings can only contain a single expression");
	}
	render(e) {
		return e;
	}
	update(e, [t]) {
		if (t === T || t === E) return t;
		let n = e.element, r = e.name;
		if (e.type === R.PROPERTY) {
			if (t === n[r]) return T;
		} else if (e.type === R.BOOLEAN_ATTRIBUTE) {
			if (!!t === n.hasAttribute(r)) return T;
		} else if (e.type === R.ATTRIBUTE && n.getAttribute(r) === t + "") return T;
		return ea(e), t;
	}
}), 
// src/sources.ts
ta = class extends N {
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
			let n = await ar(e);
			t === this._epoch && this.isConnected && (this._data = n);
		} catch (e) {
			t === this._epoch && (this._error = P(e));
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
			let r = await or(t, e);
			if (n !== this._epoch || !this.isConnected) return;
			this._data = {
				...this._data,
				sources: r
			}, this._note = "Your sources were saved. Regenerate your recap to use them.";
		} catch (t) {
			if (n !== this._epoch) return;
			this._error = P(t), this._retry = e;
		} finally {
			n === this._epoch && (this._saving = !1, this._wanted = null);
		}
	}
	_list(e, t) {
		let n = e === "calendar" ? "calendars" : "todos", r = this._data?.candidates.filter((t) => t.domain === e) ?? [];
		return C`<fieldset ?disabled=${this._saving}>
      <legend>
        ${e === "calendar" ? "Your calendars" : "Your to-do lists"}
      </legend>
      ${r.length ? r.map((e) => C`<label
                  ><input
                    type="checkbox"
                    .checked=${z(t[n].includes(e.entity_id))}
                    @change=${(r) => {
			let i = r.target.checked;
			this._save({
				...t,
				[n]: i ? [...t[n], e.entity_id] : t[n].filter((t) => t !== e.entity_id)
			});
		}}
                  />${e.name}</label
                >`) : C`<p>
              No readable ${e === "calendar" ? "calendars" : "to-do lists"}
              are available.
            </p>`}
    </fieldset>`;
	}
	render() {
		let e = this._wanted ?? this._data?.sources;
		return C`<h3>Sources for My Wrapped</h3>
      ${!this.enabled || this._data?.enabled === !1 ? C`<p>
              Your personal sources are off while your data is excluded from
              Wrapped.
            </p>` : this._loading ? C`<p role="status">Loading your sources…</p>` : e ? C`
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
                      .checked=${z(e.share_manual_actions)}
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
                ` : E}
      <p role="status">${this._saving ? "Saving your sources…" : this._note}</p>
      ${this._error ? C`<p class="error" role="alert">${this._error}</p>
              <button
                ?disabled=${this._saving}
                @click=${() => {
			this._retry ? this._save(this._retry) : this._load();
		}}
              >
                ${this._retry ? "Retry saving sources" : "Retry loading sources"}
              </button>` : E}`;
	}
};
customElements.define("ha-wrapped-sources", ta);
// src/notifications.ts
var na = class extends N {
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
		this.styles = [ta.styles, o`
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
			let n = await cr(e);
			t === this._epoch && this.isConnected && (this._data = n);
		} catch (e) {
			t === this._epoch && (this._error = P(e));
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
			let r = await lr(t, e);
			if (n !== this._epoch || !this.isConnected) return;
			this._data = {
				...this._data,
				targets: r.targets
			}, this._note = r.targets.length ? "Ready notifications are on for your selected devices." : "Ready notifications are off.";
		} catch (t) {
			if (n !== this._epoch) return;
			this._error = P(t), this._retry = e;
		} finally {
			n === this._epoch && (this._saving = !1, this._wanted = null);
		}
	}
	render() {
		let e = this._wanted ?? this._data?.targets ?? [];
		return C`<h3>Ready notifications</h3>
      ${!this.enabled || this._data?.enabled === !1 ? C`<p>
              Notifications are off while your data is excluded from Wrapped.
            </p>` : this._loading ? C`<p role="status">Loading your notification settings…</p>` : this._data ? C`
                  <p>
                    Choose your Companion app devices. Notifications contain a
                    link to Wrapped, with no recap details. Leave all devices
                    unchecked to keep notifications off.
                  </p>
                  ${this._data.candidates.length ? C`<fieldset aria-busy=${this._saving}>
                          <legend>Notify these devices</legend>
                          ${this._data.candidates.map((t) => C`<label
                                ><input
                                  type="checkbox"
                                  aria-disabled=${this._saving}
                                  @click=${(e) => {
			this._saving && e.preventDefault();
		}}
                                  .checked=${z(e.includes(t.id))}
                                  @change=${(n) => {
			let r = n.target.checked;
			this._save(r ? [...e, t.id] : e.filter((e) => e !== t.id));
		}}
                                />${t.name}</label
                              >`)}
                        </fieldset>` : C`<p>
                          No registered Companion app devices are available for
                          your account. Register your phone in the Companion app
                          to enable notifications.
                        </p>`}
                ` : E}
      <p role="status">
        ${this._saving ? "Saving your notification settings…" : this._note}
      </p>
      ${this._error ? C`<p class="error" role="alert">${this._error}</p>
              <button
                ?disabled=${this._saving}
                @click=${() => {
			this._retry === null ? this._load() : this._save(this._retry);
		}}
              >
                ${this._retry === null ? "Retry loading notifications" : "Retry saving notifications"}
              </button>` : E}`;
	}
};
customElements.get("ha-wrapped-notifications") || customElements.define("ha-wrapped-notifications", na);
// src/panel.ts
var ra = {
	ok: "AI copy accepted for every card",
	partial: "AI copy accepted for some cards",
	fallback: "every AI card failed the checks, so the plain copy is shown",
	timeout: "the AI Task entity timed out, so the plain copy is shown",
	error: "the AI Task entity returned an error, so the plain copy is shown",
	unavailable: "the AI Task entity was unavailable, so the plain copy is shown"
}, ia = () => window.location.pathname.split("/")[1] ?? "", aa = class extends N {
	constructor(...e) {
		super(...e), this.narrow = !1, this._info = null, this._error = "", this._scope = "home", this._year = (/* @__PURE__ */ new Date()).getFullYear(), this._kind = "year", this._month = 1, this._start = "2025-01-01", this._end = "2025-12-31", this._view = "story", this._recap = null, this._status = null, this._preview = null, this._savingPrivacy = !1, this._privacyNote = "", this._retryPrivacy = !1, this._privacyError = "", this._card = ur(window.location.hash), this._hashChanged = () => {
			this._card = ur(window.location.hash);
		}, this._path = "", this._search = "", this._navigated = (e) => {
			if (ia() !== this._path) return;
			this._hashChanged();
			let { search: t } = window.location, n = this._info;
			(t !== this._search || e.type !== "popstate" && n && ei(t, n)) && (this._search = t, n && this._select(n));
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
		this.styles = [L, o`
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
      @media (forced-colors: active) {
        button:focus-visible,
        input:focus-visible,
        select:focus-visible,
        summary:focus-visible {
          outline-color: Highlight;
        }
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
		super.connectedCallback(), this._hashChanged(), this._path = ia(), this._search = window.location.search, window.addEventListener("hashchange", this._hashChanged), window.addEventListener("location-changed", this._navigated), window.addEventListener("popstate", this._navigated), this._connection || this.requestUpdate();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), window.removeEventListener("hashchange", this._hashChanged), window.removeEventListener("location-changed", this._navigated), window.removeEventListener("popstate", this._navigated), this._stopJobs?.(), this._stopJobs = void 0, this._connection = void 0, this._statusEpoch++;
	}
	willUpdate() {
		let e = this.hass;
		if (!e || this._owner === e.user.id && this._connection === e.connection) return;
		this._owner = e.user.id, this._statusEpoch++, this._connection = e.connection, this._info = null, this._recap = null, this._status = null, this._savingPrivacy = !1, this._privacyNote = "", this._retryPrivacy = !1, this._requestedOptOut = !1, this._privacyError = "", this._error = "";
		let t = e.user.id, n = () => this.isConnected && this.hass?.connection === e.connection && this.hass.user.id === t;
		this._loadInfo(e), this._stopJobs?.(), this._stopJobs = I(e, {
			job: () => {
				n() && this._view === "status" && this._info?.is_admin && this._refreshStatus();
			},
			privacy: () => {
				n() && this._refreshPrivacy();
			},
			live: () => {
				n() && (this._error = "", this._loadInfo(e));
			},
			failed: (e) => {
				n() && (this._error = P(e));
			}
		});
	}
	async _loadInfo(e) {
		let t = () => this.isConnected && this.hass?.connection === e.connection && this.hass.user.id === e.user.id;
		try {
			let n = await un(e);
			if (!t()) return;
			let r = !this._info;
			this._info = n, r && this._select(n), n.is_admin && (r || this._view === "status") && this._refreshStatus();
		} catch (e) {
			t() && (this._error = P(e));
		}
	}
	_select(e) {
		let t = JSON.stringify([this._scope, this._period()]);
		this._kind = "year", this._year = e.default_year, this._scope = e.can_view_home ? "home" : "user", this._start = `${String(e.default_year)}-01-01`, this._end = `${String(e.default_year)}-12-31`;
		let n = ei(window.location.search, e);
		if (n) {
			if (this._scope = n.scope, this._year = n.request.year, n.request.month !== void 0) this._kind = "month", this._month = n.request.month;
			else if (n.request.start && n.request.end) {
				this._kind = "custom", this._start = n.request.start;
				let e = /* @__PURE__ */ new Date(`${n.request.end}T00:00:00Z`);
				e.setUTCDate(e.getUTCDate() - 1), this._end = e.toISOString().slice(0, 10);
			}
			this._view = "story";
		}
		JSON.stringify([this._scope, this._period()]) !== t && (this._recap = null);
	}
	async _refreshPrivacy() {
		let e = this.hass;
		if (e) {
			this._recap = null;
			try {
				let t = await un(e);
				this.hass?.user.id === e.user.id && this.hass.connection === e.connection && this.isConnected && (this._info = t);
			} catch (t) {
				this.hass?.connection === e.connection && (this._error = P(t));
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
				await ir(t, e), this.hass?.user.id === t.user.id && this.hass.connection === t.connection && (this._privacyNote = "Your preference was saved.");
			} catch (e) {
				this.hass?.user.id === t.user.id && this.hass.connection === t.connection && (this._privacyError = P(e), this._retryPrivacy = !0);
			} finally {
				this.hass?.user.id === t.user.id && this.hass.connection === t.connection && (await this._refreshPrivacy(), this._savingPrivacy = !1);
			}
		}
	}
	_privacyControls(e) {
		return C`<details class="privacy">
      <summary>My Wrapped privacy</summary>
      <label class="consent"
        ><input
          type="checkbox"
          .checked=${z(this._savingPrivacy ? this._requestedOptOut : e.user_opted_out)}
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
      ${e.user_excluded_by_admin ? C`<p>An administrator has also excluded your data from Wrapped. Changing this preference does not override that exclusion.</p>` : E}
      <p role="status">
        ${this._savingPrivacy ? "Saving your preference…" : this._privacyNote}
      </p>
      ${this._privacyError ? C`<p class="error" role="alert">${this._privacyError}</p>` : E}
      ${this._retryPrivacy ? C`<button
              ?disabled=${this._savingPrivacy}
              @click=${() => {
			this._saveOptOut(this._requestedOptOut);
		}}
            >
              Retry saving privacy preference
            </button>` : E}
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
			let t = await sr(e);
			r() && (this._status = t);
			let n = this._period(), i = n ? await ri(e, this._scope, n) : null;
			r() && (this._preview = i);
		} catch (e) {
			r() && (this._error = P(e));
		}
	}
	async _regenerate() {
		let e = this._period();
		if (this.hass && e && this._info?.is_admin) try {
			await er(this.hass, this._scope, e), await this._refreshStatus();
		} catch (e) {
			this._error = P(e);
		}
	}
	_adminStatus() {
		let e = this._recap, t = this._status;
		return C`<section aria-label="Generation status">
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
      ${t?.jobs.map((e) => C`<section
            aria-label=${`${e.scope === "home" ? "Home" : "Personal"} ${F(e, this.hass?.language)} generation`}
          >
            <h2>
              ${e.scope === "home" ? "Home" : "Personal"}
              ${F(e, this.hass?.language)}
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
      ${t?.schedule?.error ? C`<p class="error" role="alert">${t.schedule.error}</p>` : E}
      ${t?.recovery?.restoring ? C`<p role="status">Checking interrupted generation before resuming…</p>` : E}
      ${t?.recovery?.error ? C`<p class="error" role="alert">${t.recovery.error}</p>` : E}
      ${t?.recorder ? C`<h2>Recorder</h2>
              <dl>
                <dt>Database</dt>
                <dd>${t.recorder.dialect}</dd>
                <dt>Schema</dt>
                <dd>
                  ${t.recorder.schema_version}
                  (${t.recorder.schema_supported ? "supported" : "detailed counting disabled"})
                </dd>
              </dl>` : E}
      <h2>Coverage</h2>
      ${e ? C`<h3>By source</h3>
              <dl>
                ${Array.from(new Set(e.cards.flatMap((e) => e.fact?.sources ?? []))).map((t) => {
			let n = e.cards.flatMap((e) => e.fact?.sources.includes(t) ? [e.fact] : []).map((e) => e.coverage.fraction);
			return C`<dt>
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
              <h3>By insight</h3>` : E}
      ${e ? C`<dl>
              ${e.cards.filter((e) => e.fact).map((e) => C`<dt>${e.headline}</dt>
                      <dd>
                        ${e.fact?.coverage.fraction === null ? "Completeness unknown" : `${String(Math.round((e.fact?.coverage.fraction ?? 0) * 100))}% of hours`}.
                        ${e.fact?.coverage.note}
                      </dd>`)}
            </dl>` : C`<p>Load a recap in the story view to inspect its coverage.</p>`}
      <h2>Skipped insights</h2>
      ${e && Object.keys(e.skipped).length ? C`<dl>
              ${Object.entries(e.skipped).map(([e, t]) => C`<dt>${e.replaceAll("_", " ")}</dt>
                    <dd>${t}</dd>`)}
            </dl>` : C`<p>No skipped insight details are available.</p>`}
      ${e && Object.keys(e.unavailable).length ? C`<h2>Unavailable sources</h2>
              <dl>
                ${Object.entries(e.unavailable).map(([e, t]) => C`<dt>${e}</dt>
                      <dd>${t}</dd>`)}
              </dl>` : E}
      <h2>AI send preview</h2>
      ${this._narrationStatus(e)}
      <p>Use Regenerate recap in the story view to make a new version.</p>
    </section>`;
	}
	_narrationStatus(e) {
		let t = this._preview, n = e?.narration;
		return t?.enabled ? C`${n ? C`<p>
            This version's narration:
            ${ra[n.status]}${n.fallback?.length ? ` (${String(n.fallback.length)} cards kept plain copy)` : ""}.
          </p>` : E}
    ${t.preview ? C`<p>
              Regenerating sends this to
              <code>${t.preview.entity_id}</code>, and nothing else:
            </p>
            <pre class="preview">${t.preview.instructions}</pre>` : C`<p>Load a recap with insights to see what would be sent.</p>`}` : C`<p>
        AI narration is off. Nothing is sent to an AI Task entity. Choose one in
        HA Wrapped's options to turn it on.
      </p>`;
	}
	render() {
		let e = this._info, t = this._period();
		return C`<header>
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button
        ><span>Wrapped</span>
      </header>
      <main>
        ${this._error ? C`<p class="error" role="alert">
                ${this._error}
                <button
                  @click=${() => {
			this._connection = void 0, this._error = "", this.requestUpdate();
		}}
                >
                  Retry connection
                </button>
              </p>` : E}
        ${e ? C`<div class="toolbar">
                  <label
                    >Recap<select
                      .value=${this._scope}
                      @change=${(e) => {
			this._scope = e.target.value, this._recap = null;
		}}
                    >
                      ${e.can_view_home ? C`<option value="home">Home Wrapped</option>` : E}${e.can_set_privacy ? C`<option value="user">${e.has_user_wrapped ? "My Wrapped" : "My Wrapped (off)"}</option>` : E}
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
                  ${this._kind === "custom" ? E : C`<label
                          >Year<input
                            type="number"
                            min="2000"
                            max=${(/* @__PURE__ */ new Date()).getFullYear()}
                            .value=${String(this._year)}
                            @change=${(e) => {
			this._year = Number(e.target.value), this._recap = null;
		}}
                        /></label>`}
                  ${this._kind === "month" ? C`<label
                          >Month<select
                            .value=${String(this._month)}
                            @change=${(e) => {
			this._month = Number(e.target.value), this._recap = null;
		}}
                          >
                            ${Array.from({ length: 12 }, (e, t) => C`<option value=${t + 1} .selected=${this._month === t + 1}>${new Date(2025, t, 1).toLocaleString(this.hass?.language, { month: "long" })}</option>`)}
                          </select></label
                        >` : E}
                  ${this._kind === "custom" ? C`<label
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
                          /></label>` : E}
                  ${e.is_admin ? C`<button
                          class="view"
                          @click=${() => {
			this._view = this._view === "story" ? "status" : "story", this._view === "status" && this._refreshStatus();
		}}
                        >
                          ${this._view === "story" ? "Generation status" : "Back to story"}
                        </button>` : E}
                </div>
                ${e.can_set_privacy ? this._privacyControls(e) : E}
                <div ?hidden=${this._view !== "story"}>
                  ${(this._scope === "home" ? e.can_view_home : e.has_user_wrapped) ? t ? C`<ha-wrapped-tile
                            .suspended=${this._view !== "story"}
                            .hass=${this.hass}
                            scope=${this._scope}
                            .request=${t}
                            mode="story"
                            .start=${this._card}
                            .engine=${e.engine ?? 0}
                            .automatic=${e.auto_generate ?? !1}
                            ?can-generate=${this._scope === "user" || e.can_generate_home}
                            @recap-loaded=${(e) => {
			this._recap = e.detail;
		}}
                          ></ha-wrapped-tile>` : C`<p>Choose a valid date range.</p>` : C`<p>
                          ${this._scope === "home" ? "Home Wrapped is available to administrators." : "My Wrapped is off."}
                        </p>`}
                </div>
                ${this._view === "status" && e.is_admin ? this._adminStatus() : E}` : C`<p role="status">Loading Wrapped…</p>`}
      </main>`;
	}
}, 
// node_modules/lit-html/directives/if-defined.js
oa = (e) => e ?? E, 
// src/narration.ts
sa = (e) => !(!e?.narration || e.narration.status !== "ok" && e.narration.status !== "partial" || !e.cards.some((e) => e.ai)), 
// node_modules/lit-html/directives/style-map.js
ca = "important", la = " !" + ca, ua = ci(class extends li {
	constructor(e) {
		if (super(e), e.type !== R.ATTRIBUTE || e.name !== "style" || e.strings?.length > 2) throw Error("The `styleMap` directive must be used in the `style` attribute and must be the only part in the attribute.");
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
				let t = typeof r == "string" && r.endsWith(la);
				e.includes("-") || t ? n.setProperty(e, t ? r.slice(0, -11) : r, t ? ca : "") : n[e] = r;
			}
		}
		return T;
	}
}), 
// src/visuals.ts
B = (e, t = "en") => new Intl.NumberFormat(t, {
	maximumFractionDigits: Math.abs(e) >= 100 ? 0 : Math.abs(e) >= 10 ? 1 : 2,
	notation: Math.abs(e) >= 1e4 ? "compact" : "standard"
}).format(e), V = (e, t = "en") => e.display_value ?? (e.fact ? B(e.fact.value, t) : ""), H = (e) => e.display_unit ?? (e.fact?.unit === "count" ? "" : e.fact?.unit ?? ""), U = (e) => e.fact?.unit === "minutes after midnight" ? `Home time · ${e.fact.period.timezone}` : "", da = (e, t, n) => C`<details class="data-table">
    <summary>Chart values</summary>
    <table>
      <thead>
        <tr>
          <th>Period</th>
          <th>Value</th>
        </tr>
      </thead>
      <tbody>
        ${e.map((e) => C`<tr>
              <th>${e.label}</th>
              <td>${B(e.value, n)} ${t}</td>
            </tr>`)}
      </tbody>
    </table>
  </details>`;
function eo(e, t = "en") {
	let n = e.fact;
	if (n?.details.comparison_valid !== !0 || n.comparison === null) return "";
	let r = H(e), i = `${B(n.comparison, t)} ${r}`.trim(), a = n.details.comparison_minimum;
	if (typeof a == "number") return `A year earlier: low ${B(a, t)} ${r}, high ${i}.`;
	if (r === "°C" || n.comparison <= 0) return `A year earlier: ${i}.`;
	let o = Math.round((n.value / n.comparison - 1) * 100);
	return `A year earlier: ${i}, so ${o === 0 ? "about the same" : `${B(Math.abs(o), t)}% ${o < 0 ? "less" : "more"} this time`}.`;
}
// src/tile.ts
var to = class extends N {
	constructor(...e) {
		super(...e), this.scope = "user", this.request = { year: (/* @__PURE__ */ new Date()).getFullYear() }, this.mode = "teaser", this.canGenerate = !1, this.suspended = !1, this.controls = "playback", this.autoplay = !1, this.inCard = !1, this.engine = 0, this.automatic = !1, this._recap = null, this._job = null, this._error = "", this._loading = !0, this._pending = !1, this._jobError = "", this._plain = !1, this._session = 0, this._jobRevision = 0, this._statusEpoch = 0, this._key = "", this._epoch = 0, this._owner = "", this._feedFailed = !1, this._save = async (e, { title: t, names: n }) => {
			let { hass: r, scope: i, request: a } = this;
			if (!r?.fetchWithAuth) throw Error("This image could not be saved to Media. Try again.");
			let o = dr(i, a);
			o.set("title", t), o.set("names", n ? "1" : "0");
			let s = await r.fetchWithAuth(`/api/ha_wrapped/media?${o.toString()}`, {
				method: "POST",
				body: e,
				headers: { "Content-Type": e.type }
			});
			if (!s.ok) throw Error(s.status === 413 ? "That file is too large to save to Media." : "This image could not be saved to Media. Try again.");
		};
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
			automatic: { type: Boolean },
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
		this.styles = [L, o`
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
      .so-far {
        flex-basis: 100%;
        margin: 0;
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
		return this._plain || !sa(e) ? e.cards : (this._narrated?.recap !== e && (this._narrated = {
			recap: e,
			cards: function(e) {
				let t = e.cards.map((e) => {
					if (!e.ai) return e;
					let t = e.ai.subline ?? e.subline;
					return {
						...e,
						headline: e.ai.headline ?? e.headline,
						...t === void 0 ? {} : { subline: t },
						narrated: !0,
						plain: e
					};
				}), n = e.narration?.order ?? [], r = new Map(n.map((e, t) => [e, t])), i = t.filter((e) => r.has(e.id));
				i.sort((e, t) => (r.get(e.id) ?? 0) - (r.get(t.id) ?? 0));
				let a = 0;
				return t.map((e) => r.has(e.id) ? i[a++] ?? e : e);
			}(e)
		}), this._narrated.cards);
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this._epoch++, this._session++, this._closeSubscription(), this._key = "";
	}
	_closeSubscription() {
		this._stopJobs?.(), this._stopJobs = void 0, this._feedFailed = !1, this._connection = void 0;
	}
	willUpdate() {
		let e = this.hass;
		if (!e) return;
		(this._connection !== e.connection || this._owner !== e.user.id) && (this._session++, this._key = "", this._closeSubscription(), this._connection = e.connection, this._owner = e.user.id, this._follow(e));
		let t = `${e.user.id}:${this.scope}:${JSON.stringify(this.request)}`;
		t !== this._key && (this._session++, this._key = t, this._recap = null, this._job = null, this._pending = !1, this._jobError = "", this._load(), this._refreshJob());
	}
	_follow(e) {
		let t = e.user.id, n = () => this.isConnected && this.hass?.connection === e.connection && this.hass.user.id === t;
		this._stopJobs = I(e, {
			job: (e) => {
				n() && e.scope === this.scope && ti(e, this.request) && (e.scope !== "user" || e.user_id === this.hass?.user.id) && (this._jobRevision++, this._job = rr(this._job, e), e.state === "ready" && this._load(), e.state === "error" && (this._error = "Generation failed. Try again or check Home Assistant's logs."));
			},
			privacy: () => {
				n() && (this._recap = null, this._job = null, this._load());
			},
			live: () => {
				n() && (this._load(!0), this._refreshJob());
			},
			failed: (e) => {
				n() && (this._feedFailed = !0, this._error = P(e));
			}
		});
	}
	async _refreshJob() {
		let e = this.hass;
		if (!e) return;
		let t = this._session, n = this._jobRevision, r = e.user.id, i = ++this._statusEpoch, a = () => this.isConnected && this._session === t && this.hass?.user.id === r && this._statusEpoch === i && this.hass.connection === e.connection;
		try {
			let t = await sr(e);
			if (!a()) return;
			if (n === this._jobRevision) {
				let e = t.jobs.find((e) => e.scope === this.scope && ti(e, this.request) && (e.scope === "home" || e.user_id === this.hass?.user.id));
				this._job = e ? rr(this._job, e) : null;
			}
			this._jobError = "";
		} catch {
			a() && (this._jobError = "Generation status could not be loaded. Try again.");
		}
	}
	async _load(e = !1) {
		if (!this.hass) return;
		let t = ++this._epoch;
		e && this._recap || (this._loading = !0);
		try {
			let e = await dn(this.hass, this.scope, this.request);
			if (t !== this._epoch || !this.isConnected) return;
			JSON.stringify(e) !== JSON.stringify(this._recap) && (this._recap = e), this._error = "", this.dispatchEvent(new CustomEvent("recap-loaded", {
				detail: e,
				bubbles: !0,
				composed: !0
			}));
		} catch (e) {
			t === this._epoch && (this._error = P(e));
		} finally {
			t === this._epoch && (this._loading = !1);
		}
	}
	_retry() {
		this._feedFailed && this.hass && (this._stopJobs?.(), this._feedFailed = !1, this._follow(this.hass), this._refreshJob()), this._load(!0);
	}
	async _generate() {
		if (!this.hass || this._pending) return;
		this._pending = !0, this._error = "";
		let e = this._session, t = this._jobRevision;
		try {
			let n = await er(this.hass, this.scope, this.request);
			if (e !== this._session || !this.isConnected) return;
			(t === this._jobRevision || this._job?.job_id === n.job_id) && (this._job = rr(this._job, n)), n.state === "ready" && await this._load();
		} catch (t) {
			e === this._session && (this._error = P(t));
		} finally {
			e === this._session && (this._pending = !1);
		}
	}
	_saveMedia() {
		return this.hass?.fetchWithAuth ? this._save : void 0;
	}
	_openLink(e) {
		let t = `/wrapped?${dr(this.scope, this.request).toString()}`;
		return C`<a
      class="open"
      slot=${oa(e)}
      href=${t}
      @click=${(e) => {
			e.preventDefault(), history.pushState(null, "", t), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
		}}
      >Open Wrapped</a
    >`;
	}
	_generateButton(e, t) {
		return C`<button
      slot=${oa(t)}
      ?disabled=${e}
      @click=${() => {
			this._generate();
		}}
    >
      ${this._recap ? "Regenerate recap" : "Generate recap"}
    </button>`;
	}
	render() {
		let e = this._recap, t = this._pending || this._job?.state === "generating", n = e?.cards.find((e) => e.fact), r = !!e && this.mode === "story" && !this._loading, i = e && !this._loading ? ni(e, this.request, {
			language: this.hass?.language ?? "en",
			automatic: this.automatic,
			canGenerate: this.canGenerate
		}) : "";
		return C`${this._error ? C`<p class="error" role="alert">
              ${this._error}
              <button
                @click=${() => {
			this._retry();
		}}
              >
                Retry
              </button>
            </p>` : E}
      ${this._loading ? C`<p role="status">Loading your recap…</p>` : e && this.mode === "story" ? C`<ha-wrapped-story
                .cards=${this._storyCards(e)}
                .language=${this.hass?.language ?? "en"}
                .suspended=${this.suspended}
                .controls=${this.controls}
                .autoplay=${this.autoplay}
                .start=${this.start}
                .saveMedia=${this._saveMedia()}
                >${sa(e) ? C`<label slot="menu">
                        <input
                          type="checkbox"
                          .checked=${!this._plain}
                          @change=${(e) => {
			this._plain = !e.target.checked;
		}}
                        />
                        AI narration
                      </label>` : E}${this.canGenerate && (e.engine ?? 0) < this.engine ? C`<p slot="menu" class="note">
                        New in this version: regenerate for the latest cards.
                      </p>` : E}${i && this.inCard ? C`<p slot="menu" class="note">${i}</p>` : E}${this.canGenerate ? this._generateButton(t, "menu") : E}${this.inCard ? this._openLink("menu") : E}</ha-wrapped-story
              >` : C`<section class="teaser">
                <h2>
                  ${this.scope === "home" ? "Home Wrapped" : "My Wrapped"}
                </h2>
                <p>${F(this.request, this.hass?.language)}</p>
                ${n ? C`<p>${n.headline}</p>
                        <p class="top">
                          ${V(n, this.hass?.language)}
                          ${H(n)}
                        </p>
                        ${U(n) ? C`<p>${U(n)}</p>` : E}` : C`<p>
                        ${e ? "No insights have enough recorded data for this period." : "Choose a period and generate your recap when you are ready."}
                      </p>`}
              </section>`}
      <div class="actions">
        ${i && !this.inCard ? C`<p class="so-far">${i}</p>` : E}
        ${this.canGenerate && !r ? this._generateButton(t) : E}
        ${this.inCard && !r ? this._openLink() : E}
        ${this._pending && !this._job ? C`<p role="status">Starting generation…</p>` : E}
      </div>
      ${this.inCard && r && this._job?.state === "ready" ? E : C`<ha-wrapped-job-controls
              .hass=${this.hass}
              .job=${this._job}
              .canStop=${this.canGenerate}
              @refresh-job=${() => {
			this._refreshJob();
		}}
            ></ha-wrapped-job-controls>`}
      ${this._jobError ? C`<p class="error" role="alert">
              ${this._jobError}
              <button
                @click=${() => {
			this._refreshJob();
		}}
              >
                Retry generation status
              </button>
            </p>` : E}`;
	}
}, 
// node_modules/lit-html/directives/keyed.js
no = ci(class extends li {
	constructor() {
		super(...arguments), this.key = E;
	}
	render(e, t) {
		return this.key = e, t;
	}
	update(e, [t, n]) {
		return t !== this.key && (ea(e), this.key = t), n;
	}
}), 
// src/story-styles.ts
ro = [L, o`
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
    .stale {
      color: var(--error-color, #b00020);
      font-size: 16px;
      line-height: 1.5;
      margin: 12px 0 0;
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
    .surface.enter > :not(.glow, .ring, .giant, .confetti, .tease) {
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

    /* Personality teaser: the card waits, blurred, under a short kicker. */
    .surface > :not(.glow, .ring, .giant, .confetti, .tease) {
      transition:
        filter 450ms var(--ease-out),
        opacity 450ms var(--ease-out);
    }
    .surface.teasing > :not(.glow, .ring, .giant, .confetti, .tease) {
      filter: blur(18px);
      opacity: 0.45;
    }
    .tease {
      position: absolute;
      inset: 0;
      display: grid;
      place-items: center;
      margin: 0;
      padding: inherit;
      text-align: center;
      font-size: clamp(24px, 4vw, 40px);
      font-weight: 800;
      letter-spacing: -0.01em;
      pointer-events: none;
      animation: tease-in 400ms var(--ease-out) both;
    }
    /* Closing burst on the summary: flat brand colours, no layout of its own. */
    .confetti {
      position: absolute;
      inset: 0;
      z-index: 2;
      overflow: hidden;
      pointer-events: none;
    }
    .confetti i {
      position: absolute;
      left: 50%;
      top: 40%;
      width: var(--w);
      height: var(--h);
      border-radius: 2px;
      background: var(--c);
      opacity: 0;
      animation: burst 1300ms cubic-bezier(0.15, 0.75, 0.3, 1) var(--delay)
        both;
    }
    .confetti i.round {
      border-radius: 50%;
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
    .share-now {
      font: inherit;
      font-weight: 800;
      min-height: 44px;
      padding: 10px 26px;
      margin-top: 24px;
      align-self: flex-start;
      border: 0;
      border-radius: 999px;
      cursor: pointer;
      background: var(--fg);
      color: var(--bg);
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
    @keyframes tease-in {
      from {
        opacity: 0;
        transform: translateY(8px);
      }
    }
    @keyframes burst {
      0% {
        opacity: 1;
        transform: translate(-50%, -50%) scale(0.3);
      }
      75% {
        opacity: 1;
      }
      100% {
        opacity: 0;
        transform: translate(calc(-50% + var(--x)), calc(-50% + var(--y)))
          rotate(var(--r));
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
    /* High contrast: background-only shapes vanish, so outline them in system colors. */
    @media (forced-colors: active) {
      .confetti {
        display: none;
      }
      .segments i {
        height: 7px;
        border: 1px solid CanvasText;
        background: Canvas;
      }
      .segments i::after {
        forced-color-adjust: none;
        background: Highlight;
      }
      .bar {
        forced-color-adjust: none;
        background: CanvasText;
        border: 1px solid CanvasText;
      }
      .heat .bar {
        opacity: 1;
        background: color-mix(
          in srgb,
          CanvasText calc(var(--strength) * 100%),
          Canvas
        );
      }
      .summary-item {
        border: 2px solid ButtonText;
      }
      .summary-item:hover {
        border-color: Highlight;
      }
      .achievements li,
      .traits li {
        border-color: CanvasText;
      }
      .guess input[type="range"] {
        accent-color: Highlight;
      }
      button:focus-visible,
      summary:focus-visible,
      input:focus-visible {
        outline-color: Highlight;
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
  `], io = o`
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
  }  /* High contrast: keep focus rings visible in system colors. */
  @media (forced-colors: active) {
    button:focus-visible,
    input:focus-visible {
      outline-color: Highlight;
    }
  }
`, 
// src/worlds.ts
W = "#14213d", G = "#fff6e9", K = "#ff6b57", q = "#ffb627", ao = "rgba(20, 33, 61, 0.17)", J = "rgba(255, 246, 233, 0.16)", oo = {
	coral: {
		background: K,
		text: W,
		glowA: q,
		glowB: "#7b2cbf",
		ring: ao
	},
	sun: {
		background: q,
		text: W,
		glowA: K,
		glowB: "#fff1c7",
		ring: ao
	},
	lagoon: {
		background: "#0b4f57",
		text: G,
		glowA: "#2ec4b6",
		glowB: "#7ae7c7",
		ring: J
	},
	grape: {
		background: "#34195f",
		text: G,
		glowA: "#9d4edd",
		glowB: K,
		ring: J
	},
	cherry: {
		background: "#a3262b",
		text: G,
		glowA: q,
		glowB: "#ff8fab",
		ring: J
	},
	sky: {
		background: "#173f73",
		text: G,
		glowA: "#4cc9f0",
		glowB: q,
		ring: J
	},
	lime: {
		background: "#c8f04a",
		text: W,
		glowA: "#2ec4b6",
		glowB: "#fffbe0",
		ring: ao
	},
	night: {
		background: W,
		text: G,
		glowA: "#2ec4b6",
		glowB: K,
		ring: J
	}
}, so = {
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
}, co = (e) => so[e.visual === "intro" || e.visual === "outro" ? "opening" : e.visual === "archetype" ? "archetype" : e.visual === "summary_grid" ? "summary" : e.category ?? ""] ?? "night", lo = (e) => oo[co(e)] ?? oo.night, uo = (e) => e.visual === "intro" ? e.period?.start.slice(0, 4) ?? "" : "", es = (e) => e[0]?.headline === "My Wrapped" ? "Your personality" : "Your home's personality", ts = (e) => {
	let t = lo(e);
	return [.../* @__PURE__ */ new Set([
		K,
		q,
		G,
		t.glowA,
		t.glowB
	])];
}, 
// src/dialogs.ts
ns = (e, t) => {
	customElements.get(e) || customElements.define(e, t);
};
async function rs() {
	let { WrappedShare: e } = await import("./share-dialog-nppZVj1p.js");
	ns("ha-wrapped-share", e);
}
async function is() {
	let { WrappedVideo: e } = await import("./video-dialog-a06lp19r.js");
	ns("ha-wrapped-video", e);
}
// src/story.ts
var as = 6e3, os = 1300, ss = 1500, cs = Array.from({ length: 28 }, (e, t) => {
	let n = t / 28 * Math.PI * 2 + t % 3 * .35, r = 150 + t * 47 % 130;
	return {
		x: Math.round(Math.cos(n) * r * 1.4),
		y: Math.round(Math.sin(n) * r + 70),
		r: t * 137 % 540 - 270,
		w: 6 + t % 3 * 3,
		h: t % 4 == 0 ? 6 + t % 3 * 3 : 14,
		round: t % 4 == 0,
		delay: t % 5 * 30
	};
}), ls = "ha-wrapped-read-aloud", Y = () => typeof speechSynthesis < "u" && typeof SpeechSynthesisUtterance < "u" ? speechSynthesis : void 0, us = () => {
	try {
		return localStorage.getItem(ls) === "1";
	} catch {
		return !1;
	}
}, ds = 900, ec = [
	"cards",
	"suspended",
	"controls",
	"autoplay",
	"reducedMotion",
	"_systemReduced",
	"_index",
	"_playing",
	"_teasing",
	"_menu",
	"_away",
	"_guess",
	"_reading"
];
function X(e) {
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
var tc = (e, t, n) => new Intl.NumberFormat(t, { maximumFractionDigits: +(n < 1) }).format(e), nc = class extends N {
	constructor(...e) {
		super(...e), this.cards = [], this.language = "en", this.reducedMotion = !1, this.suspended = !1, this.controls = "playback", this.autoplay = !1, this._index = 0, this._playing = !1, this._systemReduced = !1, this._menu = !1, this._guess = "pending", this._guessed = 0, this._guessResume = !1, this._reading = us(), this._spoken = "", this._stale = !1, this._direction = 1, this._shown = -1, this._staged = -1, this._teasing = !1, this._burst = !1, this._count = 0, this._refocus = !1, this._held = !1, this._resume = !1, this._away = !1, this._offscreen = !1, this._sighted = 0, this._sight = () => {
			let e = document.hidden || this._offscreen;
			e !== this._away && (e || (this._sighted += 1), this._away = e);
		}, this._motionChanged = (e) => {
			this._systemReduced = e.matches;
		}, this._outside = (e) => {
			this._menu && !e.composedPath().includes(this) && (this._menu = !1);
		}, this._visibility = () => {
			document.hidden && this._silence();
		}, this._key = (e) => {
			let t = e.composedPath();
			if (t.some((e) => e instanceof HTMLDialogElement)) return;
			if (e.key === "Escape" && this._menu) {
				e.preventDefault(), this._closeMenu();
				return;
			}
			let n = t[0];
			n instanceof HTMLInputElement || n instanceof HTMLSelectElement || e.altKey || e.ctrlKey || e.metaKey || (e.key === "ArrowRight" && (e.preventDefault(), this._advance(1)), e.key === "ArrowLeft" && (e.preventDefault(), this._advance(-1)), (e.key === " " || e.key === "Enter") && !(n instanceof HTMLButtonElement) && this._reveal() ? e.preventDefault() : e.key === " " && !(n instanceof HTMLButtonElement) && (e.preventDefault(), this._toggle()));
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
			_teasing: { state: !0 },
			_burst: { state: !0 },
			_playing: { state: !0 },
			_systemReduced: { state: !0 },
			_menu: { state: !0 },
			_away: { state: !0 },
			_guess: { state: !0 },
			_guessed: { state: !0 },
			_reading: { state: !0 },
			_stale: { state: !0 }
		};
	}
	static {
		this.styles = ro;
	}
	get _still() {
		return this.reducedMotion || this._systemReduced;
	}
	connectedCallback() {
		super.connectedCallback(), this.setAttribute("tabindex", "0"), this.setAttribute("role", "region"), this.setAttribute("aria-label", "Wrapped story"), this.addEventListener("keydown", this._key), document.addEventListener("pointerdown", this._outside), this._media = matchMedia("(prefers-reduced-motion: reduce)"), this._systemReduced = this._media.matches, this._media.addEventListener("change", this._motionChanged), document.addEventListener("visibilitychange", this._visibility), document.addEventListener("visibilitychange", this._sight), typeof IntersectionObserver == "function" && (this._observer = new IntersectionObserver((e) => {
			let t = e[e.length - 1];
			t && (this._offscreen = !t.isIntersecting, this._sight());
		}), this._observer.observe(this)), this._sight();
	}
	disconnectedCallback() {
		super.disconnectedCallback(), this.removeEventListener("keydown", this._key), document.removeEventListener("pointerdown", this._outside), this._media?.removeEventListener("change", this._motionChanged), document.removeEventListener("visibilitychange", this._visibility), this._afterSpeech = void 0, this._silence(), document.removeEventListener("visibilitychange", this._sight), this._observer?.disconnect(), this._observer = void 0, this._offscreen = !1, clearTimeout(this._timer), clearTimeout(this._hold), this._down = void 0, cancelAnimationFrame(this._count), this._playing = !1, this._stopEffects();
	}
	willUpdate(e) {
		if ((e.has("cards") || this._shown !== this._index) && this._cancelPress(), e.has("cards")) {
			this._index = this._startIndex(), this._playing = this.autoplay, this._shown = -1, this._guess = "pending", this._guessResume = !1;
			let e = this._guessCard();
			e && (this._guessed = X(e.fact?.value ?? 0).start);
		} else e.has("autoplay") && (this._playing = this.autoplay), e.has("start") && this.start !== void 0 && this._go(this._startIndex());
		e.has("cards") && (this._staged = -1), this._still ? this._stopEffects() : this._staged !== this._index && this.isConnected && (this._staged = this._index, this._startEffects()), (e.has("cards") || this._shown !== this._index) && (this._refocus = !!this.shadowRoot?.activeElement?.closest(".surface"));
	}
	_startEffects() {
		this._stopEffects();
		let e = this.cards[this._index];
		e && (e.visual === "archetype" && (this._teasing = !0, this._teaseTimer = setTimeout(() => {
			this._teasing = !1;
		}, os)), this._index === this._lastSummary() && !document.hidden && !matchMedia("(forced-colors: active)").matches && (this._burst = !0, this._burstTimer = setTimeout(() => {
			this._burst = !1;
		}, ss)));
	}
	_stopEffects() {
		clearTimeout(this._teaseTimer), clearTimeout(this._burstTimer), this._teasing = !1, this._burst = !1;
	}
	_lastSummary() {
		for (let e = this.cards.length - 1; e >= 0; --e) if (this.cards[e]?.visual === "summary_grid") return e;
		return -1;
	}
	_reveal() {
		return this._teasing ? (clearTimeout(this._teaseTimer), this._teasing = !1, !0) : !1;
	}
	_startIndex() {
		return Math.max(0, this.cards.findIndex((e) => e.id === this.start));
	}
	get _canRead() {
		return !!Y() && this.controls !== "none" && !this.autoplay;
	}
	_speechText(e) {
		let t = [e.headline];
		return e.fact && !this._guessing(e) && t.push(`${V(e, this.language)} ${H(e)}`), e.fun && !e.narrated && t.push(e.fun), e.subline && (!e.fact || e.narrated) && t.push(e.subline), t.map((e) => e.trim()).filter(Boolean).map((e) => /[.!?…:]$/.test(e) ? e : `${e}.`).join(" ");
	}
	_silence() {
		this._spoken = "", this._utterance = void 0;
		let e = this._afterSpeech;
		this._afterSpeech = void 0;
		let t = Y();
		t && (t.speaking || t.pending || t.paused) && t.cancel(), e?.();
	}
	_narrate() {
		let e = this.cards[this._index], t = this._reading && this._canRead && !this.suspended && this.isConnected && !document.hidden && !this._teasing && e !== void 0 ? `${String(this._index)}:${String(this._guessing(e))}` : "";
		if (t === this._spoken) return;
		this._afterSpeech = void 0, this._silence();
		let n = Y();
		if (!t || !e || !n) return;
		this._spoken = t;
		let r = new SpeechSynthesisUtterance(this._speechText(e));
		r.lang = this.language || document.documentElement.lang || "en";
		let i = () => {
			if (this._utterance !== r) return;
			this._utterance = void 0;
			let e = this._afterSpeech;
			this._afterSpeech = void 0, e?.();
		};
		r.onend = i, r.onerror = i, this._utterance = r, n.paused && n.resume(), n.speak(r);
	}
	_whenRead(e) {
		this._utterance ? this._afterSpeech = e : e();
	}
	_setReading(e) {
		this._reading = e;
		try {
			localStorage.setItem(ls, e ? "1" : "0");
		} catch {}
	}
	updated(e) {
		this._refocus && (this._refocus = !1, this.focus({ preventScroll: !0 })), ec.some((t) => e.has(t)) && this._schedule(), this._shown !== this._index && (this._shown = this._index, this._countUp()), this._narrate();
	}
	_schedule() {
		clearTimeout(this._timer), this._afterSpeech = void 0, (this._still || this.suspended || this._menu) && (this._playing = !1), this._playing && this._guessing(this.cards[this._index]) && (this._playing = !1, this._guessResume = !0);
		let e = this._playing && !this._away && !this._teasing;
		e && this._index < this.cards.length - 1 ? this._timer = setTimeout(() => {
			this._whenRead(() => {
				this._playing && this._advance(1);
			});
		}, as) : e && this.autoplay && this.cards.length > 1 && (this._timer = setTimeout(() => {
			this._direction = 1, this._index = 0;
		}, as));
	}
	_countUp() {
		cancelAnimationFrame(this._count);
		let e = this.cards[this._index], t = e?.fact?.value, n = [...this.renderRoot.querySelector(".metric .value")?.childNodes ?? []].filter((e) => e instanceof Text).find((e) => e.data.trim() !== "");
		if (this._still || !n || e?.display_value !== void 0 || typeof t != "number" || !Number.isFinite(t) || Math.abs(t) < 2) return;
		let r = n.data, i = +!Number.isInteger(t), a = new Intl.NumberFormat(this.language, {
			maximumFractionDigits: i,
			minimumFractionDigits: i
		}), o = Math.abs(t) >= 1e4, s = performance.now(), c = (e) => {
			let i = Math.min(1, (e - s) / ds);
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
		let t = X(e.fact?.value ?? 0), n = H(e), r = `${tc(this._guessed, this.language, t.step)} ${n}`;
		return C`<div class="guess">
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
		if (this._guess !== "revealed" || this._guessCard()?.id !== e.id) return E;
		let t = e.fact?.value ?? 0, n = X(t).step, r = Math.abs(this._guessed - t) / t, i = r <= .1 ? "Spot on!" : r <= .3 ? "So close!" : this._guessed > t ? "Too high!" : "Too low!", a = H(e);
		return C`<p class="guess-result" role="status">
      ${i} You guessed ${tc(this._guessed, this.language, n)}
      ${a}. It was ${V(e, this.language)} ${a}.
    </p>`;
	}
	_go(e) {
		let t = Math.max(0, Math.min(this.cards.length - 1, e));
		t !== this._index && (this._direction = t > this._index ? 1 : -1, this._index = t, this._stale = !1, this._index === this.cards.length - 1 && !this.autoplay && (this._playing = !1));
	}
	_advance(e) {
		this._go(this._index + e);
	}
	_toggle() {
		if (this._still) return;
		!this._playing && this._index === this.cards.length - 1 && (this._direction = -1, this._index = 0), this._playing = !this._playing;
		let e = Y();
		e && this._utterance && (this._playing ? e.resume() : e.pause());
	}
	get _controlsElement() {
		return this.renderRoot.querySelector("ha-wrapped-story-controls");
	}
	async _loaded(e) {
		this._stale = !1;
		try {
			return await e(), !0;
		} catch {
			return this._stale = !0, !1;
		}
	}
	async _share(e) {
		this._playing = !1, await this._loaded(rs) && await this.renderRoot.querySelector("ha-wrapped-share")?.open(e);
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
		if (!e.composedPath().some((e) => e instanceof HTMLElement && [
			"BUTTON",
			"SUMMARY",
			"INPUT"
		].includes(e.tagName))) {
			if (e.currentTarget instanceof Element) try {
				e.currentTarget.setPointerCapture(e.pointerId);
			} catch {}
			this._down = {
				x: e.clientX,
				y: e.clientY
			}, this._held = !1, this._resume = this._playing, this._hold = setTimeout(() => {
				this._held = !0, this._playing = !1;
			}, 250);
		}
	}
	_cancelPress() {
		clearTimeout(this._hold), this._down && (this._down = void 0, this._held && (this._playing = this._resume));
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
		if (this._reveal()) return;
		let r = e.currentTarget instanceof HTMLElement ? e.currentTarget.getBoundingClientRect() : null;
		this._advance(r && e.clientX - r.left < r.width / 3 ? -1 : 1);
	}
	_surface(e) {
		let t = e.fact?.coverage.fraction, n = e.visual === "archetype" ? es(this.cards) : "", r = uo(e), i = eo(e, this.language), a = lo(e);
		return C`<article
      style=${ua({
			"--bg": a.background,
			"--fg": a.text,
			"--glow-a": a.glowA,
			"--glow-b": a.glowB,
			"--ring": a.ring
		})}
      data-world=${co(e)}
      class="surface ${this._shown === -1 && this._index === 0 ? "" : "enter"} ${this._direction < 0 ? "back" : ""} ${this._index % 2 ? "odd" : ""} ${e.visual === "archetype" ? "archetype" : ""} ${e.visual === "intro" || e.visual === "outro" ? "opening" : ""} ${this._teasing ? "teasing" : ""}"
      @pointerdown=${(e) => {
			this._pointerDown(e);
		}}
      @pointerup=${(e) => {
			this._pointerUp(e);
		}}
      @pointercancel=${() => {
			this._cancelPress();
		}}
    >
      <div class="glow a" aria-hidden="true"></div>
      <div class="glow b" aria-hidden="true"></div>
      <div class="ring" aria-hidden="true"></div>
      ${r ? C`<div class="giant" aria-hidden="true">${r}</div>` : E}
      ${n ? C`<p class="kicker">${n}</p>` : E}
      <h2>${e.headline}</h2>
      ${this._guessing(e) ? this._guessPanel(e) : C`${function(e, t, n, r) {
			let i = e.fact, a = H(e), o = ((e) => Array.isArray(e) ? e.flatMap((e) => typeof e != "object" || !e || !("label" in e) || !("value" in e) || typeof e.label != "string" || typeof e.value != "number" || !Number.isFinite(e.value) ? [] : [{
				label: e.label,
				value: e.value
			}]) : [])(e.data ?? i?.details.ranking ?? i?.details.monthly);
			if (e.visual === "summary_grid") return C`<div class="summary">
      ${t.filter((t) => e.card_ids?.includes(t.id)).map((e) => C`<button
              class="summary-item"
              @click=${() => {
				r(e.id);
			}}
            >
              <span>${e.headline}</span>
              <strong
                >${V(e, n)} ${H(e)}</strong
              >
              ${U(e) ? C`<span>${U(e)}</span>` : E}
            </button>`)}
    </div>
    ${e.achievements?.length ? C`<ul class="achievements" aria-label="Achievements">
            ${e.achievements.map((e) => C`<li title=${e.subline} data-achievement=${e.id}>
                  ${e.headline}
                </li>`)}
          </ul>` : E}`;
			if (e.visual === "ranked_list" || e.visual === "zone_list") return C`<ol class="ranking">
      ${o.slice(0, e.visual === "ranked_list" ? 5 : o.length).map((e) => C`<li>
              <span>${e.label}</span
              ><strong>${B(e.value, n)} ${a}</strong>
            </li>`)}
    </ol>`;
			if ([
				"monthly_bars",
				"heat_strip",
				"clock"
			].includes(e.visual)) {
				if (!o.length) return C`<p>No chart data for this period.</p>`;
				let t = Math.max(...o.map((e) => Math.abs(e.value)), 1);
				return e.visual === "clock" ? C`<div class="clock">
          ${w`<svg viewBox="0 0 240 240" role="img" aria-label="Activity by hour; values below">
        ${o.slice(0, 24).map((e, n) => {
					let r = n / 24 * Math.PI * 2 - Math.PI / 2, i = 54 + Math.abs(e.value) / t * 44;
					return w`<line x1=${120 + Math.cos(r) * 50} y1=${120 + Math.sin(r) * 50}
            x2=${120 + Math.cos(r) * i} y2=${120 + Math.sin(r) * i} stroke="currentColor" stroke-width="7"><title>${e.label}: ${e.value}</title></line>`;
				})}<text x="120" y="21" text-anchor="middle">00</text><text x="220" y="125" text-anchor="middle">06</text>
        <text x="120" y="230" text-anchor="middle">12</text><text x="20" y="125" text-anchor="middle">18</text></svg>`}
        </div>
        ${da(o, a, n)}` : C`${i && e.visual === "monthly_bars" ? C`<p class="chart-total">${B(i.value, n)} ${a}</p>` : E}
      <div
        class="bars ${e.visual === "heat_strip" ? "heat" : ""}"
        aria-hidden="true"
      >
        ${o.map((e) => C`<div class="bar-column">
              <div
                class="bar"
                style=${ua({
					"--height": `${String(Math.abs(e.value) / t * 100)}%`,
					"--strength": String(.15 + Math.abs(e.value) / t * .85)
				})}
              ></div>
              <span
                >${e.label.match(/^\d{4}-\d{2}$/) ? e.label.slice(-2) : e.label}</span
              >
            </div>`)}
      </div>
      ${da(o, a, n)}`;
			}
			if (e.visual === "comparison" && i) {
				let e = i.details.minimum, t = typeof e == "number" ? e : i.comparison;
				return C`<div class="comparison">
        <div>
          <span>${typeof e == "number" ? "Low" : "Previous period"}</span>
          <strong
            >${t === null ? "Unavailable" : B(t, n)}
            ${a}</strong
          >
        </div>
        <div>
          <span>${typeof e == "number" ? "High" : "This period"}</span
          ><strong>${B(i.value, n)} ${a}</strong>
        </div>
      </div>
      ${typeof i.details.maximum_date == "string" && typeof i.details.minimum_date == "string" ? C`<p class="detail">High on ${i.details.maximum_date}; low on ${i.details.minimum_date}.</p>` : E}`;
			}
			return i ? C`<p class="metric">
        <span class="value">${V(e, n)}</span>
        <span class="unit">${a}</span>
      </p>
      ${U(e) ? C`<p class="detail">${U(e)}</p>` : E}` : e.visual === "archetype" ? C`<div class="archetype-mark" aria-hidden="true">
      ${w`<svg viewBox="0 0 80 80"><path d="M40 4 47 33 76 40 47 47 40 76 33 47 4 40 33 33Z" fill="currentColor"/></svg>`}
    </div>` : E;
		}(e, this.cards, this.language, (e) => {
			this._go(this.cards.findIndex((t) => t.id === e));
		})}${i ? C`<p class="detail year-earlier">${i}</p>` : E}`}
      ${this._guessResult(e)}
      ${e.fun && !e.narrated ? C`<p class="fun">${e.fun}</p>` : E}
      ${e.subline && (!e.fact || e.narrated) ? C`<p class="copy">${e.subline}</p>` : E}
      ${e.traits?.length ? C`<ul class="traits" aria-label="Also">
            ${e.traits.map((e) => C`<li>Also: ${e}</li>`)}
          </ul>` : E}
      ${this.controls !== "none" && !this._teasing && (e.visual === "archetype" || e.visual === "outro") ? C`<button
            class="share-now"
            @click=${() => {
			this._share(e);
		}}
          >
            Share this card
          </button>` : E}
      ${e.fact ? C`<footer class="coverage">
            ${t === null ? "Historical completeness unknown." : `${String(Math.round((t ?? 0) * 100))}% of period hours recorded.`}
            ${e.fact.coverage.note}
            ${typeof e.fact.details.method == "string" ? C`<br />${e.fact.details.method}` : E}
            ${typeof e.fact.details.comparison_reason == "string" ? C`<br />Not compared with a year earlier:
                  ${e.fact.details.comparison_reason}` : E}
          </footer>` : E}
      ${this._teasing ? C`<p class="tease" aria-hidden="true">${n} is…</p>` : E}
      ${this._burst ? this._confetti(e) : E}
    </article>`;
	}
	_confetti(e) {
		let t = ts(e);
		return C`<div class="confetti" aria-hidden="true">
      ${cs.map((e, n) => C`<i
            class=${e.round ? "round" : ""}
            style=${ua({
			"--x": `${String(e.x)}px`,
			"--y": `${String(e.y)}px`,
			"--r": `${String(e.r)}deg`,
			"--w": `${String(e.w)}px`,
			"--h": `${String(e.h)}px`,
			"--c": t[n % t.length] ?? "currentColor",
			"--delay": `${String(e.delay)}ms`
		})}
          ></i>`)}
    </div>`;
	}
	render() {
		let e = this.cards[this._index];
		return e ? C`<div class="stage ${this._still ? "still" : ""}">
      <div class="position">
        <div
          class="segments ${this._away ? "away" : ""}"
          role="img"
          aria-label=${`Card ${String(this._index + 1)} of ${String(this.cards.length)}`}
          style=${`--advance: ${String(as)}ms`}
        >
          ${this.cards.map((e, t) => no(`${String(t)}-${String(t === this._index && this._playing && !this._teasing)}-${String(this._sighted)}`, C`<i
                class=${t < this._index ? "done" : t === this._index ? this._teasing ? "" : this._playing ? "run" : "done" : ""}
              ></i>`))}
        </div>
        <span aria-live="polite"
          >${this._index + 1} / ${this.cards.length}<span class="sr-only"
            >: ${e.headline}</span
          ></span
        >
      </div>
      ${no(this._index, this._surface(e))}
      ${this.controls === "none" ? E : this._controls(e)}
      ${this._stale ? C`<p class="stale" role="alert">
            This couldn’t be opened. Reload the page and try again.
          </p>` : E}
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
    </div>` : C`<p class="no-cards">
        No story cards are available for this period.
      </p>`;
	}
	_controls(e) {
		return C`<ha-wrapped-story-controls
      .index=${this._index}
      .count=${this.cards.length}
      .playing=${this._playing}
      .still=${this._still}
      .systemReduced=${this._systemReduced}
      .open=${this._menu}
      .canRead=${this._canRead}
      .reading=${this._reading}
      @story-step=${(e) => {
			this._advance(e.detail);
		}}
      @story-toggle=${() => {
			this._toggle();
		}}
      @story-menu=${() => {
			this._menu ? this._closeMenu() : this._openMenu();
		}}
      @story-share=${() => {
			this._menu = !1, this._controlsElement?.focusMore(), this._share(e);
		}}
      @story-video=${async () => {
			this._playing = !1, this._menu = !1, this._controlsElement?.focusMore(), await this._loaded(is) && await this.renderRoot.querySelector("ha-wrapped-video")?.open();
		}}
      @story-reduced-motion=${(e) => {
			this.reducedMotion = e.detail;
		}}
      @story-read-aloud=${(e) => {
			this._setReading(e.detail);
		}}
      ><slot name="menu" slot="menu"></slot
    ></ha-wrapped-story-controls>`;
	}
}, 
// src/video-support.ts
rc = [
	"video/webm;codecs=vp9",
	"video/webm;codecs=vp8",
	"video/webm"
], ic = ["video/mp4;codecs=avc1", "video/mp4"], ac = () => navigator.vendor.startsWith("Apple");
function oc() {
	if (typeof MediaRecorder < "u" && typeof HTMLCanvasElement.prototype.captureStream == "function") return (ac() ? [...ic, ...rc] : [...rc, ...ic]).find((e) => MediaRecorder.isTypeSupported(e));
}
// src/story-controls.ts
var Z = (e) => C`${w`<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d=${e} fill="currentColor"/></svg>`}`, Q = {
	previous: "M15.4 5.4 14 4l-8 8 8 8 1.4-1.4L8.8 12z",
	next: "M8.6 18.6 10 20l8-8-8-8-1.4 1.4 6.6 6.6z",
	play: "M8 5v14l11-7z",
	pause: "M7 5h4v14H7zm6 0h4v14h-4z",
	more: "M6 10.5a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3zm6 0a1.5 1.5 0 1 1 0 3 1.5 1.5 0 0 1 0-3z"
}, sc = class extends N {
	constructor(...e) {
		super(...e), this.index = 0, this.count = 0, this.playing = !1, this.still = !1, this.systemReduced = !1, this.open = !1, this.canRead = !1, this.reading = !1;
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
			open: { type: Boolean },
			canRead: { type: Boolean },
			reading: { type: Boolean }
		};
	}
	static {
		this.styles = io;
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
		return C`<nav class="controls" aria-label="Story navigation">
      <button
        aria-label="Previous"
        title="Previous"
        @click=${() => {
			this._emit("story-step", -1);
		}}
        ?disabled=${this.index === 0}
      >
        ${Z(Q.previous)}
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
        ${Z(this.playing ? Q.pause : Q.play)}
      </button>
      <button
        aria-label="Next"
        title="Next"
        @click=${() => {
			this._emit("story-step", 1);
		}}
        ?disabled=${this.index >= this.count - 1}
      >
        ${Z(Q.next)}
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
        ${Z(Q.more)}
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
        ${oc() === void 0 ? E : C`<button
              @click=${() => {
			this._emit("story-video");
		}}
            >
              Export video
            </button>`}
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
        ${this.canRead ? C`<label
              ><input
                type="checkbox"
                .checked=${this.reading}
                @change=${(e) => {
			this._emit("story-read-aloud", e.target.checked);
		}}
              />Read aloud</label
            >` : E}
        <slot name="menu"></slot>
      </div>
    </nav>`;
	}
}, 
// src/job-controls.ts
cc = class extends N {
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
		this.styles = [L, o`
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
			let n = await nr(e, t);
			if (!i()) return;
			this._accepted = n, this._stale = !n, this._refresh();
		} catch (e) {
			i() && (this._error = P(e));
		} finally {
			i() && (this._pending = !1);
		}
	}
	render() {
		let e = this.job;
		if (!e) return C`${E}`;
		let t = e.state === "generating", n = e.cancel_requested || this._accepted, r = this._pending ? "Saving stop request…" : t ? n ? "Stopping generation. Waiting for current work to finish." : e.can_cancel ? this._stale ? "This attempt has changed. Refresh its status." : e.resumed ? "Resumed generation after restart." : "Generating recap." : "Finishing and saving the recap. Stopping is unavailable." : e.state === "cancelled" ? "Generation stopped." : e.state === "ready" ? "Recap ready." : "Generation failed. Try generating again.", i = !!this._error && e.state === "cancelled";
		return C`<p role="status">${r}</p>
      <div class="controls">
        ${t ? C`<label
                >Generation progress
                <progress max="1" value=${e.progress}></progress>
                ${new Intl.NumberFormat(this.hass?.language ?? "en", { style: "percent" }).format(e.progress)}
              </label>` : E}
        ${this.canStop && (e.can_cancel || this._pending || n && t || i) ? C`<button
                ?disabled=${this._pending || n && !i || this._stale}
                @click=${() => {
			this._stop();
		}}
              >
                ${i ? "Retry saving stop" : "Stop generation"}
              </button>` : E}
        ${this._stale && t && e.can_cancel ? C`<button
                @click=${() => {
			this._refresh();
		}}
              >
                Refresh generation status
              </button>` : E}
      </div>
      ${this._error ? C`<p class="error" role="alert">${this._error}</p>` : E}`;
	}
}, 
// src/index.ts
$ = (e, t) => {
	customElements.get(e) || customElements.define(e, t);
};
$("ha-wrapped-tile", to), $("ha-wrapped-panel", aa), $("ha-wrapped-card", si), $("ha-wrapped-story", nc), $("ha-wrapped-story-controls", sc), $("ha-wrapped-job-controls", cc), window.customCards ??= [], window.customCards.some((e) => e.type === "ha-wrapped-card") || window.customCards.push({
	type: "ha-wrapped-card",
	name: "HA Wrapped",
	description: "Your Wrapped recap, with a link to the full story.",
	preview: !1
});
export { lo as a, V as c, N as d, E as f, uo as i, B as l, o as m, oo as n, U as o, C as p, es as r, H as s, oc as t, si as u };
