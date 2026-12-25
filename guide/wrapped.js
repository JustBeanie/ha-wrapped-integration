const menu = document.querySelector("#menu");
const mobile = document.querySelector("#mobile");
menu.onclick = () => {
  mobile.hidden = !mobile.hidden;
  menu.setAttribute("aria-expanded", String(!mobile.hidden));
};

for (const code of document.querySelectorAll("pre code")) {
  if (!navigator.clipboard) break;
  const button = document.createElement("button");
  button.textContent = "Copy";
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
      button.classList.add("copied");
    } catch {
      button.textContent = "Select code to copy";
    }
    setTimeout(() => {
      button.textContent = "Copy";
      button.classList.remove("copied");
    }, 2500);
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
