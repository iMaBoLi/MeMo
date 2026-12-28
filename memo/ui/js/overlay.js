"use strict";

// The floating panel: always above every program. Its parts stay in place and are
// only updated, so that nothing flickers and the animations keep running.

const STATES = { idle: "Ready", listening: "Listening", thinking: "Thinking", working: "Working",
  waiting: "Waiting for you", success: "Done", error: "Something went wrong" };
const ORBS = { idle: "idle", listening: "hearing", thinking: "working", working: "working",
  waiting: "waiting", success: "success", error: "error" };
const QUICK = [
  ["i-screen", "Screenshot", "take a screenshot"],
  ["i-eye", "Explain screen", "what is on my screen"],
  ["i-volume", "Volume 50%", "volume 50"],
  ["i-mute", "Mute", "mute"],
  ["i-play", "Play / pause", "play"],
  ["i-prev", "Previous", "previous song"],
  ["i-next", "Next", "next song"],
  ["i-clock", "Time", "what time is it"],
  ["i-globe", "YouTube", "open youtube"],
  ["i-window", "Calculator", "open calculator"],
  ["i-note", "My notes", "read my notes"],
  ["i-lock", "Lock screen", "lock the screen"],
];

let api = null;
let view = null;
let orb = null;
let shownSteps = "";
let shownRecent = "";
let noteTimer = 0;

async function act(action, value = "") {
  const answer = await api.act(action, value);
  if (answer) {
    setText($("note"), answer);
    $("note").hidden = false;
    clearTimeout(noteTimer);
    noteTimer = setTimeout(() => { $("note").hidden = true; }, 4000);
  }
  await refresh();
}

let hovered = false;
let widened = null;

// A small drop while nothing happens; wider when it does, or under the pointer.
function shape() {
  if (!view || counting) return;
  const happening = view.state !== "idle" || Boolean(running()) || Boolean(view.confirm.id)
    || view.phase === "error";
  const size = view.open ? "open" : happening || hovered ? "wide" : "drop";
  $("panel").dataset.size = size;
  if (size !== "open" && widened !== (size === "wide")) {
    widened = size === "wide";
    api.widen(widened);
  }
}

async function expand(on) {
  await api.expand(on);
  await refresh();
  if (on) $("input").focus();
}

// The one long operation to show under the header, if any: [title, detail, percent].
function running() {
  const share = (done, total) => (total ? Math.min(100, (100 * done) / total) : null);
  const { phase, startup, fetch, voice, importing } = view;
  if (phase === "downloading" || phase === "loading") {
    const percent = startup?.percent ?? null;
    return [startup?.title || "Starting MeMo",
      [percent === null ? "" : `${percent}%`, startup?.detail].filter(Boolean).join(" · "), percent];
  }
  if (fetch) return progressOf("Downloading a model", share(fetch.done, fetch.total));
  if (importing) return progressOf("Importing models", share(...importing));
  if (voice) return progressOf("Downloading the voice", share(...voice));
  return null;
}

const progressOf = (title, percent) =>
  [title, percent === null ? "Working on it" : `${Math.floor(percent)}%`, percent];

function headline() {
  const long = running();
  if (view.phase === "setup") return ["Not set up yet", "Open the panel and press Start"];
  if (view.phase === "error") return ["MeMo could not start", view.error];
  if (view.state !== "idle" && view.phase === "ready") {
    const title = view.step === "transcribing" ? "Transcribing" : STATES[view.state] || "Ready";
    const step = view.step === "transcribing" ? "" : view.step;
    return [title, [step, view.task || view.reply].filter(Boolean).join(" · ")];
  }
  if (long) return long;
  return view.microphone ? ["Ready", "Listening for you"] : ["Ready", "Microphone off"];
}

function renderList(list, rows) {
  list.replaceChildren(...rows.map(([text, state]) => {
    const row = words("li", "", state);
    row.append(element("i", "", "mark"), element("span", text));
    return row;
  }));
}

function renderLive() {
  const starting = view.phase !== "ready";
  const stages = starting ? view.startup?.steps || [] : [];
  $("stages").hidden = !stages.length;
  $("start").hidden = !(view.phase === "setup" || view.phase === "error");
  setText($("start"), view.phase === "error" ? "Try again" : "Start MeMo");
  const active = view.state === "working" || view.state === "thinking" || view.state === "waiting";
  const offset = view.steps_total - view.steps.length;
  const steps = view.steps.map((step, index) =>
    [`${offset + index + 1}. ${step}`, active && index === view.steps.length - 1 ? "active" : "done"]);
  if (active && !steps.length) {
    steps.push([view.step === "transcribing" ? "Turning your voice into text" : "Thinking", "active"]);
  }
  const key = JSON.stringify([stages, steps]);
  if (key !== shownSteps) {
    shownSteps = key;
    renderList($("stages"), stages.map((stage) => [stage.title, stage.state]));
    renderList($("steps"), steps);
  }
  $("task").hidden = !view.task;
  setText($("task"), view.task);
  $("answer").hidden = !view.reply;
  setText($("reply"), view.reply);
  $("quiet").hidden = starting || Boolean(view.task || view.reply || steps.length);
}

function renderRecent() {
  const recent = view.recent || [];
  const key = JSON.stringify(recent);
  if (key === shownRecent) return;
  shownRecent = key;
  const rows = recent.map((entry) => {
    const row = element("li");
    const again = words("button", entry.text);
    again.onclick = () => {
      showTab("live");
      act("command", entry.text);
    };
    row.append(again, element("small", clock(entry.time)));
    return row;
  });
  $("recent").replaceChildren(...(rows.length ? rows : [element("li", "No commands yet.", "muted")]));
}

// Starts a CSS animation again by putting its class back.
function replay(node, name) {
  node.classList.remove(name);
  void node.offsetWidth;
  node.classList.add(name);
}

// 3, 2, 1 before a task is recorded or replayed; 0 ends it.
let counting = false;
window.count = (number, purpose, key) => {
  if (purpose) {
    const replaying = purpose === "replay";
    $("count").querySelector("strong").textContent = replaying ? "Playing the task" : "Recording starts";
    $("count").querySelector("small").textContent = replaying
      ? "Mouse to the top left corner stops" : `${key} stops recording`;
  }
  counting = number > 0;
  $("count").hidden = !counting;
  const digit = $("count").querySelector("b");
  digit.textContent = number || "";
  replay(digit, "tick");
  if (counting) $("panel").dataset.size = "count";
  else shape();
};

// Called by the program each time the panel comes onto the screen.
window.enter = () => replay($("panel"), "enter");

// Sparks that fly out of the core when something is done.
function celebrate() {
  $("burst").replaceChildren(...Array.from({ length: 18 }, (_, index) => {
    const spark = element("i");
    const angle = (index / 18) * Math.PI * 2;
    const far = 40 + (index % 3) * 26;
    spark.style.setProperty("--x", `${Math.cos(angle) * far}px`);
    spark.style.setProperty("--y", `${Math.sin(angle) * far}px`);
    spark.style.animationDelay = `${(index % 4) * 30}ms`;
    return spark;
  }));
}

function render() {
  applyAppearance(view.prefs);
  document.body.dataset.theme = "dark"; // a notch is dark: nothing pale can frame it
  const [title, detail] = headline();
  if ($("title").textContent !== title) replay($("title"), "swap");
  setText($("title"), title);
  setText($("detail"), detail);
  const busy = view.phase === "downloading" || view.phase === "loading";
  let mode = view.microphone ? "idle" : "off";
  if (view.phase === "ready" && view.state !== "idle") {
    mode = view.step === "transcribing" ? "transcribing" : ORBS[view.state] || "idle";
  } else if (view.microphone && view.level * 12 > 0.12) mode = "hearing";
  if (busy) mode = "loading";
  if (view.phase === "error") mode = "error";
  orb.set(mode, view.microphone ? view.level : 0);
  const level = view.microphone ? Math.min(1, view.level * 12) : 0;
  $("panel").style.setProperty("--level", level.toFixed(2));
  if (mode === "success" && $("panel").dataset.activity !== "success") celebrate();
  $("panel").dataset.activity = mode;
  $("panel").classList.toggle("open", view.open);
  shape();

  const long = running();
  const active = view.state === "working" || view.state === "thinking";
  $("progress").hidden = !long && !active;
  const percent = long ? long[2] : null;
  $("progress").classList.toggle("unknown", percent === null);
  $("progress-fill").style.width = percent === null ? "" : `${percent}%`;

  $("mic").classList.toggle("off", !view.microphone);
  $("mic").querySelector("use").setAttribute("href", view.microphone ? "#i-mic" : "#i-mic-off");
  $("ask").hidden = !view.confirm.id;
  setText($("ask-tool"), view.confirm.tool || "");
  $("body").hidden = !view.open;
  if (!view.open) return;
  $("speak").classList.toggle("on", view.prefs.SPEAK === "on");
  $("always").classList.toggle("on", view.prefs.WAKE_WORD !== "on");
  $("resume").hidden = !view.resumable || active;
  for (const button of $("quick").children) button.disabled = view.phase !== "ready";
  renderLive();
  renderRecent();
}

async function refresh() {
  const found = await api.view();
  if (!found?.prefs) return;
  view = found;
  // A confirmation needs room for its buttons and details.
  if (view.confirm.id && !view.open) return expand(true);
  render();
}

async function watch() {
  try {
    await refresh();
  } catch (error) {
    setText($("title"), "Not responding");
    setText($("detail"), String(error?.message || error));
  } finally {
    setTimeout(watch, 250);
  }
}

function showTab(name) {
  for (const button of $("tabs").children) button.classList.toggle("active", button.dataset.tab === name);
  for (const page of document.querySelectorAll("[data-page]")) page.hidden = page.dataset.page !== name;
}

// Drags the window by the header; a press that does not move opens or closes it.
function draggable(handle, onclick) {
  let from = null;
  let moved = 0;
  handle.onpointerdown = (event) => {
    if (event.target.closest("button, input")) return;
    from = [event.screenX, event.screenY];
    moved = 0;
    handle.setPointerCapture(event.pointerId);
  };
  handle.onpointermove = (event) => {
    if (!from) return;
    const [dx, dy] = [event.screenX - from[0], event.screenY - from[1]];
    moved += Math.abs(dx) + Math.abs(dy);
    if (moved < 5) return;
    from = [event.screenX, event.screenY];
    api.move(dx, dy);
  };
  handle.onpointerup = () => {
    if (!from) return;
    from = null;
    if (moved < 5) onclick();
    else api.dropped();
  };
}

function connect() {
  if (api) return;
  api = window.pywebview.api;
  watch();
}

orb = new Orb($("core"));
$("wave").replaceChildren(...Array.from({ length: 40 }, (_, index) => {
  const bar = element("i");
  bar.style.animationDelay = `${-((index * 137) % 900)}ms`;
  return bar;
}));
window.enter();
draggable($("head"), () => expand(!view?.open));
$("panel").onpointerenter = () => { hovered = true; if (view) shape(); };
$("panel").onpointerleave = () => { hovered = false; if (view) shape(); };
$("toggle").onclick = () => expand(!view?.open);
$("mic").onclick = () => act("listen");
$("rec").onclick = () => act("record");
$("stop").onclick = () => act("stop");
$("open").onclick = () => act("open");
$("hide").onclick = () => act("hide");
$("approve").onclick = () => act("approve");
$("deny").onclick = () => act("deny");
$("start").onclick = () => act("start");
$("speak").onclick = () => act("speak");
$("always").onclick = () => act("always");
$("new").onclick = () => act("new");
$("resume").onclick = () => act("resume");
$("copy").onclick = () => act("copy", view.reply);
for (const button of $("tabs").children) button.onclick = () => showTab(button.dataset.tab);
$("quick").replaceChildren(...QUICK.map(([picture, label, command]) => {
  const button = element("button");
  button.append(icon(picture), element("span", label));
  button.onclick = () => {
    showTab("live");
    act("command", command);
  };
  return button;
}));
$("form").onsubmit = (event) => {
  event.preventDefault();
  const value = $("input").value.trim();
  if (!value || view?.phase !== "ready") {
    if (value) act("command", value); // the program says it is not ready; the words stay
    return;
  }
  $("input").value = "";
  showTab("live");
  act("command", value);
};
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && api) expand(false);
});
document.addEventListener("contextmenu", (event) => {
  if (!event.target.closest("input")) event.preventDefault();
});

if (window.pywebview?.api?.view) connect();
window.addEventListener("pywebviewready", connect);
