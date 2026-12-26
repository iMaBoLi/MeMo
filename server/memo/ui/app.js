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

  if (event.kind === "transcript") say(event.text, "you");
  else if (event.kind === "reply" || event.kind === "done") say(event.text, "reply");
  else if (event.kind === "error") say(event.text, "error");
  else if (event.kind === "stopped") say("Stopped.", "action");
  else if (event.kind === "action") {
    say(`${readable(event.tool)} ${Object.values(event.args).flat().join(" ").slice(0, 80)}`, "action");
  } else if (event.kind === "confirm") {
    confirmId = event.id;
    $("confirm-title").textContent = `Allow ${readable(event.tool)}?`;
    $("confirm-risk").textContent = `${event.risk} risk`;
    $("confirm-args").textContent = JSON.stringify(event.args, null, 2);
    $("confirm").showModal();
  } else if (event.kind === "imported") {
    $("import-result").textContent = event.text;
    $("import-result").className = event.ok ? "good" : "error";
    if (view === "models") showModels();
  } else if (event.kind === "confirm_closed" && event.id === confirmId) $("confirm").close();
}

function renderOrb() {
  const orb = $("orb");
  orb.classList.toggle("off", !state.listening);
  orb.classList.toggle("thinking", working);
  orb.style.setProperty("--level", Math.min(1, state.level * 12).toFixed(2));
  const { wake, name } = state.settings;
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

function render() {
  const { phase } = state;
  document.body.dataset.phase = phase;
  $("status").textContent = STATUS[phase];
  $("setup").hidden = phase === "ready";
  $("home").hidden = phase !== "ready";
  $("error").textContent = state.error;
  const busy = phase === "downloading" || phase === "loading";
  $("install").hidden = busy;
  $("install").textContent = state.needs.length ? "Download and start" : "Start";
  $("choose").hidden = busy || state.settings.ai !== "local";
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
  renderImport();
  renderOrb();
}

async function poll() {
  try {
    state = await api.poll();
    render();
  } finally {
    setTimeout(poll, 200);
  }
}

function fillSettings() {
  const form = $("settings-form").elements;
  form.MEMO_AI.value = state.settings.ai;
  form.MEMO_LANGUAGE.value = state.settings.language;
  form.WAKE_WORD.value = state.settings.wake ? "on" : "off";
  form.WAKE_NAME.value = state.settings.name;
  form.LLM_API_KEY.value = "";
  form.LLM_API_KEY.placeholder = state.settings.keys ? `${state.settings.keys} saved` : "";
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
  if (!model.fits) tags.append(element("span", "Too heavy for this computer", "chip bad"));
  const facts = `${gigabytes(model.size)} download · ${model.ram} GB memory or more`;
  let label = model.installed ? "Use" : "Download and use";
  if (model.selected && model.installed) label = "Selected";
  const button = element("button", label, model.recommended && !model.selected ? "primary" : "");
  button.disabled = busy || (model.selected && model.installed);
  button.onclick = async () => {
    await api.use(model.id);
    show("home");
  };
  card.append(element("h3", model.title), tags, element("p", model.note),
    element("p", facts, "muted"), button);
  return card;
}

async function showModels() {
  const found = await api.models();
  if (!found) return;
  const { ram, cores, gpu, vram, disk } = found.hardware;
  $("hardware").textContent = `This computer: ${ram} GB memory · ${cores} processor cores · ` +
    `${gpu ? `${gpu} (${vram} GB)` : "no supported graphics card detected"} · ${disk} GB free disk`;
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
  if (name === "settings" && state) fillSettings();
  if (name === "models" && state) showModels();
}

function answer(approved) {
  api.answer(confirmId, approved);
  $("confirm").close();
}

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
$("install").onclick = () => api.install();
$("approve").onclick = () => answer(true);
$("deny").onclick = () => answer(false);
$("confirm").oncancel = () => api.answer(confirmId, false);
$("orb").onclick = () => api.listen(!state.listening);
$("stop").onclick = () => api.stop();
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (text) api.command(text);
  $("text").value = "";
};
$("settings-form").onsubmit = async (event) => {
  event.preventDefault();
  await api.save(Object.fromEntries(new FormData($("settings-form"))));
  show("home");
};

document.addEventListener("visibilitychange", () => {
  document.body.classList.toggle("hidden-window", document.hidden);
});

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  poll();
});
