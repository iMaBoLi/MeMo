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

function item(list, text, kind = "") {
  const element = document.createElement("li");
  element.textContent = text;
  element.className = kind;
  element.dir = "auto";
  list.append(element);
  return element;
}

function handle(event) {
  const log = $("log");
  if (event.kind === "transcript") item(log, event.text, "you").scrollIntoView();
  else if (event.kind === "reply" || event.kind === "done") {
    item(log, event.text, "reply").scrollIntoView();
  } else if (event.kind === "error") item(log, event.text, "error").scrollIntoView();
  else if (event.kind === "stopped") item(log, "Stopped.", "action").scrollIntoView();
  else if (event.kind === "action") {
    const detail = Object.values(event.args).flat().join(" ").slice(0, 80);
    item(log, `${event.tool.replaceAll("_", " ")} ${detail}`, "action").scrollIntoView();
  } else if (event.kind === "confirm") {
    confirmId = event.id;
    $("confirm-title").textContent = `Allow ${event.tool.replaceAll("_", " ")}? (${event.risk} risk)`;
    $("confirm-args").textContent = JSON.stringify(event.args, null, 2);
    $("confirm").showModal();
  } else if (event.kind === "confirm_closed" && event.id === confirmId) $("confirm").close();
}

function render() {
  const { phase } = state;
  document.body.dataset.phase = phase;
  $("status").textContent = STATUS[phase];
  $("setup").hidden = phase === "ready";
  $("main").hidden = phase !== "ready";
  $("error").textContent = state.error;
  const busy = phase === "downloading" || phase === "loading";
  $("install").hidden = busy;
  $("install").textContent = state.needs.length ? "Download and start" : "Start";
  $("needs").replaceChildren();
  for (const need of state.needs) item($("needs"), `${need.name}: ${gigabytes(need.size)}`);
  $("progress").hidden = !busy;
  if (phase === "downloading" && state.total) {
    $("progress").value = Math.min(1, state.done / state.total);
    $("progress-text").textContent = `${gigabytes(state.done)} of ${gigabytes(state.total)}`;
  } else {
    $("progress").removeAttribute("value");
    $("progress-text").textContent = phase === "loading" ? "This can take a minute." : "";
  }
  $("mic").textContent = state.listening ? "Microphone on" : "Microphone off";
  state.events.forEach(handle);
}

async function poll() {
  try {
    state = await api.poll();
    render();
  } finally {
    setTimeout(poll, 250);
  }
}

function answer(approved) {
  api.answer(confirmId, approved);
  $("confirm").close();
}

$("install").onclick = () => api.install();
$("approve").onclick = () => answer(true);
$("deny").onclick = () => answer(false);
$("confirm").oncancel = () => api.answer(confirmId, false);
$("mic").onclick = () => api.listen(!state.listening);
$("stop").onclick = () => api.stop();
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (text) api.command(text);
  $("text").value = "";
};
$("open-settings").onclick = () => {
  const form = $("settings-form").elements;
  form.MEMO_AI.value = state.settings.ai;
  form.LOCAL_MODEL.value = state.settings.model;
  form.MEMO_LANGUAGE.value = state.settings.language;
  form.LLM_API_KEY.value = "";
  form.LLM_API_KEY.placeholder = state.settings.keys ? `${state.settings.keys} saved` : "";
  $("settings").showModal();
};
$("settings-form").onsubmit = (event) => {
  if (event.submitter.value !== "save") return;
  api.save(Object.fromEntries(new FormData($("settings-form"))));
};

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  poll();
});
