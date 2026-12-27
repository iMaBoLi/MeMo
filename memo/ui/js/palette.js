"use strict";

// The command panel (Ctrl K).

// The command panel: browse ready commands, complete them while typing, pin favorites.
// Several lines run one after another.
const RECENT = 12;
const SHOWN = 30;
let ready = []; // ready-made commands, from the program
let group = "All";
let picked = -1; // the highlighted row; -1 means run what was typed
let rows = [];
let previewing = 0;

function stored(name) {
  try {
    return JSON.parse(localStorage.getItem(name)) || [];
  } catch {
    return [];
  }
}

function store(name, list) {
  try {
    localStorage.setItem(name, JSON.stringify(list));
  } catch { /* without storage there is only no history */ }
}

async function send(text) {
  if ((await api.command(text)) === false) return false;
  store("recent-commands", [text, ...stored("recent-commands").filter((t) => t !== text)].slice(0, RECENT));
  return true;
}

const bare = (text) => text.replace(/[{}]/g, "");
const simple = (text) => bare(text).toLowerCase();

// Every typed letter in order, so "vlm" finds "volume"; words found whole rank first.
function score(wanted, text) {
  if (!wanted) return 1;
  if (text.includes(wanted)) return 100 - text.indexOf(wanted) / 100;
  let from = 0;
  for (const letter of wanted.replaceAll(" ", "")) {
    from = text.indexOf(letter, from) + 1;
    if (!from) return 0;
  }
  return 1;
}

// The line being written; earlier lines are already complete commands.
const lastLine = () => $("palette-text").value.split("\n").at(-1);

function search() {
  let wanted = simple(lastLine()).trim();
  const browsing = wanted.startsWith("/");
  if (browsing) wanted = wanted.slice(1);
  const pinned = stored("pinned-commands");
  const recent = stored("recent-commands");
  const byPhrase = new Map(ready.map((entry) => [bare(entry.phrase), entry]));
  const own = (text, kind) => ({
    text, group: kind, icon: byPhrase.get(text)?.icon || (kind === "Pinned" ? "i-star" : "i-history"),
    title: byPhrase.get(text)?.title || "",
  });
  const all = [
    ...pinned.map((text) => own(text, "Pinned")),
    ...recent.filter((text) => !pinned.includes(text)).map((text) => own(text, "Recent")),
    ...ready.map((entry) => ({ ...entry, text: entry.phrase }))
      .filter((entry) => !pinned.includes(entry.text) && !recent.includes(entry.text)),
  ];
  return all
    .filter((row) => group === "All" || row.group === group)
    .map((row) => [score(wanted, simple(`${row.text} ${row.title} ${browsing ? row.group : ""}`)), row])
    .filter(([points]) => points > 0)
    .sort((a, b) => b[0] - a[0])
    .slice(0, SHOWN)
    .map(([, row]) => row);
}

// The grey rest of the first suggestion that continues what is being typed.
function completion() {
  const line = lastLine();
  if (!line.trim() || line.startsWith("/")) return "";
  const found = rows.find((row) => bare(row.text).toLowerCase().startsWith(line.toLowerCase()));
  return found ? bare(found.text).slice(line.length) : "";
}

function renderGroups() {
  const names = ["All", "Pinned", "Recent", ...new Set(ready.map((entry) => entry.group))];
  $("palette-groups").replaceChildren(...names.map((name) => {
    const button = element("button", t(name), name === group ? "active" : "");
    button.type = "button";
    button.setAttribute("role", "tab");
    button.onclick = () => {
      group = name;
      picked = -1;
      renderGroups();
      renderPalette();
      $("palette-text").focus();
    };
    return button;
  }));
}

function renderPalette() {
  rows = search();
  picked = Math.min(picked, rows.length - 1);
  const pinned = stored("pinned-commands");
  const made = rows.map((row, index) => {
    const line = element("li", "", index === picked ? "active" : "");
    line.setAttribute("role", "option");
    line.setAttribute("aria-selected", String(index === picked));
    const words = element("div", "", "grow");
    words.append(element("bdi", bare(row.text)), element("small", t(row.title)));
    const pin = element("button", "", `pin${pinned.includes(row.text) ? " on" : ""}`);
    pin.type = "button";
    pin.title = t("Pin (Ctrl D)");
    pin.append(icon("i-star"));
    pin.onclick = (event) => {
      event.stopPropagation();
      togglePin(row.text);
    };
    line.append(icon(row.icon), words, element("span", t(row.group), "chip"), pin);
    line.onclick = () => choose(row);
    return line;
  });
  if (!made.length) made.push(element("li", t("Press Enter to ask the AI"), "none"));
  $("palette-list").replaceChildren(...made);
  $("palette-list").querySelector(".active")?.scrollIntoView({ block: "nearest" });
  renderTyping();
}

async function renderTyping() {
  const box = $("palette-text");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight}px`;
  const rest = completion();
  const ghost = $("palette-ghost");
  ghost.replaceChildren(element("span", box.value, "typed"), element("span", rest));
  const asked = ++previewing;
  const line = lastLine().trim();
  const mode = line && !line.startsWith("/") ? await api.preview(line) : "";
  if (asked !== previewing) return; // typing has moved on
  const chip = $("palette-mode");
  chip.hidden = !mode;
  chip.textContent = t(mode === "instant" ? "Instant" : "AI");
  chip.className = `chip ${mode === "instant" ? "good" : ""}`;
}

function togglePin(text) {
  const pinned = stored("pinned-commands");
  store("pinned-commands", pinned.includes(text) ? pinned.filter((t) => t !== text) : [...pinned, text]);
  renderPalette();
}

// Put a command in the box. A blank in it is selected, ready to be typed over.
function fillCommand(text) {
  const box = $("palette-text");
  const before = box.value.split("\n").slice(0, -1).map((line) => `${line}\n`).join("");
  const start = text.indexOf("{");
  box.value = before + bare(text);
  box.focus();
  if (start >= 0) box.setSelectionRange(before.length + start, before.length + text.indexOf("}") - 1);
  else box.setSelectionRange(box.value.length, box.value.length);
  picked = -1;
  renderPalette();
}

function choose(row) {
  if (row.text.includes("{") || $("palette-text").value.includes("\n")) fillCommand(row.text);
  else run(row.text);
}

async function openPalette(text = "") {
  if (state?.phase !== "ready" || $("confirm").open || $("palette").open) return;
  ready = (await api.library()) || [];
  group = "All";
  picked = -1;
  $("palette-text").value = text;
  $("palette").showModal();
  renderGroups();
  renderPalette();
  $("palette-text").focus();
}

function run(text) {
  const lines = text.split("\n").map((line) => line.trim()).filter((line) => line && line !== "/");
  if (!lines.length) return;
  $("palette").close();
  show("home");
  lines.forEach(send);
}

$("open-palette").onclick = () => openPalette();
$("palette-text").oninput = () => {
  picked = -1;
  renderPalette();
};
$("palette-text").onkeydown = (event) => {
  const box = $("palette-text");
  if (event.isComposing) return;
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    const step = event.key === "ArrowDown" ? 1 : -1;
    const places = rows.length + 1; // the extra one is the typed text itself
    picked = ((picked + 1 + step + places) % places) - 1;
    renderPalette();
  } else if (event.key === "Tab") {
    event.preventDefault();
    const rest = completion();
    if (picked >= 0) fillCommand(rows[picked].text);
    else if (rest) fillCommand(lastLine() + rest);
    else if (rows.length) fillCommand(rows[0].text);
  } else if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    if (picked >= 0) choose(rows[picked]);
    else if (lastLine().startsWith("/") && rows.length) fillCommand(rows[0].text);
    else run(box.value);
  } else if ((event.ctrlKey || event.metaKey) && event.code === "KeyD") {
    event.preventDefault();
    const text = picked >= 0 ? rows[picked].text : lastLine().trim();
    if (text) togglePin(text);
  }
};
$("palette-form").onsubmit = (event) => {
  event.preventDefault();
  run($("palette-text").value);
};
$("palette").onclick = (event) => {
  if (event.target === $("palette")) $("palette").close(); // a click beside the panel
};
