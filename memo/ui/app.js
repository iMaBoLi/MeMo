"use strict";

const $ = (id) => document.getElementById(id);
const gigabytes = (bytes) =>
  bytes > 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.ceil(bytes / 1e6)} MB`;
const STATUS = {
  setup: "Setup",
  downloading: "Downloading…",
  loading: "Loading the models…",
  ready: "Ready",
  error: "Needs attention",
};

// Why a step on the screen counts as critical (see memo/tools/risk.py).
const REASONS = {
  target: "What it would click can delete, pay, send or install.",
  element: "The button under the pointer can delete, pay, send or install.",
  window: "This window is sensitive: money, passwords, disks, installing or deleting.",
  keys: "These keys can delete or start programs.",
  terminal: "A terminal or the Run window runs whatever is typed.",
  unknown_window: "I cannot tell which window would receive the typing.",
  command: "The text is a command that can destroy data.",
  card: "The text looks like a bank card number.",
  send: "This would send a message.",
};

let api = null;
let state = null;
let confirmId = null;
let working = false; // a command is being carried out
let view = "home";
let shownNeeds = "";

function item(list, text, kind = "") {
  const element = document.createElement("li");
  element.textContent = text;
  element.className = kind;
  element.dir = "auto";
  list.append(element);
  return element;
}

const say = (text, kind) => item($("log"), text, kind).scrollIntoView({ block: "nearest" });
const readable = (tool) => tool.replaceAll("_", " ");

function handle(event) {
  if (event.kind === "busy") working = true;
  else if (["reply", "error", "stopped", "idle"].includes(event.kind)) working = false;

  if (event.kind === "partial") $("caption").textContent = event.text;
  else if (["transcript", "idle", "stopped", "error"].includes(event.kind)) $("caption").textContent = "";

  if (event.kind === "transcript") say(event.text, "you");
  else if (event.kind === "reply" || event.kind === "done") say(event.text, "reply");
  else if (event.kind === "error") say(event.text, "error");
  else if (event.kind === "reminder") {
    show("home");
    say(`Reminder: ${event.text}`, "reminder");
  }
  else if (event.kind === "stopped") say("Stopped.", "action");
  else if (event.kind === "action") {
    say(`${readable(event.tool)} ${Object.values(event.args).flat().join(" ").slice(0, 80)}`, "action");
  } else if (event.kind === "confirm") {
    confirmId = event.id;
    $("confirm-title").textContent = `Allow ${readable(event.tool)}?`;
    const critical = event.risk === "high";
    $("confirm-risk").textContent = critical ? "Critical action" : `${event.risk} risk`;
    $("confirm").classList.toggle("critical", critical);
    const persian = state.settings.language === "Persian";
    const [yes, no, confirm] = persian ? ["بله", "نه", "تأیید"] : ["yes", "no", "confirm"];
    let how = `Say «${yes}» or «${no}», or choose:`;
    if (critical) {
      how = state.prefs.CRITICAL_CONFIRM === "click"
        ? `Only a click on Approve allows this. Say «${no}» to cancel.`
        : `A simple yes is not enough: say «${confirm}» or click Approve. Say «${no}» to cancel.`;
    }
    $("confirm-how").textContent = how;
    $("confirm-why").textContent = REASONS[event.reason] || "";
    $("confirm-why").hidden = !REASONS[event.reason];
    $("confirm-args").textContent = JSON.stringify(event.args, null, 2);
    $("confirm").showModal();
  } else if (event.kind === "imported") {
    $("import-result").textContent = event.text;
    $("import-result").className = event.ok ? "good" : "error";
    if (view === "models") showModels();
  } else if (event.kind === "fetched") {
    $("fetch-result").textContent = event.text;
    $("fetch-result").className = event.ok ? "good" : "error";
    if (view === "models") showModels();
  } else if (event.kind === "models_changed") {
    picksFor = "";
    if (view === "models") showModels();
  } else if (event.kind === "confirm_closed" && event.id === confirmId) $("confirm").close();
}

function renderOrb() {
  const orb = $("orb");
  orb.classList.toggle("off", !state.listening);
  orb.classList.toggle("thinking", working);
  orb.style.setProperty("--level", Math.min(1, state.level * 12).toFixed(2));
  const wake = state.prefs.WAKE_WORD === "on";
  const name = state.prefs.WAKE_NAME;
  const waiting = wake && !state.awake;
  orb.classList.toggle("asleep", state.listening && waiting && !working);
  let title = state.awake && wake ? "I'm listening" : "Listening";
  let hint = "Just speak";
  if (waiting) [title, hint] = ["Waiting for my name", `Say «${name.split(/[,،]/)[0].trim()}»`];
  if (!state.listening) [title, hint] = ["Microphone off", "Click the circle to turn it on"];
  $("orb-title").textContent = working ? "Working…" : title;
  $("orb-hint").textContent = hint;
}

function renderImport() {
  const bar = $("import-progress");
  bar.hidden = !state.importing;
  for (const button of document.querySelectorAll("[data-import]")) {
    button.disabled = Boolean(state.importing);
  }
  if (!state.importing) return;
  const [done, total] = state.importing;
  if (total) bar.value = done / total;
  else bar.removeAttribute("value");
  $("import-result").textContent = "Importing…";
  $("import-result").className = "muted";
}

let listed = []; // every model, as last asked for
let picksFor = ""; // what the first screen's lists were filled for

async function showPicks() {
  const found = await api.models();
  if (!found) return;
  listed = found.models;
  for (const kind of ["llm", "stt"]) {
    const options = listed.filter((model) => model.kind === kind).map((model) => {
      const marks = [model.installed ? "downloaded" : gigabytes(model.size)];
      if (model.recommended) marks.push("recommended");
      if (!model.fits) marks.push("too heavy");
      const chosen = model.id === state.settings[kind === "llm" ? "model" : "speech"];
      return new Option(`${model.title} (${marks.join(", ")})`, model.id, chosen, chosen);
    });
    $(`pick-${kind}`).replaceChildren(...options);
  }
}

function renderPicks(busy) {
  const { ai, model, speech, language } = state.settings;
  $("picks").hidden = busy || ai !== "local";
  const wanted = [state.phase, model, speech, language].join();
  if ($("picks").hidden || wanted === picksFor) return;
  picksFor = wanted;
  languageOptions($("pick-language"));
  showPicks();
}

function renderFetch() {
  const fetch = state.fetch;
  $("fetching").hidden = !fetch;
  if (!fetch) return;
  const model = listed.find((entry) => entry.id === fetch.id);
  $("fetch-title").textContent = `Downloading ${model ? model.title : "a model"}`;
  $("fetch-progress").value = Math.min(1, fetch.done / fetch.total);
  $("fetch-text").textContent = `${gigabytes(fetch.done)} of ${gigabytes(fetch.total)}`;
}

function render() {
  const { phase } = state;
  document.body.dataset.phase = phase;
  applyLook();
  applyLanguage();
  $("status").textContent = STATUS[phase];
  $("open-palette").hidden = phase !== "ready";
  $("setup").hidden = phase === "ready";
  $("home").hidden = phase !== "ready";
  $("error").textContent = state.error;
  const busy = phase === "downloading" || phase === "loading";
  $("install").hidden = busy;
  $("install").textContent = state.needs.length ? "Download and start" : "Start";
  $("choose").hidden = busy || state.settings.ai !== "local";
  renderPicks(busy || phase === "ready");
  // Rebuilt only on a change, so the list animates in once, not on every update.
  const needs = JSON.stringify(state.needs);
  if (needs !== shownNeeds) {
    shownNeeds = needs;
    $("needs").replaceChildren();
    for (const need of state.needs) item($("needs"), `${need.name}: ${gigabytes(need.size)}`);
  }
  $("progress").hidden = !busy;
  if (phase === "downloading" && state.total) {
    $("progress").value = Math.min(1, state.done / state.total);
    $("progress-text").textContent = `${gigabytes(state.done)} of ${gigabytes(state.total)}`;
  } else {
    $("progress").removeAttribute("value");
    $("progress-text").textContent = phase === "loading" ? "This can take a minute." : "";
  }
  state.events.forEach(handle);
  $("resume").hidden = !state.resumable || working;
  renderImport();
  renderFetch();
  renderOrb();
}

async function poll() {
  let onScreen = true;
  try {
    state = await api.poll();
    onScreen = state.visible && !document.hidden;
    document.body.classList.toggle("hidden-window", !onScreen);
    render();
  } finally {
    // Out of sight there is nothing to animate, so ask much less often.
    setTimeout(poll, onScreen ? 200 : 1000);
  }
}

// The window is English; what is offered to say or type follows the spoken language.
let shownLanguage = "";

async function applyLanguage() {
  const { language } = state.settings;
  if (language === shownLanguage || !api.library) return;
  shownLanguage = language;
  const persian = language === "Persian";
  for (const option of document.querySelectorAll('[data-pref="CRITICAL_CONFIRM"] [value="voice"]')) {
    option.textContent = `Click, or say «${persian ? "تأیید" : "confirm"}»`;
  }
  const titles = ["Open Chrome", "Set the volume", "Open YouTube", "What time is it"];
  const entries = (await api.library()) || [];
  $("empty").querySelector(".suggestions").replaceChildren(...titles.flatMap((title) => {
    const entry = entries.find((one) => one.title === title);
    if (!entry) return [];
    const button = element("button", bare(phrase(entry)));
    button.dir = "auto";
    button.onclick = () => api.command(button.textContent);
    return [button];
  }));
}

function languageOptions(select) {
  const { language, languages } = state.settings;
  const names = languages.includes(language) ? languages : [language, ...languages];
  select.replaceChildren(...names.map((name) => new Option(name, name, false, name === language)));
}

// Appearance follows the saved choices; "system" follows the operating system.
const darkSystem = window.matchMedia("(prefers-color-scheme: dark)");
let shownLook = "";

function applyLook() {
  const { THEME, ACCENT, TEXT_SIZE, ANIMATIONS } = state.prefs;
  const theme = THEME === "system" ? (darkSystem.matches ? "dark" : "light") : THEME;
  const look = [theme, ACCENT, TEXT_SIZE, ANIMATIONS].join();
  if (look === shownLook) return;
  shownLook = look;
  Object.assign(document.body.dataset, {
    theme, accent: ACCENT, size: TEXT_SIZE, motion: ANIMATIONS,
  });
}

function showPreferences() {
  for (const control of document.querySelectorAll("[data-pref]")) {
    const value = state.prefs[control.dataset.pref];
    if (control.type === "checkbox") control.checked = value === "on";
    else control.value = value;
  }
  for (const button of document.querySelectorAll("[data-swatches] button")) {
    button.classList.toggle("active", state.prefs.ACCENT === button.dataset.value);
  }
}

async function setPreference(name, value) {
  state.prefs[name] = value;
  applyLook();
  showPreferences();
  await api.set_preference(name, value);
}

async function fillSettings() {
  const about = await api.environment();
  if (about) {
    $("microphones").replaceChildren(new Option("System default", ""),
      ...about.microphones.map((name) => new Option(name, name)));
    if (about.monitors.length) {
      $("monitors").replaceChildren(...about.monitors.map((size, index) =>
        new Option(`Monitor ${index + 1} (${size})`, String(index + 1))));
    }
    for (const row of document.querySelectorAll(".windows-only")) row.hidden = !about.autostart;
    $("version").textContent = about.version;
    $("data-path").textContent = about.data;
  }
  showPreferences();
  const form = $("settings-form").elements;
  form.MEMO_AI.value = state.settings.ai;
  languageOptions(form.MEMO_LANGUAGE);
  form.LOCAL_GPU.value = state.settings.gpu;
  form.LLM_API_KEY.value = "";
  form.LLM_API_KEY.placeholder = state.settings.keys ? `${state.settings.keys} saved` : "";
}

let actions = [];

function emptyRow(text) {
  const row = document.createElement("li");
  row.className = "muted";
  row.textContent = text;
  return row;
}

function renderHistory() {
  const wanted = $("history-search").value.trim().toLowerCase();
  const rows = actions.map((entry) => {
    const detail = Object.values(entry.args).flat().join(" ");
    const row = element("li", "", "");
    const what = element("div", "", "grow");
    what.append(element("b", readable(entry.tool)), element("small", detail.slice(0, 160)));
    what.dir = "auto";
    const when = new Date(entry.time).toLocaleString();
    row.append(what, element("span", entry.outcome, `chip ${entry.outcome}`), element("small", when));
    return [`${entry.tool} ${detail}`.toLowerCase(), row];
  }).filter(([text]) => text.includes(wanted)).map(([, row]) => row);
  $("history").replaceChildren(...(rows.length ? rows : [emptyRow("No actions yet.")]));
}

async function showHistory() {
  actions = (await api.history()) || [];
  renderHistory();
}

async function showFacts() {
  const facts = (await api.facts()) || [];
  const rows = facts.map((fact, index) => {
    const row = element("li", "");
    const text = element("div", fact, "grow");
    text.dir = "auto";
    const remove = element("button", "Forget", "small danger");
    remove.onclick = async () => {
      await api.delete_fact(index + 1);
      showFacts();
    };
    row.append(text, remove);
    return row;
  });
  $("facts").replaceChildren(...(rows.length ? rows : [emptyRow("Nothing remembered yet.")]));
}

const LEVELS = [["normal", "Normal"], ["ask", "Ask"], ["off", "Off"]];

async function setPermission(groups, level) {
  for (const group of groups) await api.set_permission(group, level);
  showPermissions();
}

async function showPermissions() {
  const groups = (await api.permissions()) || [];
  const rows = groups.map((group) => {
    const row = element("div", "", "row");
    const label = element("span", group.title);
    label.append(element("small", group.description));
    const choice = element("div", "", "segmented");
    for (const [level, text] of LEVELS) {
      const button = element("button", text, group.level === level ? `active ${level}` : "");
      button.setAttribute("aria-pressed", String(group.level === level));
      button.onclick = () => setPermission([group.id], level);
      choice.append(button);
    }
    row.append(label, choice);
    return row;
  });
  $("permissions").replaceChildren(...rows);
  for (const button of document.querySelectorAll("[data-all]")) {
    button.onclick = () => setPermission(groups.map((group) => group.id), button.dataset.all);
  }
}

function element(tag, text, className = "") {
  const made = document.createElement(tag);
  made.textContent = text;
  made.className = className;
  return made;
}

function modelCard(model, busy) {
  const card = element("article", "", `card model${model.selected ? " selected" : ""}`);
  const tags = element("div", "", "tags");
  if (model.recommended) tags.append(element("span", "Recommended", "chip good"));
  if (model.selected) tags.append(element("span", "In use", "chip"));
  if (model.installed && !model.selected) tags.append(element("span", "Downloaded", "chip good"));
  if (model.custom) tags.append(element("span", "Added by you", "chip"));
  if (!model.fits) tags.append(element("span", "Too heavy for this computer", "chip bad"));
  const facts = `${gigabytes(model.size)} download · ${model.ram} GB memory or more`;
  const fetching = state.fetch?.id === model.id;
  const actions = element("div", "", "model-actions");
  const action = (label, kind, disabled, run) => {
    const button = element("button", label, kind);
    button.disabled = disabled;
    button.onclick = run;
    actions.append(button);
  };
  const use = async () => {
    await api.use(model.id);
    show("home");
  };
  if (!(model.selected && model.installed)) {
    action(model.installed ? "Use" : "Download and use", model.recommended ? "primary" : "",
      busy || fetching, use);
  }
  if (!model.installed) {
    action(fetching ? "Downloading…" : "Download", "", busy || Boolean(state.fetch), async () => {
      $("fetch-result").textContent = "";
      await api.fetch(model.id);
      setTimeout(showModels, 400);
    });
  }
  const inUse = model.selected && state.phase !== "setup";
  if ((model.installed || model.custom) && !inUse) {
    action(model.installed ? "Delete" : "Remove", "danger", busy || fetching, async () => {
      if (window.confirm(`Delete ${model.title} from this computer?`)) await api.delete_model(model.id);
    });
  }
  card.append(element("h3", model.title), tags, element("p", model.note),
    element("p", facts, "muted"), actions);
  return card;
}

async function showModels() {
  const found = await api.models();
  if (!found) return;
  const { ram, cores, gpu, vram, disk } = found.hardware;
  $("hardware").textContent = `This computer: ${ram} GB memory · ${cores} processor cores · ` +
    `${gpu ? `${gpu} (${vram} GB)` : "no supported graphics card detected"} · ${disk} GB free disk`;
  listed = found.models;
  const busy = state.phase === "downloading" || state.phase === "loading";
  $("reason").textContent = found.reason;
  $("use-best").disabled = busy || found.best_in_use;
  $("use-best").textContent = found.best_in_use ? "Already in use" : "Use the recommended models";
  for (const kind of ["llm", "stt"]) {
    const cards = found.models.filter((model) => model.kind === kind).map((m) => modelCard(m, busy));
    $(`models-${kind}`).replaceChildren(...cards);
  }
}

function show(name) {
  view = name;
  for (const button of document.querySelectorAll("nav button")) {
    button.classList.toggle("active", button.dataset.view === name);
    if (button.dataset.view === name) $("title").textContent = button.textContent.trim();
  }
  for (const section of document.querySelectorAll(".view")) {
    section.hidden = section.id !== `view-${name}`;
  }
  if (!state) return;
  const load = { settings: fillSettings, models: showModels, history: showHistory, memory: showFacts,
    permissions: showPermissions };
  load[name]?.();
}

function answer(approved) {
  api.answer(confirmId, approved);
  $("confirm").close();
}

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

function send(text) {
  api.command(text);
  store("recent-commands", [text, ...stored("recent-commands").filter((t) => t !== text)].slice(0, RECENT));
}

const phrase = (entry) => (state.settings.language === "Persian" ? entry.persian : entry.english);
const bare = (text) => text.replace(/[{}]/g, "");
const simple = (text) => bare(text).toLowerCase().replaceAll("\u200c", " ");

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
  const byPhrase = new Map(ready.map((entry) => [bare(phrase(entry)), entry]));
  const own = (text, kind) => ({
    text, group: kind, icon: byPhrase.get(text)?.icon || (kind === "Pinned" ? "i-star" : "i-history"),
    title: byPhrase.get(text)?.title || "",
  });
  const all = [
    ...pinned.map((text) => own(text, "Pinned")),
    ...recent.filter((text) => !pinned.includes(text)).map((text) => own(text, "Recent")),
    ...ready.map((entry) => ({ ...entry, text: phrase(entry) }))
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
    const button = element("button", name, name === group ? "active" : "");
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

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#${name}`);
  svg.append(use);
  return svg;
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
    words.append(element("bdi", bare(row.text)), element("small", row.title));
    const pin = element("button", "", `pin${pinned.includes(row.text) ? " on" : ""}`);
    pin.type = "button";
    pin.title = "Pin (Ctrl D)";
    pin.append(icon("i-star"));
    pin.onclick = (event) => {
      event.stopPropagation();
      togglePin(row.text);
    };
    line.append(icon(row.icon), words, element("span", row.group, "chip"), pin);
    line.onclick = () => choose(row);
    return line;
  });
  if (!made.length) made.push(element("li", "Press Enter to ask the AI", "none"));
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
  chip.textContent = mode === "instant" ? "Instant" : "AI";
  chip.className = `chip ${mode === "instant" ? "good" : ""}`;
}

function togglePin(text) {
  const pinned = stored("pinned-commands");
  store("pinned-commands", pinned.includes(text) ? pinned.filter((t) => t !== text) : [...pinned, text]);
  renderPalette();
}

// Put a command in the box. A blank in it is selected, ready to be typed over.
function fill(text) {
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
  if (row.text.includes("{") || $("palette-text").value.includes("\n")) fill(row.text);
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
    if (picked >= 0) fill(rows[picked].text);
    else if (rest) fill(lastLine() + rest);
    else if (rows.length) fill(rows[0].text);
  } else if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    if (picked >= 0) choose(rows[picked]);
    else if (lastLine().startsWith("/") && rows.length) fill(rows[0].text);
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
$("text").oninput = () => {
  if ($("text").value !== "/") return;
  $("text").value = "";
  openPalette("/");
};
document.addEventListener("keydown", (event) => {
  // event.code, so the shortcut also works with a Persian keyboard layout.
  if ((event.ctrlKey || event.metaKey) && event.code === "KeyK") {
    event.preventDefault();
    $("palette").open ? $("palette").close() : openPalette();
  }
});

for (const button of document.querySelectorAll("nav button")) {
  button.onclick = () => show(button.dataset.view);
}
for (const button of document.querySelectorAll("[data-quick]")) {
  button.onclick = () => api.quick(button.dataset.quick);
}
for (const button of document.querySelectorAll("[data-import]")) {
  button.onclick = () => api.import_models(button.dataset.import === "folder");
}
$("use-best").onclick = async () => {
  await api.use_recommended();
  show("home");
};
$("choose").onclick = () => show("models");
for (const list of [$("pick-llm"), $("pick-stt")]) {
  list.onchange = () => api.choose($("pick-llm").value, $("pick-stt").value);
}
$("pick-language").onchange = () =>
  api.choose($("pick-llm").value, $("pick-stt").value, $("pick-language").value);
$("fetch-cancel").onclick = () => api.cancel_fetch();
$("add-model").onsubmit = async (event) => {
  event.preventDefault();
  const repo = $("add-repo").value.trim();
  if (!repo) return;
  $("add-result").textContent = "Looking it up…";
  $("add-result").textContent = await api.add_model(repo);
  $("add-repo").value = "";
  picksFor = "";
  showModels();
};
$("install").onclick = () => api.install();
$("approve").onclick = () => answer(true);
$("deny").onclick = () => answer(false);
$("confirm").oncancel = () => api.answer(confirmId, false);
$("orb").onclick = () => api.listen(!state.listening);
$("stop").onclick = () => api.stop();
$("resume").onclick = () => api.resume();
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (text) send(text);
  $("text").value = "";
};
for (const control of document.querySelectorAll("[data-pref]")) {
  control.onchange = () => {
    const value = control.type === "checkbox" ? (control.checked ? "on" : "off") : control.value;
    setPreference(control.dataset.pref, value);
  };
}
for (const button of document.querySelectorAll("[data-swatches] button")) {
  button.onclick = () => setPreference(button.parentElement.dataset.swatches, button.dataset.value);
}
$("clear").onclick = () => {
  api.new_conversation();
  $("log").replaceChildren();
};
$("copy").onclick = () => {
  const text = [...$("log").children].map((line) => line.textContent).join("\n");
  navigator.clipboard?.writeText(text);
};
$("history-search").oninput = renderHistory;
$("history-clear").onclick = async () => {
  if (!window.confirm("Delete the whole action history?")) return;
  await api.clear_history();
  showHistory();
};
$("memory-add").onsubmit = async (event) => {
  event.preventDefault();
  const text = $("memory-text").value.trim();
  if (!text) return;
  await api.add_fact(text);
  $("memory-text").value = "";
  showFacts();
};
$("settings-export").onclick = async () => {
  $("settings-result").textContent = await api.export_settings();
};
$("settings-load").onclick = async () => {
  const result = await api.load_settings_file();
  $("settings-result").textContent = result;
  // Give the restart a moment, then show the loaded choices.
  if (result) setTimeout(fillSettings, 600);
};
$("open-commands").onclick = () => api.open_commands_file();
$("open-data").onclick = () => api.open_data_folder();
darkSystem.onchange = () => state && applyLook();
$("settings-form").onsubmit = async (event) => {
  event.preventDefault();
  await api.save(Object.fromEntries(new FormData($("settings-form"))));
  show("home");
};

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  poll();
});
