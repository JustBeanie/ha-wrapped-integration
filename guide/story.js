// Drives the home page story. The CSS holds the design; this only turns the scroll
// position into numbers, once per frame, and only for the cards that changed.
(() => {
  const deck = document.querySelector(".deck");
  const layers = [...deck.querySelectorAll(".layer")];
  const segments = deck.querySelector(".segments");
  const ticks = [...segments.querySelectorAll("i")];
  const shots = document.querySelector(".shots");
  const tiles = [...document.querySelectorAll(".tile")];
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp = n => Math.min(1, Math.max(0, n));
  const last = layers.length - 1;
  let stops = [];
  let vh = 0;
  let width = 0;
  let deckEnd = 0;
  let shotsTop = 0;
  let queued = false;
  let party = false;

  // Writing an unchanged custom property still costs a style pass, so skip those.
  const seen = new Map();
  function set(node, name, value) {
    const text = String(Math.round(value * 1000) / 1000);
    let known = seen.get(node);
    if (!known) seen.set(node, known = {});
    if (known[name] === text) return;
    known[name] = text;
    node.style.setProperty(name, text);
  }

  // A stuck card reports its stuck position, so add the heights up instead.
  function measure() {
    vh = innerHeight;
    width = innerWidth;
    let top = deck.getBoundingClientRect().top + scrollY;
    stops = layers.map((layer, i) => {
      const height = layer.offsetHeight;
      const gap = i ? parseFloat(getComputedStyle(layer).marginTop) : 0;
      const room = parseFloat(getComputedStyle(layer.firstElementChild).minHeight);
      // A card taller than the screen scrolls to its end before it sticks.
      const over = height > room + 2 ? Math.max(0, height - vh) : 0;
      layer.style.setProperty("--top", -over + "px");
      top += gap;
      const start = top + over;
      top += height;
      return { enter: top - height - vh, start };
    });
    deckEnd = top;
    if (shots) shotsTop = shots.getBoundingClientRect().top + scrollY;
  }

  function count(node, t) {
    const value = Math.round(Number(node.dataset.count) * (1 - (1 - t) ** 3));
    const text = value.toLocaleString("en-US").replace("-", "−");
    if (node.textContent !== text) node.textContent = text;
  }
  const counters = layers.map(layer => [...layer.querySelectorAll("[data-count]")]);

  function celebrate() {
    const host = layers[last].querySelector(".confetti");
    const colors = ["#ff6b57", "#ffb627", "#fff6e9", "#2ec4b6"];
    host.replaceChildren(...Array.from({ length: 54 }, (_, i) => {
      const bit = document.createElement("i");
      const angle = Math.random() * Math.PI * 2;
      const reach = (.25 + Math.random() * .75) * Math.min(width, 1100) * .55;
      const values = {
        "--w": 7 + Math.random() * 10 + "px", "--c": colors[i % colors.length],
        "--r": i % 3 ? "2px" : "50%", "--wait": Math.random() * .15 + "s",
        "--dx": Math.cos(angle) * reach + "px", "--dy": Math.sin(angle) * reach * .7 + "px",
        "--turn": Math.random() * 720 + "deg",
      };
      for (const [name, value] of Object.entries(values)) bit.style.setProperty(name, value);
      return bit;
    }));
  }

  function draw() {
    queued = false;
    if (!document.documentElement.classList.contains("live")) return;
    const y = scrollY;
    const arrive = i => i ? clamp((y - stops[i].enter) / (stops[i].start - stops[i].enter)) : 1;
    let active = 0;
    layers.forEach((layer, i) => {
      const { start } = stops[i];
      const p = arrive(i);
      const out = i < last ? arrive(i + 1) : 0;
      // Charts begin just before the card lands and finish with time left to read them.
      const lead = vh * .22;
      const q = clamp((y - start + lead) / (vh * .42 + lead));
      if (p > .5) active = i;
      set(layer, "--p", p);
      set(layer, "--out", out);
      layer.classList.toggle("on", p > 0 && out < 1 && y < deckEnd);
      if (i) set(layer, "--q", q);
      for (const node of counters[i]) count(node, clamp((p - .55) * 2.3));
      set(ticks[i], "--f", i < last
        ? clamp((y - start) / (stops[i + 1].start - start)) : Number(p >= .98));
    });
    const u = clamp((y - stops[0].start) / (stops[1].enter - stops[0].start) / .86);
    set(layers[0], "--u", u);
    // The opening card is uncovered, not scrolled in, so the ribbon drives its arrival.
    set(layers[0].querySelector(".face"), "--p", clamp(u * 1.6 - .5));
    layers[0].classList.toggle("untied", u > .4);
    set(segments, "--shown", clamp((u - .6) * 4));
    const tone = layers[active].dataset.tone;
    if (segments.dataset.tone !== tone) {
      segments.dataset.tone = tone;
      segments.style.setProperty("--tone", `var(--${tone})`);
    }
    const landed = arrive(last) > .9;
    if (landed && !party) celebrate();
    party = landed;
    if (shots) set(shots, "--v", clamp((y + vh - shotsTop) / (vh * .95)));
  }

  function queue() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(draw);
  }

  // Guide tiles fade in once, the first time they are seen.
  const watcher = new IntersectionObserver(entries => {
    for (const { isIntersecting, target } of entries) {
      if (!isIntersecting) continue;
      target.classList.remove("waiting");
      watcher.unobserve(target);
    }
  }, { threshold: .12 });

  function start() {
    const live = !reduced.matches;
    document.documentElement.classList.toggle("live", live);
    seen.clear();
    for (const node of [...layers, ...ticks, segments, shots, layers[0].querySelector(".face")])
      node?.removeAttribute("style");
    for (const tile of tiles) {
      tile.classList.toggle("waiting", live && tile.getBoundingClientRect().top > innerHeight);
      if (live) watcher.observe(tile);
    }
    if (live) {
      measure();
      draw();
    } else {
      counters.flat().forEach(node => count(node, 1));
    }
  }

  addEventListener("scroll", queue, { passive: true });
  addEventListener("resize", () => {
    // Phone browsers resize when their address bar hides. Moving the cards then would jolt.
    if (innerWidth === width && Math.abs(innerHeight - vh) < 130) return;
    if (reduced.matches) return;
    measure();
    queue();
  });
  addEventListener("load", () => { if (!reduced.matches) { measure(); queue(); } });
  reduced.addEventListener("change", start);

  // Tabbing to a link on a covered card brings that card back to the top.
  deck.addEventListener("focusin", event => {
    if (reduced.matches || !event.target.matches(":focus-visible")) return;
    const i = layers.findIndex(layer => layer.contains(event.target));
    if (i < 0) return;
    scrollTo({ top: i ? stops[i].start + vh * (i < last ? .3 : 0) : 0, behavior: "instant" });
  });

  start();
})();
