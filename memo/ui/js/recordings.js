"use strict";

// Recorded tasks: record one, play it again, look at its steps, rename it, delete it.

let recordings = [];
let recordingKind = "mine"; // "mine": shown or named by the user; "all": every task

// The seconds waited before each step, as in memo/system/recorder.py.
function waits(steps) {
  let last = 0;
  return steps.map((step) => {
    const since = step.at === undefined ? 0 : Math.max(0, step.at - last);
    last = step.at ?? last;
    return step.pause ?? since;
  });
}

function length(seconds) {
  const whole = Math.round(seconds);
  return whole < 60 ? `${whole} s` : `${Math.floor(whole / 60)} min ${whole % 60} s`;
}

const openSteps = new Set(); // recordings whose steps stay open after an edit

async function editStep(id, index, pause) {
  await api.edit_recording_step(id, index, pause);
  showRecordings();
}

function stepList(entry) {
  const list = element("ol", "", "recording-steps");
  const before = waits(entry.steps);
  list.append(...entry.steps.map((step, index) => {
    const row = element("li");
    const said = words("bdi", `${readable(step.tool)} ${Object.values(step.args).flat().join(" ")}`);
    const line = element("div", "", "step-edit");
    const wait = element("input");
    wait.type = "number";
    wait.min = "0";
    wait.step = "0.1";
    wait.value = before[index].toFixed(1);
    wait.setAttribute("aria-label", "Seconds to wait before this step");
    wait.onchange = () => {
      if (wait.value !== "") editStep(entry.id, index, Number(wait.value));
    };
    const held = step.held ? ` · held ${step.held.toFixed(1)} s` : "";
    const drop = tool("trash", "Remove this step", () => editStep(entry.id, index, null));
    drop.disabled = entry.steps.length < 2;
    line.append(element("small", "wait"), wait, element("small", `s${held}`), drop);
    row.append(said, line);
    return row;
  }));
  return list;
}

function renameRecording(entry, title) {
  const box = element("input");
  box.value = entry.title;
  box.dir = "auto";
  box.maxLength = 200;
  box.onkeydown = async (event) => {
    if (event.key === "Escape") return renderRecordings();
    if (event.key !== "Enter" || event.isComposing) return;
    await api.rename_recording(entry.id, box.value);
    showRecordings();
  };
  title.replaceWith(box);
  box.focus();
  box.select();
}

function recordingCard(entry) {
  const card = element("li", "", "recording card");
  const head = element("div", "", "recording-head");
  const times = element("select", "", "recording-times");
  times.title = "How many times to play it";
  times.append(...[1, 2, 3, 5, 10, 25].map((count) => new Option(`×${count}`, count)));
  const play = tool("play", "Play", () => replay(entry.id, Number(times.value)));
  play.className = "recording-play primary";
  play.innerHTML = '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>';
  play.disabled = state?.phase !== "ready";
  const what = element("div", "", "grow");
  const title = words("b", entry.title);
  const took = waits(entry.steps).reduce((sum, wait) => sum + wait, 0);
  what.append(title, element("small", [entry.shown ? "Shown by you" : "Done by MeMo",
    `${entry.steps.length} steps`, length(took), new Date(entry.time).toLocaleString()].join(" · ")));
  const rename = tool("edit", "Rename", () => renameRecording(entry, title));
  const remove = tool("trash", "Delete", async () => {
    if (!(await ask(t("Delete this recording?")))) return;
    await api.delete_recording(entry.id);
    showRecordings();
  });
  remove.classList.add("danger");
  head.append(play, what, times, rename, remove);
  const details = element("details");
  details.open = openSteps.has(entry.id);
  details.ontoggle = () => openSteps[details.open ? "add" : "delete"](entry.id);
  details.append(element("summary", "Steps and timing"), stepList(entry));
  card.append(head, details);
  return card;
}

function renderRecordings() {
  const wanted = $("recording-search").value.trim().toLowerCase();
  const found = recordings.filter((entry) =>
    (recordingKind === "all" || entry.shown || entry.named)
    && entry.title.toLowerCase().includes(wanted));
  const nothing = wanted ? "No recording matches that."
    : "Nothing yet. Press «Record a task» and do it once.";
  $("recording-list").replaceChildren(...(found.length ? found.map(recordingCard)
    : [emptyRow(nothing)]));
}

async function showRecordings() {
  recordings = (await api.recordings()) || [];
  renderRecordings();
}

// MeMo gets out of sight, counts 3, 2, 1 and plays it.
async function replay(id, times = 1) {
  show("home");
  const problem = await api.replay_recording(id, times);
  if (problem) toast(problem, "error");
}

// Recording a task the user shows. The stop key, or the same button, ends it.
let removed = new Set();

function renderDemoButton(steps) {
  const recording = steps !== null && steps !== undefined;
  $("record").classList.toggle("on", recording);
  $("record-title").textContent = recording ? "Stop recording" : "Record a task";
  $("record").title = recording
    ? `${steps} steps · ${(state.prefs.RECORD_KEY || "f9").toUpperCase()} stops. Do not type passwords.` : "Show a task once, MeMo repeats it";
}

function showDemo(steps) {
  if (!steps.length) return toast("Nothing was recorded.", "error");
  removed = new Set();
  $("demo-title").value = "";
  $("demo-steps").replaceChildren(...steps.map((step, index) => {
    const row = element("li", "");
    const drop = element("button", "✕", "small");
    drop.title = "Leave this step out";
    drop.onclick = () => {
      removed.add(index);
      row.remove();
    };
    row.append(element("bdi", step), drop);
    return row;
  }));
  $("demo").showModal();
}

async function finishDemo(action) {
  $("demo").close();
  const told = await api.finish_demo($("demo-title").value, [...removed], action);
  if (told) toast(told, told.startsWith("Saved.") ? "good" : "error");
  if (action === "replay" || action === "ai") show("home");
  else if (action === "save") show("recordings");
}

$("record").onclick = async () => {
  if ($("record").classList.contains("on")) return api.stop_demo();
  const problem = await api.start_demo();
  if (problem) toast(problem, "error");
};
for (const button of document.querySelectorAll("[data-demo]")) {
  button.onclick = () => finishDemo(button.dataset.demo);
}
$("demo").oncancel = () => api.finish_demo("", [], "discard");
