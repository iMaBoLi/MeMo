"use strict";

const $ = (id) => document.getElementById(id);
// Isolated left to right, so "6.6 GB" keeps its order inside Persian text.
const gigabytes = (bytes) =>
  `\u2066${bytes > 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.ceil(bytes / 1e6)} MB`}\u2069`;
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
let steps = 0; // actions taken for the command being carried out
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

// The window's own clipboard is refused in some places, so the program does the copying.
async function copyText(text) {
  if (await api.clipboard_write(text)) toast("Copied.", "good");
}

// Text between ``` marks is shown as a block of code.
function fill(body, text) {
  const parts = text.split(/```[\w+-]*\n?/);
  body.replaceChildren(...parts.map((part, index) =>
    index % 2 ? element("pre", part.replace(/\n$/, "")) : document.createTextNode(part)));
}

function tool(icon, title, act) {
  const button = element("button", "", "small icon");
  button.type = "button";
  button.title = t(title);
  button.setAttribute("aria-label", t(title));
  button.innerHTML = `<svg><use href="#i-${icon}"/></svg>`; // our own fixed icon names
  button.onclick = act;
  return button;
}

// Follow the conversation, unless the user has scrolled up to read.
const atEnd = () => $("log").scrollHeight - $("log").scrollTop - $("log").clientHeight < 60;

function say(text, kind) {
  const follow = atEnd() || kind === "you";
  const line = item($("log"), "", kind);
  const body = element("div", "", "body");
  body.dir = "auto";
  line.raw = text;
  fill(body, text);
  line.append(body);
  if (kind !== "action") {
    const tools = element("div", "", "tools");
    tools.append(tool("copy", "Copy", () => copyText(line.raw)));
    if (kind === "you") {
      tools.append(tool("edit", "Edit and send again", () => setComposer(line.raw)),
        tool("repeat", "Send again", () => send(line.raw)));
    }
    line.append(tools);
  }
  if (follow) line.scrollIntoView({ block: "nearest" });
  return line;
}

// The answer while it is still being written.
let writing = null;
function write(piece) {
  const follow = atEnd();
  writing ||= say("", "reply");
  writing.raw += piece;
  fill(writing.firstChild, writing.raw);
  if (follow) writing.scrollIntoView({ block: "end" });
}

// A short notice in the corner, for what happens away from the page being looked at.
const TOASTS = 4;
function toast(text, kind = "") {
  const note = element("div", t(text), `toast ${kind}`);
  note.dir = "auto";
  note.setAttribute("role", kind === "error" ? "alert" : "status");
  note.onclick = () => note.remove();
  $("toasts").append(note);
  while ($("toasts").children.length > TOASTS) $("toasts").firstChild.remove();
  setTimeout(() => note.remove(), kind === "error" ? 8000 : 4500);
}

// window.confirm() cannot be styled or translated, so questions use our own dialog.
function ask(question) {
  const dialog = $("ask");
  $("ask-text").textContent = question;
  dialog.returnValue = "";
  dialog.showModal();
  $("ask-no").focus();
  return new Promise((done) => {
    dialog.addEventListener("close", () => done(dialog.returnValue === "yes"), { once: true });
  });
}
const readable = (tool) => tool.replaceAll("_", " ");

// What is being done right now, and how far along it is.
function showTask(tool) {
  $("task").hidden = false;
  $("task-text").textContent = tool
    ? t("Step {number}: {tool}", { number: steps, tool: t(readable(tool)) })
    : t("Thinking…");
}

function showFocus(event) {
  const state = event.state;
  document.body.classList.toggle("focused", Boolean(state && event.quiet));
  $("focus-bar").hidden = !state;
  if (!state) return;
  const minutes = String(Math.floor(state.left / 60)).padStart(2, "0");
  const seconds = String(state.left % 60).padStart(2, "0");
  $("focus-task").textContent = state.task;
  $("focus-left").textContent = `${minutes}:${seconds}`;
  $("focus-done").value = 1 - state.left / state.total;
}

// The orb answers a finished or failed command with a short movement of its own.
let flashTimer = 0;
function flashOrb(kind) {
  clearTimeout(flashTimer);
  $("home").dataset.flash = kind;
  flashTimer = setTimeout(() => delete $("home").dataset.flash, 1200);
}

function handle(event) {
  if (event.kind === "delta") return write(event.text);
  if (writing && ["reply", "action", "error", "stopped", "transcript"].includes(event.kind)) {
    // The finished reply replaces what was streamed; words before an action stay.
    if (event.kind === "reply") writing.remove();
    writing = null;
  }
  if (event.kind === "reply" || event.kind === "done") flashOrb("success");
  else if (event.kind === "error") flashOrb("error");
  if (event.kind === "focus") return showFocus(event);
  if (["reply", "done", "error"].includes(event.kind) && view !== "home") {
    toast(event.text, event.kind === "error" ? "error" : "good");
  } else if (event.kind === "reminder") toast(t("Reminder: {text}", { text: t(event.text) }), "reminder");
  else if (["imported", "fetched"].includes(event.kind)) toast(event.text, event.ok ? "good" : "error");
  if (["action", "reply", "error", "stopped"].includes(event.kind)) dashboardDue = true;

  if (event.kind === "busy") {
    working = true;
    steps = 0;
    showTask("");
  } else if (event.kind === "action") {
    steps += 1;
    showTask(event.tool);
  } else if (["reply", "error", "stopped", "idle"].includes(event.kind)) $("task").hidden = true;

  if (event.kind === "busy") working = true;
  else if (["reply", "error", "stopped", "idle"].includes(event.kind)) working = false;

  if (event.kind === "partial") $("caption").textContent = event.text;
  else if (["transcript", "idle", "stopped", "error"].includes(event.kind)) $("caption").textContent = "";

  if (event.kind === "transcript") say(event.text, "you");
  else if (event.kind === "reply" || event.kind === "done") say(event.text, "reply");
  else if (event.kind === "error") say(t(event.text), "error");
  else if (event.kind === "reminder") {
    show("home");
    say(t("Reminder: {text}", { text: t(event.text) }), "reminder");
  }
  else if (event.kind === "stopped") say(t("Stopped."), "action");
  else if (event.kind === "action") {
    say(`${readable(event.tool)} ${Object.values(event.args).flat().join(" ").slice(0, 80)}`, "action");
  } else if (event.kind === "confirm") {
    confirmId = event.id;
    $("confirm-title").textContent = t("Allow {tool}?", { tool: t(readable(event.tool)) });
    const critical = event.risk === "high";
    $("confirm-risk").textContent = t(critical ? "Critical action" : `${event.risk} risk`);
    $("confirm").classList.toggle("critical", critical);
    const persian = state.settings.language === "Persian";
    const [yes, no, confirm] = persian ? ["بله", "نه", "تأیید"] : ["yes", "no", "confirm"];
    let how = t("Say «{yes}» or «{no}», or choose:", { yes, no });
    if (critical) {
      how = state.prefs.CRITICAL_CONFIRM === "click"
        ? t("Only a click on Approve allows this. Say «{no}» to cancel.", { no })
        : t("A simple yes is not enough: say «{confirm}» or click Approve. Say «{no}» to cancel.",
          { confirm, no });
    }
    $("confirm-how").textContent = how;
    $("confirm-permission").textContent =
      t("Permission: {name}", { name: t(event.permission || "") });
    $("confirm-permission").hidden = !event.permission;
    $("confirm-why").textContent = t(REASONS[event.reason] || "");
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
  const level = Math.min(1, state.level * 12);
  orb.style.setProperty("--level", level.toFixed(2));
  $("wave").style.setProperty("--level", level.toFixed(2));
  $("mic-level").style.transform = `scaleX(${level.toFixed(2)})`;
  const wake = state.prefs.WAKE_WORD === "on";
  const name = state.prefs.WAKE_NAME;
  const waiting = wake && !state.awake;
  orb.classList.toggle("asleep", state.listening && waiting && !working);
  let title = state.awake && wake ? "I'm listening" : "Listening";
  let hint = t("Just speak");
  if (waiting) {
    title = "Waiting for my name";
    hint = t("Say «{name}»", { name: name.split(/[,،]/)[0].trim() });
  }
  if (!state.listening) [title, hint] = ["Microphone off", t("Click the circle to turn it on")];
  const hearing = state.listening && level > 0.12 && !working;
  const activity = $("confirm").open ? "waiting" : working ? "working" : hearing ? "hearing" : state.listening ? "idle" : "off";
  $("home").dataset.activity = activity;
  setText($("orb-title"), t(working ? "Working…" : title));
  setText($("orb-hint"), hint);
  setText($("tile-mic"), t(state.listening ? "On" : "Off"));
  const now = { waiting: "Waiting for approval", working: "Working…", hearing: "Hearing you", idle: "Ready", off: "Ready" };
  setText($("tile-state"), t(now[activity]));
}

// Writing the same text again would still cost a layout.
function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

// The Home page's figures: asked for every few seconds, and after something happens.
const DASHBOARD_EVERY = 3000;
let dashboardDue = true;
let dashboardAsked = 0;

async function refreshDashboard() {
  if (view !== "home" || state.phase !== "ready" || !api.dashboard) return;
  if (!dashboardDue && Date.now() - dashboardAsked < DASHBOARD_EVERY) return;
  dashboardDue = false;
  dashboardAsked = Date.now();
  const found = await api.dashboard();
  if (!found) return;
  $("tile-model").classList.remove("skeleton");
  $("tile-model").textContent = found.model;
  $("tile-speech").textContent = found.speech;
  const { cpu, memory_used: used, memory_total: total, disk_free: disk } = found.resources;
  const gauge = (name, part, text) => {
    $(`${name}-bar`).style.transform = `scaleX(${part || 0})`;
    $(`${name}-bar`).classList.toggle("high", part > 0.85);
    $(`${name}-text`).textContent = text;
  };
  gauge("cpu", cpu === null ? 0 : cpu / 100, cpu === null ? "–" : `${cpu}%`);
  gauge("ram", total ? used / total : 0, total ? `${Math.round((used / total) * 100)}%` : "–");
  $("disk-text").textContent = disk ? t("{size} free disk", { size: gigabytes(disk) }) : "";
  const rows = found.recent.map((entry) => {
    const row = element("li", "", "");
    const what = element("div", "", "grow");
    what.append(element("b", t(readable(entry.tool))),
      element("small", Object.values(entry.args).flat().join(" ").slice(0, 60)));
    what.dir = "auto";
    row.append(element("i", "", `dot ${entry.outcome}`), what, element("small", clock(entry.time)));
    return row;
  });
  $("recent").replaceChildren(...(rows.length ? rows : [emptyRow(t("No actions yet."))]));
}

const locale = () => (state?.prefs.UI_LANGUAGE === "fa" ? "fa-IR" : undefined);
const clock = (time) =>
  new Date(time).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });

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
  setText($("import-result"), t("Importing…"));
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
  $("fetch-title").textContent = model
    ? t("Downloading {name}", { name: model.title }) : t("Downloading a model");
  $("fetch-progress").value = Math.min(1, fetch.done / fetch.total);
  $("fetch-text").textContent =
    t("{done} of {total}", { done: gigabytes(fetch.done), total: gigabytes(fetch.total) });
}

function render() {
  const { phase } = state;
  document.body.dataset.phase = phase;
  applyLook();
  applyLanguage();
  setText($("status"), t(STATUS[phase]));
  $("open-palette").hidden = phase !== "ready";
  $("setup").hidden = phase === "ready";
  $("home").hidden = phase !== "ready";
  setText($("error"), t(state.error));
  const busy = phase === "downloading" || phase === "loading";
  $("install").hidden = busy;
  setText($("install"), t(state.needs.length ? "Download and start" : "Start"));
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
    setText($("progress-text"),
      t("{done} of {total}", { done: gigabytes(state.done), total: gigabytes(state.total) }));
  } else {
    $("progress").removeAttribute("value");
    setText($("progress-text"), phase === "loading" ? t("This can take a minute.") : "");
  }
  state.events.forEach(handle);
  $("resume").hidden = !state.resumable || working;
  renderImport();
  renderFetch();
  renderOrb();
  refreshDashboard();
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
    option.textContent = t("Click, or say «{word}»", { word: persian ? "تأیید" : "confirm" });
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
let shownLook = "";

function applyLook() {
  const { SIDEBAR, UI_LANGUAGE } = state.prefs;
  const system = darkSystem.matches;
  const look = [JSON.stringify(state.prefs), JSON.stringify(state.look), system].join();
  if (look === shownLook) return;
  shownLook = look;
  applyAppearance(state.prefs, state.look || {});
  document.body.dataset.sidebar = SIDEBAR;
  $("theme-toggle").querySelector("use")
    .setAttribute("href", document.body.dataset.theme === "dark" ? "#i-sun" : "#i-moon");
  setLanguage(UI_LANGUAGE);
  loadLanguage(UI_LANGUAGE);
}

// The files of the Localization studio add to and correct what is built in.
async function loadLanguage(code) {
  if (!api.ui_languages) return;
  const select = document.querySelector('[data-pref="UI_LANGUAGE"]');
  const found = (await api.ui_languages()) || [];
  select.replaceChildren(...found.map((one) => new Option(one.name, one.code)));
  select.value = code;
  if (code === "en") return;
  const table = await api.ui_language(code);
  if (table && state.prefs.UI_LANGUAGE === code) setLanguage(code, table);
}

function showPreferences() {
  for (const control of document.querySelectorAll("[data-pref]")) {
    const value = state.prefs[control.dataset.pref];
    if (control.type === "color") control.value = /^#[0-9a-f]{6}$/i.test(value) ? value : "#7c6cff";
    else if (control.type === "checkbox") control.checked = value === "on";
    else control.value = value;
  }
  for (const button of document.querySelectorAll("[data-swatches] button")) {
    button.classList.toggle("active", state.prefs.ACCENT === button.dataset.value);
  }
}

async function setPreference(name, value) {
  state.prefs[name] = value;
  applyLook();
  if (name === "UI_LANGUAGE") show(view); // lists and dates are written again
  showPreferences();
  await api.set_preference(name, value);
  if (name === "LOCAL_API") showApi();
}

async function showApi() {
  const info = await api.local_api();
  $("api-details").hidden = !info?.running;
  if (info?.running) $("api-address").textContent = `http://127.0.0.1:${info.port}`;
}

$("api-copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText((await api.local_api()).token);
    toast(t("Copied."), "good");
  } catch {
    toast(t("Could not copy."), "error");
  }
};
$("api-new").onclick = async () => {
  if (!(await ask(t("Make a new token? Programs using the old one stop working.")))) return;
  await api.new_api_token();
  toast(t("A new token was made."), "good");
};

async function fillSettings() {
  showApi();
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
let commands = [];
let changes = [];
let historyTab = "actions";

const CHANGES = { created: "New file", replaced: "Changed file", trashed: "Moved to trash" };

function changeRow(entry) {
  const row = element("li", "", "entry");
  const text = element("div", "", "grow");
  const path = element("small", entry.path);
  path.dir = "ltr";
  text.append(element("b", t(CHANGES[entry.kind])), path);
  const back = element("button", t("Undo"), "small");
  back.onclick = async () => {
    if (!(await ask(t("Undo this change?")))) return;
    const done = await api.undo(entry.id);
    toast(done.text, done.ok ? "good" : "error");
    showHistory();
  };
  row.append(text, element("small", clock(entry.time)), back);
  return row;
}

function emptyRow(text) {
  const row = document.createElement("li");
  row.className = "muted empty";
  row.textContent = text;
  return row;
}

const day = (time) => new Date(time).toLocaleDateString(locale(),
  { weekday: "long", day: "numeric", month: "long" });

// One entry of the timeline; a click on an action shows everything about it.
function actionRow(entry) {
  const row = element("li", "", "entry");
  const what = element("details", "", "grow");
  const head = element("summary", "");
  const detail = Object.values(entry.args).flat().join(" ");
  const title = element("div", "", "grow");
  title.dir = "auto";
  title.append(element("b", t(readable(entry.tool))), element("small", detail.slice(0, 160)));
  head.append(title, element("span", t(entry.outcome), `chip ${entry.outcome}`),
    element("small", clock(entry.time)));
  const full = element("pre", JSON.stringify(entry.args, null, 2));
  full.dir = "ltr";
  what.append(head, element("small", new Date(entry.time).toLocaleString(locale())), full);
  row.append(what);
  return row;
}

function commandRow(entry) {
  const row = element("li", "", "entry");
  const text = element("div", entry.text, "grow");
  text.dir = "auto";
  const again = element("button", t("Run again"), "small");
  again.disabled = state.phase !== "ready";
  again.onclick = () => {
    show("home");
    send(entry.text);
  };
  row.append(text, element("small", clock(entry.time)), again);
  return row;
}

function renderHistory() {
  const wanted = $("history-search").value.trim().toLowerCase();
  const outcome = $("history-filter").value;
  const acts = historyTab === "actions";
  $("history-filter").hidden = !acts;
  $("history-clear").hidden = historyTab === "changes";
  const list = { actions, commands, changes }[historyTab];
  const found = list.filter((entry) => {
    const text = acts
      ? `${entry.tool} ${t(readable(entry.tool))} ${Object.values(entry.args).flat().join(" ")}`
      : entry.text ?? entry.path;
    return text.toLowerCase().includes(wanted) && (!acts || !outcome || entry.outcome === outcome);
  });
  const rows = [];
  let last = "";
  for (const entry of found) {
    const date = day(entry.time);
    if (date !== last) rows.push(element("li", date, "day"));
    last = date;
    const make = { actions: actionRow, commands: commandRow, changes: changeRow }[historyTab];
    rows.push(make(entry));
  }
  const nothing = { actions: "No actions yet.", commands: "No commands yet.",
    changes: "No file changes to undo." }[historyTab];
  $("history").replaceChildren(...(rows.length ? rows : [emptyRow(t(nothing))]));
}

async function showHistory() {
  [actions, commands] = [(await api.history()) || [], (await api.command_history()) || []];
  changes = (await api.changes()) || [];
  renderHistory();
}

let facts = [];

function renderFacts() {
  const wanted = $("memory-search").value.trim().toLowerCase();
  $("memory-search").hidden = facts.length < 2;
  const rows = facts.flatMap((fact, index) => {
    if (!fact.toLowerCase().includes(wanted)) return [];
    const row = element("li", "", "card fact");
    const text = element("div", fact, "grow");
    text.dir = "auto";
    const remove = element("button", t("Forget"), "small danger");
    remove.onclick = async () => {
      if (!(await ask(t("Forget this?")))) return;
      await api.delete_fact(index + 1);
      showFacts();
    };
    row.append(element("span", String(index + 1), "number"), text, remove);
    return [row];
  });
  $("facts").replaceChildren(...(rows.length ? rows : [emptyRow(t("Nothing remembered yet."))]));
}

async function showFacts() {
  facts = (await api.facts()) || [];
  renderFacts();
}

function checkbox(checked, label, changed) {
  const box = element("input", "", "switch");
  box.type = "checkbox";
  box.checked = checked;
  box.setAttribute("aria-label", label);
  box.onchange = () => changed(box.checked);
  return box;
}

function deleteButton(remove) {
  const button = element("button", t("Delete"), "small danger");
  button.onclick = async () => {
    if (!(await ask(t("Delete this?")))) return;
    await remove();
    showTasks();
  };
  return button;
}

async function showTasks() {
  const [tasks, schedules] = [(await api.tasks()) || [], (await api.schedules()) || []];
  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local time
  const rows = tasks.map((task) => {
    const row = element("li", "", task.done ? "finished" : "");
    const text = element("div", "", "grow");
    const title = element("b", task.title);
    title.dir = "auto";
    const late = !task.done && task.due && task.due < today;
    const about = element("small", [t({ high: "High", normal: "Normal", low: "Low" }[task.priority]),
      task.due && new Date(`${task.due}T00:00`).toLocaleDateString(locale()),
      late && t("Overdue")].filter(Boolean).join(" · "), late ? "error" : "");
    text.append(title, about);
    row.append(checkbox(task.done, t("Done"), async (done) => {
      await api.change_task(task.id, done);
      showTasks();
    }), text, deleteButton(() => api.change_task(task.id)));
    row.dataset.priority = task.priority;
    return row;
  });
  $("tasks").replaceChildren(...(rows.length ? rows : [emptyRow(t("No tasks."))]));
  const planned = schedules.map((item) => {
    const row = element("li", "");
    const text = element("div", "", "grow");
    const command = element("b", item.command);
    command.dir = "auto";
    const often = item.kind === "daily" ? t("Every day at {time}", { time: item.value })
      : t("Every {minutes} minutes", { minutes: item.value });
    text.append(command, element("small", `${often} · ` +
      t("Next: {time}", { time: new Date(item.next).toLocaleString(locale()) })));
    row.append(checkbox(item.enabled, t("On"), async (on) => {
      await api.change_schedule(item.id, on);
      showTasks();
    }), text, deleteButton(() => api.change_schedule(item.id)));
    return row;
  });
  $("schedules").replaceChildren(
    ...(planned.length ? planned : [emptyRow(t("Nothing is scheduled."))]));
}

$("task-add").onsubmit = async (event) => {
  event.preventDefault();
  if (!$("task-title").value.trim()) return;
  const problem = await api.add_task($("task-title").value, $("task-priority").value,
    $("task-due").value);
  if (problem) return toast(problem, "error");
  $("task-title").value = "";
  showTasks();
};
$("schedule-kind").onchange = () => {
  const every = $("schedule-kind").value === "every";
  Object.assign($("schedule-value"), { type: every ? "number" : "time", min: every ? 5 : "",
    max: every ? 1440 : "", value: every ? "60" : "" });
};
$("schedule-add").onsubmit = async (event) => {
  event.preventDefault();
  const problem = await api.add_schedule($("schedule-command").value, $("schedule-kind").value,
    $("schedule-value").value);
  $("schedule-result").textContent = t(problem);
  if (!problem) $("schedule-command").value = "";
  showTasks();
};

const LEVELS = [["always", "Do without asking"], ["normal", "Normal"], ["ask", "Ask"],
  ["off", "Off"]];
const AREAS = ["Computer", "Screen", "Files", "Web", "Other"];
let accessGroups = [];

async function setPermission(groups, level) {
  for (const group of groups) await api.set_permission(group, level);
  showPermissions();
}

function permissionRow(group) {
  const row = element("div", "", `card permission ${group.level}`);
  const label = element("div", "", "grow");
  label.append(element("b", t(group.title)), element("small", t(group.description)));
  const choice = element("div", "", "segmented wrap");
  for (const [level, text] of LEVELS) {
    const button = element("button", t(text), group.level === level ? `active ${level}` : "");
    button.setAttribute("aria-pressed", String(group.level === level));
    button.onclick = () => setPermission([group.id], level);
    choice.append(button);
  }
  row.append(label, choice);
  return row;
}

function drawPermissions() {
  const wanted = $("access-search").value.trim().toLowerCase();
  const rows = [];
  for (const area of AREAS) {
    const found = accessGroups.filter((group) => group.area === area && (!wanted
      || `${group.title} ${group.description} ${t(group.title)} ${t(group.description)}`
        .toLowerCase().includes(wanted)));
    if (found.length) rows.push(element("h2", t(area)), ...found.map(permissionRow));
  }
  $("permissions").replaceChildren(...rows);
}

async function showPermissions() {
  accessGroups = (await api.permissions()) || [];
  drawPermissions();
  const count = (level) => accessGroups.filter((group) => group.level === level).length;
  $("access-summary").textContent = t(
    "{always} without asking · {normal} normal · {ask} ask first · {off} off",
    { always: count("always"), normal: count("normal"), ask: count("ask"), off: count("off") });
  for (const button of document.querySelectorAll("[data-all]")) {
    button.onclick = () => {
      const level = button.dataset.all;
      if (level === "always" && !confirm(t(
        "Let MeMo do everything without asking, including deleting files and shutting down?"))) {
        return;
      }
      setPermission(accessGroups.map((group) => group.id), level);
    };
  }
}

$("access-search").oninput = drawPermissions;

// Settings: one category at a time, or every row that matches a search.
let settingsTab = "";

function filterSettings() {
  const wanted = $("settings-search").value.trim().toLowerCase();
  let shown = 0;
  for (const group of document.querySelectorAll("[data-category]")) {
    const heading = group.querySelector("h2").textContent.toLowerCase();
    let matches = 0;
    for (const row of group.querySelectorAll(".row")) {
      const found = !wanted || heading.includes(wanted) || row.textContent.toLowerCase().includes(wanted);
      row.classList.toggle("unmatched", !found);
      matches += found;
    }
    group.hidden = wanted ? !matches : Boolean(settingsTab) && group.dataset.category !== settingsTab;
    shown += !group.hidden;
  }
  $("settings-none").hidden = shown > 0;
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
  const tag = (text, kind) => tags.append(element("span", t(text), `chip ${kind}`));
  if (model.recommended) tag("Recommended", "good");
  if (model.selected) tag("In use", "");
  if (model.installed && !model.selected) tag("Downloaded", "good");
  if (model.custom) tag("Added by you", "");
  if (!model.fits) tag("Too heavy for this computer", "bad");
  const facts = element("dl", "", "facts");
  for (const [name, value] of [
    [model.installed ? "On disk" : "Download", gigabytes(model.size)],
    ["Memory needed", t("{ram} GB or more", { ram: model.ram })],
    ["Status", t(model.installed ? "Installed" : "Not installed")],
  ]) facts.append(element("dt", t(name)), element("dd", value));
  const fetching = state.fetch?.id === model.id;
  const actions = element("div", "", "model-actions");
  const action = (label, kind, disabled, run) => {
    const button = element("button", t(label), kind);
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
      const question = t("Delete {name} from this computer?", { name: model.title });
      if (await ask(question)) await api.delete_model(model.id);
    });
  }
  const title = element("h3", model.title);
  title.dir = "auto";
  card.append(title, tags, element("p", t(model.note)), facts, actions);
  return card;
}

let modelFilter = "all";
let foundModels = null;

function renderModels() {
  const found = foundModels;
  if (!found) return;
  const { ram, cores, gpu, vram, disk } = found.hardware;
  $("hardware").textContent = t("This computer: {ram} GB memory · {cores} processor cores · " +
    "{gpu} · {disk} GB free disk",
  { ram, cores, disk, gpu: gpu ? `${gpu} (${vram} GB)` : t("no supported graphics card detected") });
  const busy = state.phase === "downloading" || state.phase === "loading";
  // "With <this computer>: <why>." — in Persian the figures are already shown above.
  const why = /: ([^:]+)\.$/.exec(found.reason)?.[1];
  $("reason").textContent = uiLanguage === "fa" && why ? t(why) : found.reason;
  $("use-best").disabled = busy || found.best_in_use;
  $("use-best").textContent = t(found.best_in_use ? "Already in use" : "Use the recommended models");
  const wanted = $("model-search").value.trim().toLowerCase();
  const wants = (model) => `${model.title} ${model.note}`.toLowerCase().includes(wanted)
    && (modelFilter === "all" || model[modelFilter]);
  for (const kind of ["llm", "stt"]) {
    const cards = found.models.filter((model) => model.kind === kind && wants(model))
      .map((model) => modelCard(model, busy));
    $(`models-${kind}`).replaceChildren(
      ...(cards.length ? cards : [element("p", t("No model matches that."), "muted")]));
  }
}

async function showModels() {
  if (!foundModels) {
    $("models-llm").replaceChildren(...Array.from({ length: 3 },
      () => element("div", "", "card model skeleton")));
  }
  const found = await api.models();
  if (!found) return;
  listed = found.models;
  foundModels = found;
  renderModels();
}

function show(name) {
  // The old page fades out while the new one comes in, where the browser can do that.
  const calm = document.body.dataset.motion && document.body.dataset.motion !== "on";
  if (name !== view && document.startViewTransition && !calm) {
    document.startViewTransition(() => showPage(name));
  } else showPage(name);
}

function showPage(name) {
  endPreview();
  view = name;
  for (const button of document.querySelectorAll("nav button")) {
    if (!button.dataset.view) continue;
    button.classList.toggle("active", button.dataset.view === name);
    if (button.dataset.view === name) {
      button.setAttribute("aria-current", "page");
      // The English name, so translating it works in both directions.
      $("title").textContent = t(button.dataset.tip);
      $("subtitle").textContent = t(button.dataset.about);
      $("page-icon").setAttribute("href", button.querySelector("use").getAttribute("href"));
    } else button.removeAttribute("aria-current");
  }
  for (const section of document.querySelectorAll(".view")) {
    section.hidden = section.id !== `view-${name}`;
  }
  if (!state) return;
  dashboardDue = true;
  const load = { settings: fillSettings, models: showModels, history: showHistory, memory: showFacts,
    tasks: showTasks,
    toolbox: showToolbox,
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

async function send(text) {
  if ((await api.command(text)) === false) return false;
  store("recent-commands", [text, ...stored("recent-commands").filter((t) => t !== text)].slice(0, RECENT));
  return true;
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
  grow();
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

for (const button of document.querySelectorAll("nav button[data-view]")) {
  button.onclick = () => show(button.dataset.view);
}
$("collapse").onclick = () =>
  setPreference("SIDEBAR", state.prefs.SIDEBAR === "open" ? "collapsed" : "open");
$("theme-toggle").onclick = () =>
  setPreference("THEME", document.body.dataset.theme === "dark" ? "light" : "dark");
for (const button of document.querySelectorAll("[data-go]")) {
  button.onclick = () =>
    (button.dataset.go === "palette" ? openPalette() : show(button.dataset.go));
}
$("open-data-home").onclick = () => api.open_data_folder();
$("ask-yes").onclick = () => $("ask").close("yes");
$("ask-no").onclick = () => $("ask").close();

// A row of choices where exactly one is pressed.
function choices(id, key, chosen) {
  const buttons = $(id).querySelectorAll("button");
  for (const button of buttons) {
    button.onclick = () => {
      for (const other of buttons) other.classList.toggle("active", other === button);
      chosen(button.dataset[key]);
    };
  }
}
choices("model-filter", "filter", (value) => {
  modelFilter = value;
  renderModels();
});
choices("history-tab", "tab", (value) => {
  historyTab = value;
  renderHistory();
});
choices("settings-tabs", "tab", (value) => {
  settingsTab = value;
  $("settings-search").value = "";
  filterSettings();
});
$("model-search").oninput = renderModels;
$("history-filter").onchange = renderHistory;
$("memory-search").oninput = renderFacts;
$("settings-search").oninput = filterSettings;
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
function setComposer(text) {
  $("text").value = text;
  grow();
  $("text").focus();
}

function grow() {
  const box = $("text");
  box.style.height = "auto";
  box.style.height = `${Math.min(box.scrollHeight, 160)}px`;
}

let recalled = -1; // which earlier command the arrow keys are showing

$("text").addEventListener("keydown", (event) => {
  // isComposing: Enter that only finishes a word of an input method sends nothing.
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("compose").requestSubmit();
    return;
  }
  const up = event.key === "ArrowUp";
  if (!up && event.key !== "ArrowDown") return;
  const earlier = stored("recent-commands");
  if ($("text").value && $("text").value !== earlier[recalled]) return; // editing: move the caret
  recalled = Math.max(-1, Math.min(earlier.length - 1, recalled + (up ? 1 : -1)));
  event.preventDefault();
  setComposer(earlier[recalled] || "");
});

$("compose").onsubmit = async (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (!text) return;
  // What was written stays in the box until the program has taken it.
  if (!(await send(text))) return toast("The model is not ready yet.", "error");
  recalled = -1;
  setComposer("");
};

// Right click: the window has no menu of its own for copying and pasting.
let menuTarget = null;
const isField = (node) => node?.matches?.("textarea, input:not([type=checkbox], [type=radio])");
const chosen = () => (isField(menuTarget)
  ? menuTarget.value.slice(menuTarget.selectionStart ?? 0, menuTarget.selectionEnd ?? 0)
  : String(getSelection()));

document.addEventListener("contextmenu", (event) => {
  event.preventDefault();
  menuTarget = event.target;
  const editable = isField(menuTarget);
  const line = menuTarget.closest?.("#log li");
  const items = { cut: editable && chosen(), copy: chosen() || line, paste: editable, all: true };
  for (const button of $("menu").children) button.hidden = !items[button.dataset.edit];
  // A dialog covers the page, so the menu has to be inside it.
  (menuTarget.closest?.("dialog[open]") || document.body).append($("menu"));
  $("menu").hidden = false;
  const box = $("menu").getBoundingClientRect();
  $("menu").style.left = `${Math.min(event.clientX, innerWidth - box.width - 8)}px`;
  $("menu").style.top = `${Math.min(event.clientY, innerHeight - box.height - 8)}px`;
});

function replaceSelection(text) {
  menuTarget.focus();
  const start = menuTarget.selectionStart ?? menuTarget.value.length;
  menuTarget.setRangeText(text, start, menuTarget.selectionEnd ?? start, "end");
  menuTarget.dispatchEvent(new Event("input", { bubbles: true }));
}

$("menu").onmousedown = (event) => event.preventDefault(); // keep the selection
$("menu").onclick = async (event) => {
  const action = event.target.dataset.edit;
  $("menu").hidden = true;
  if (action === "copy") {
    await copyText(chosen() || menuTarget.closest("#log li").raw);
  } else if (action === "cut") {
    await copyText(chosen());
    replaceSelection("");
  } else if (action === "paste") {
    replaceSelection(await api.clipboard_read());
  } else if (action === "all") {
    if (isField(menuTarget)) return menuTarget.select();
    getSelection().selectAllChildren(menuTarget.closest("#log li, .view") || document.body);
  }
};
document.addEventListener("click", (event) => {
  if (!$("menu").contains(event.target)) $("menu").hidden = true;
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") $("menu").hidden = true;
});
for (const control of document.querySelectorAll("[data-pref]")) {
  control.onchange = () => {
    const value = control.type === "checkbox" ? (control.checked ? "on" : "off") : control.value;
    setPreference(control.dataset.pref, value);
  };
}
for (const button of document.querySelectorAll("[data-swatches] button")) {
  button.onclick = () => setPreference(button.parentElement.dataset.swatches, button.dataset.value);
}
// Picking your own color also switches to it.
document.querySelector('[data-pref="ACCENT_COLOR"]').addEventListener("change", () =>
  setPreference("ACCENT", "custom"));
$("clear").onclick = () => {
  api.new_conversation();
  $("log").replaceChildren();
  writing = null;
};
$("copy").onclick = () => {
  const who = { you: t("You"), reply: "MeMo" };
  copyText([...$("log").children]
    .map((line) => (who[line.className] ? `${who[line.className]}: ${line.raw}` : line.raw))
    .join("\n"));
};
$("history-search").oninput = renderHistory;
$("history-clear").onclick = async () => {
  if (!(await ask(t("Delete the whole history?")))) return;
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
$("open-studio").onclick = async () => {
  const found = ((await api.features()) || []).find((one) => one.id === "appearance");
  if (!found) return;
  openFeature = found;
  $("feature-output").hidden = true;
  show("toolbox");
};
$("open-commands").onclick = () => api.open_commands_file();
$("open-data").onclick = () => api.open_data_folder();
darkSystem.onchange = () => {
  shownLook = "";
  if (state) applyLook();
};
$("settings-form").onsubmit = async (event) => {
  event.preventDefault();
  await api.save(Object.fromEntries(new FormData($("settings-form"))));
  show("home");
};

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  poll();
});
