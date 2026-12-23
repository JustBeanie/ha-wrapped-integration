const menu = document.querySelector("#menu");
const mobile = document.querySelector("#mobile");
menu.onclick = () => {
  mobile.hidden = !mobile.hidden;
  menu.setAttribute("aria-expanded", String(!mobile.hidden));
};

const viewer = document.querySelector("figure");
if (viewer) {
  const slides = [...viewer.querySelectorAll(".slides img")];
  const [prev, play, next] = viewer.querySelectorAll("button");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let index = 0;
  let timer;

  function show(step) {
    index = (index + step + slides.length) % slides.length;
    slides.forEach((slide, i) => { slide.hidden = i !== index; });
    viewer.querySelectorAll(".steps i").forEach((bar, i) => bar.classList.toggle("on", i <= index));
    viewer.querySelector("figcaption span").textContent = (index + 1) + " of " + slides.length;
  }
  function pause() {
    clearInterval(timer);
    timer = null;
    play.textContent = "▶";
    play.setAttribute("aria-label", "Play story");
  }
  function step(n) {
    pause();
    show(n);
  }
  play.onclick = () => {
    if (timer) return pause();
    play.textContent = "Ⅱ";
    play.setAttribute("aria-label", "Pause story");
    timer = setInterval(() => show(1), 6000);
  };
  prev.onclick = () => step(-1);
  next.onclick = () => step(1);
  viewer.onkeydown = e => {
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      e.preventDefault();
      step(e.key === "ArrowRight" ? 1 : -1);
    }
  };
  let start;
  viewer.ontouchstart = e => { start = e.touches[0].clientX; };
  viewer.ontouchend = e => {
    const dx = e.changedTouches[0].clientX - start;
    if (Math.abs(dx) > 55) step(dx > 0 ? -1 : 1);
  };
  function motion() {
    pause();
    play.hidden = reduced.matches;
  }
  reduced.addEventListener("change", motion);
  document.addEventListener("visibilitychange", pause);
  motion();
  viewer.querySelector(".controls").hidden = false;
}

for (const code of document.querySelectorAll("pre code")) {
  if (!navigator.clipboard) break;
  const button = document.createElement("button");
  button.textContent = "Copy";
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Select code to copy";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 2500);
  };
  code.before(button);
}

const find = document.querySelector("#find");
const dialog = document.querySelector("dialog");
const field = dialog.querySelector("input");
const statusLine = dialog.querySelector("[role=status]");
const results = dialog.querySelector("ul");
const root = new URL(dialog.dataset.root, location.href);
let entries;
function search() {
  results.replaceChildren();
  if (!entries) return;
  const terms = field.value.toLowerCase().trim().split(/\s+/);
  const hits = entries.filter(item =>
    terms.every(t => (item.title + " " + item.text).toLowerCase().includes(t)));
  hits.sort((a,b) => Number(b.title.toLowerCase().includes(terms[0])) - Number(a.title.toLowerCase().includes(terms[0])));
  statusLine.textContent = hits.length ? "" : "No matches. Try a shorter search.";
  for (const item of hits.slice(0, 16)) {
    const link = document.createElement("a");
    link.textContent = item.title;
    link.href = new URL(item.location, root);
    link.onclick = () => dialog.close();
    const row = document.createElement("li");
    row.append(link);
    results.append(row);
  }
}
field.oninput = search;
find.hidden = false;
find.onclick = async () => {
  dialog.showModal();
  field.select();
  if (!entries) {
    statusLine.textContent = "Loading guides…";
    try {
      const response = await fetch(new URL("search/search_index.json",root));
      entries = (await response.json()).docs;
    } catch {
      statusLine.textContent = "Search is unavailable. Browse the guides from the home page.";
      return;
    }
  }
  search();
};
document.addEventListener("keydown", e => {
  if (e.key === "/" && !dialog.open && !e.ctrlKey && !e.metaKey && !e.altKey) {
    e.preventDefault();
    find.click();
  }
});
