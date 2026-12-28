"use strict";

// The state of the window, what arrives from the program, and the pages.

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
const PHASES = { setup: "Setup", downloading: "Downloading", loading: "Loading",
  ready: "Ready", error: "Needs attention" };
const VIEWS = { home: "Assistant", recordings: "Recordings", history: "History", tasks: "Tasks", models: "Models",
  memory: "Memory", permissions: "Access", settings: "Settings" };

let api = null;
let state = null;
let view = "home";
let confirmId = null;
let working = false; // a command is being carried out
let transcribing = false; // a recording is being turned into text
let workingSince = 0;
let steps = 0; // actions taken for the command being carried out
let shownNeeds = "";
let testing = false; // the microphone is being tried after the first download
let heard = false;
let flash = ""; // "success" or "error", for a moment after a command
let flashTimer = 0;
let orb = null;

const currentStep = () => $("task-steps").lastElementChild?.textContent || "Thinking";

function startTask() {
  working = true;
  transcribing = false;
  workingSince = Date.now();
  steps = 0;
  $("task").hidden = false;
  $("task-steps").replaceChildren();
  addStep("Thinking");
}

function addStep(text) {
  $("task-steps").lastElementChild?.classList.replace("active", "done");
  const row = words("li", "", "active");
  row.append(element("i", "", "mark"), element("span", text));
  $("task-steps").append(row);
  row.scrollIntoView({ block: "nearest" });
}

function endTask() {
  working = false;
  transcribing = false;
  $("task").hidden = true;
}

function flashOrb(kind) {
  clearTimeout(flashTimer);
  flash = kind;
  flashTimer = setTimeout(() => { flash = ""; }, 1500);
}

function handle(event) {
  if (event.kind === "delta") {
    if (progress && !progress.raw) endProgress(); // the answer itself takes over
    return write(event.text);
  }
  const streamed = writing !== null;
  if (writing && ["reply", "action", "error", "stopped", "transcript"].includes(event.kind)) {
    // The finished reply replaces what was streamed; words before an action
    // move into the message about what is being done.
    if (event.kind === "action") report({ said: writing.raw });
    if (event.kind === "reply" || event.kind === "action") writing.remove();
    writing = null;
  }
  if (event.kind === "reply" || event.kind === "done") flashOrb("success");
  else if (event.kind === "error") flashOrb("error");
  if (["reply", "done", "error"].includes(event.kind) && view !== "home") {
    toast(event.text, event.kind === "error" ? "error" : "good");
  } else if (event.kind === "reminder") toast(`Reminder: ${event.text}`, "reminder");
  else if (["imported", "fetched"].includes(event.kind)) toast(event.text, event.ok ? "good" : "error");

  if (event.kind === "transcribing") transcribing = true;
  else if (event.kind === "busy") startTask();
  else if (event.kind === "action") {
    steps += 1;
    addStep(`${steps}. ${readable(event.tool)}`);
  } else if (["reply", "error", "stopped", "idle"].includes(event.kind)) endTask();

  if (event.kind === "partial") $("caption").textContent = event.text;
  else if (["transcript", "idle", "stopped", "error"].includes(event.kind)) $("caption").textContent = "";

  // A new command, or the end of one, closes the message about what was done.
  // (A command typed while another runs does not close the running one.)
  if (event.kind === "busy") {
    endProgress();
    report({});
  } else if (event.kind === "idle" && progress && !progress.raw) endProgress();
  else if (["reply", "done"].includes(event.kind)) endProgress("finished");
  else if (event.kind === "error") endProgress("failed");

  // The chat's title and place in the list follow what is said.
  if (["transcript", "reply", "done"].includes(event.kind)) showChats();

  if (event.kind === "transcript") {
    transcribing = false;
    say(event.text, "you");
  } else if (event.kind === "rewritten") report({ rewritten: event.text });
  else if (event.kind === "reply" || event.kind === "done") {
    // Words that were already on the screen do not come in a second time.
    say(event.text, "reply").classList.toggle("still", streamed);
  }
  else if (event.kind === "error") say(event.text, "error");
  else if (event.kind === "reminder") {
    show("home");
    say(`Reminder: ${event.text}`, "reminder");
  } else if (event.kind === "stopped") {
    endProgress("failed");
    say("Stopped.", "action");
  } else if (event.kind === "action") {
    report({ step: `${readable(event.tool)} ${Object.values(event.args).flat().join(" ").slice(0, 80)}` });
  } else if (event.kind === "recorded") {
    offerReplay(event.id);
    if (view === "recordings") showRecordings();
  }
  else if (event.kind === "demonstrated") showDemo(event.steps);
  else if (event.kind === "expired") {
    say("The question timed out, so nothing was done. Ask again.", "error");
  } else if (event.kind === "confirm") askConfirm(event);
  else if (event.kind === "imported" || event.kind === "fetched") {
    const result = $(event.kind === "imported" ? "import-result" : "fetch-result");
    result.textContent = event.text;
    result.className = event.ok ? "good" : "error";
    if (view === "models") showModels();
  } else if (event.kind === "models_changed") {
    picksFor = "";
    if (view === "models") showModels();
  } else if (event.kind === "confirm_closed" && event.id === confirmId) $("confirm").close();
}

function askConfirm(event) {
  confirmId = event.id;
  $("confirm-title").textContent = `Allow ${readable(event.tool)}?`;
  const critical = event.risk === "high";
  $("confirm-risk").textContent = critical ? "Critical action" : `${event.risk} risk`;
  $("confirm").classList.toggle("critical", critical);
  let how = "Say «yes» or «no», or choose:";
  if (critical) {
    how = state.prefs.CRITICAL_CONFIRM === "click"
      ? "Only a click on Approve allows this. Say «no» to cancel."
      : "A simple yes is not enough: say «confirm» or click Approve. Say «no» to cancel.";
  }
  $("confirm-how").textContent = how;
  $("confirm-permission").textContent = `Permission: ${event.permission || ""}`;
  $("confirm-permission").hidden = !event.permission;
  $("confirm-why").textContent = REASONS[event.reason] || "";
  $("confirm-why").hidden = !REASONS[event.reason];
  $("confirm-args").textContent = JSON.stringify(event.args, null, 2);
  $("confirm").showModal();
}

function answer(approved) {
  api.answer(confirmId, approved);
  $("confirm").close();
}

// What the core shows now, and the words under it.
function renderOrb() {
  const wake = state.prefs.WAKE_WORD === "on";
  const waiting = wake && !state.awake;
  const busy = state.phase === "downloading" || state.phase === "loading";
  const hearing = state.listening && state.level * 12 > 0.12;
  let mode = state.listening ? (waiting ? "asleep" : "idle") : "off";
  let title = state.awake && wake ? "I'm listening" : "Listening";
  let hint = "Just speak, or type below";
  if (waiting) {
    title = "Waiting for my name";
    hint = `Say «${state.prefs.WAKE_NAME.split(",")[0].trim()}»`;
  }
  if (!state.listening) [title, hint] = ["Microphone off", "Click the core to turn it on"];
  if (hearing) [mode, title] = ["hearing", "Hearing you"];
  if (flash) mode = flash;
  if (transcribing) [mode, title, hint] = ["transcribing", "Transcribing", "Turning your voice into text"];
  if (working) {
    [mode, title] = ["working", "Working"];
    hint = `${currentStep()} · ${seconds(Math.floor((Date.now() - workingSince) / 1000))}`;
  }
  if (busy) mode = "loading";
  if ($("confirm").open) [mode, title, hint] = ["waiting", "Waiting for you", "Approve or deny"];
  orb.set(mode, state.listening ? state.level : 0);
  $("always").checked = !wake;
  $("rewrite").checked = state.prefs.PLAN_FIRST === "on";
  setText($("always-about"), wake ? "Say the name first" : "Every sentence is taken as a request");
  $("rewrite-row").hidden = state.settings.ai !== "local";
  $("home").dataset.activity = mode;
  setText($("orb-title"), title);
  setText($("orb-hint"), hint);
}

// The first run: the models, then a try of the microphone.
function renderSetup() {
  const { phase } = state;
  const ready = phase === "ready";
  $("setup").hidden = !(phase === "setup" || (ready && testing));
  $("home").hidden = !ready || testing;
  if ($("setup").hidden) return;
  const step = ready ? 2 : 1;
  if ($("setup").dataset.step !== String(step)) {
    $("setup").dataset.step = step;
    for (const part of $("setup").querySelectorAll(".step")) part.hidden = part.dataset.step !== String(step);
    [...$("steps").children].forEach((li, index) => li.classList.toggle("active", index + 1 === step));
    showPreferences();
    if (step === 2) {
      heard = false;
      fillMicrophones();
    }
  }
  if (step !== 2) return;
  const level = state.listening ? Math.min(1, state.level * 12) : 0;
  heard ||= level > 0.15;
  $("test-level").style.transform = `scaleX(${level.toFixed(2)})`;
  setText($("test-result"), !state.listening ? "The microphone is not available. Check that it is connected."
    : heard ? "The microphone works." : "Waiting to hear you…");
}

function render() {
  const { phase } = state;
  document.body.dataset.phase = phase;
  applyLook();
  loadSuggestions();
  const percent = state.startup && (phase === "downloading" || phase === "loading")
    ? ` ${state.startup.percent}%` : "";
  setText($("status-text"), PHASES[phase] + percent);
  setText($("status-detail"), phase === "ready"
    ? (state.settings.ai === "local" ? "On this computer" : "Gemini")
    : state.startup?.title || "");
  $("open-palette").hidden = phase !== "ready";
  setText($("install"), state.needs.length ? "Download and start" : "Start");
  $("choose").hidden = state.settings.ai !== "local";
  renderPicks(phase !== "setup");
  renderSetup();
  renderBoot();
  // Rebuilt only on a change, so the list animates in once, not on every update.
  const needs = JSON.stringify(state.needs);
  if (needs !== shownNeeds) {
    shownNeeds = needs;
    $("needs").replaceChildren();
    for (const need of state.needs) item($("needs"), `${need.name}: ${gigabytes(need.size)}`);
  }
  state.events.splice(0).forEach(handle);
  $("resume").hidden = !state.resumable || working;
  renderDemoButton(state.demo);
  renderImport();
  renderFetch();
  renderDock();
  renderUsage();
  renderOrb();
}

function renderUsage() {
  const { cpu, ram, ram_total: size, gpu, vram, vram_total: cardSize } = state.usage;
  setText($("usage-model"), state.model_name);
  $("model-box").hidden = !state.model_name;
  $("system-box").hidden = cpu === undefined;
  for (const [id, text] of [
    ["usage-cpu", cpu === undefined ? "" : `CPU ${cpu}%`],
    ["usage-ram", ram === undefined ? "" : `RAM ${ram}/${size} GB`],
    ["usage-gpu", gpu === undefined ? "" : `GPU ${gpu}% · ${vram}/${cardSize} GB`],
  ]) {
    const used = { "usage-cpu": cpu, "usage-ram": (100 * ram) / size, "usage-gpu": gpu }[id];
    $(id).style.setProperty("--used", Math.round(used) || 0);
    setText($(id), text);
    $(id).hidden = !text;
  }
}

async function poll() {
  let onScreen = true;
  try {
    state = await api.poll();
    onScreen = state.visible && !document.hidden;
    document.body.classList.toggle("hidden-window", !onScreen);
    if (state.chat !== shownChat) {
      await loadChat(state.chat);
      // What was said is already among the messages just drawn.
      const drawn = ["transcript", "reply", "done", "error", "reminder", "stopped", "expired"];
      state.events = state.events.filter((event) => !drawn.includes(event.kind));
    }
    render();
  } catch (error) {
    // Say what is wrong instead of staying on "Starting".
    console.error(error);
    setText($("status-text"), "Not responding");
    setText($("status-detail"), String(error?.message || error));
  } finally {
    // Out of sight there is nothing to animate, so ask much less often.
    setTimeout(poll, onScreen ? 200 : 1000);
  }
}

// name: one of VIEWS.
function show(name) {
  view = name in VIEWS ? name : "home";
  for (const button of document.querySelectorAll("nav button[data-view]")) {
    const current = button.dataset.view === view;
    button.classList.toggle("active", current);
    if (current) {
      button.setAttribute("aria-current", "page");
      $("title").textContent = VIEWS[view];
      $("subtitle").textContent = button.dataset.about;
    } else button.removeAttribute("aria-current");
  }
  for (const section of document.querySelectorAll(".view")) {
    section.hidden = section.id !== `view-${view}`;
  }
  $("usage").hidden = view !== "home";
  $("record").hidden = view !== "home" && view !== "recordings";
  if (!state) return;
  const load = { settings: fillSettings, models: showModels, history: showHistory, memory: showFacts,
    recordings: showRecordings,
    tasks: showTasks, permissions: showPermissions };
  load[view]?.();
}
