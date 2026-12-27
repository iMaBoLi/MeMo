"use strict";

// What was done, what was asked, and the files that changed.

let actions = [];
let commands = [];
let changes = [];
let recordings = [];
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

const day = (time) => new Date(time).toLocaleDateString(undefined,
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
  what.append(head, element("small", new Date(entry.time).toLocaleString()), full);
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

// A recorded task: play it again, give it a name, or forget it.
function recordingRow(entry) {
  const row = element("li", "", "entry");
  const what = element("details", "", "grow");
  const head = element("summary", "");
  const title = element("div", "", "grow");
  title.dir = "auto";
  title.append(element("b", entry.title), element("small", `${entry.steps.length} ${t("steps")}`));
  head.append(title, element("small", clock(entry.time)));
  const steps = element("pre", entry.steps.map((step, index) =>
    `${index + 1}. ${readable(step.tool)} ${Object.values(step.args).flat().join(" ")}`).join("\n"));
  steps.dir = "ltr";
  what.append(head, steps);
  const again = element("button", t("Replay"), "small primary");
  again.disabled = state.phase !== "ready";
  again.onclick = () => replay(entry.id);
  const rename = element("button", t("Rename"), "small");
  rename.onclick = () => {
    const box = element("input");
    box.value = entry.title;
    box.dir = "auto";
    box.onkeydown = async (event) => {
      if (event.key === "Escape") return renderHistory();
      if (event.key !== "Enter" || event.isComposing) return;
      await api.rename_recording(entry.id, box.value);
      showHistory();
    };
    what.replaceWith(box);
    box.className = "grow";
    box.focus();
  };
  const remove = element("button", t("Delete"), "small danger");
  remove.onclick = async () => {
    if (!(await ask(t("Delete this recording?")))) return;
    await api.delete_recording(entry.id);
    showHistory();
  };
  row.append(what, again, rename, remove);
  return row;
}

// MeMo gets out of sight, counts 3, 2, 1 and plays it.
async function replay(id) {
  show("home");
  const problem = await api.replay_recording(id);
  if (problem) toast(problem, "error");
}

// The tasks the user recorded, or gave a name, in a list of their own.
async function showShown() {
  const mine = ((await api.recordings()) || []).filter((entry) => entry.shown || entry.named);
  $("shown-list").replaceChildren(...mine.map((entry) => {
    const row = element("li", "");
    const what = element("bdi", "");
    what.append(element("b", entry.title), element("small", `${entry.steps.length} ${t("steps")}`));
    const play = tool("play", "Play", () => {
      $("shown").close();
      replay(entry.id);
    });
    play.classList.add("primary");
    play.innerHTML = '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>';
    const remove = tool("trash", "Delete", async () => {
      $("shown").close();
      if (await ask(t("Delete this recording?"))) await api.delete_recording(entry.id);
      showShown();
    });
    row.append(what, play, remove);
    return row;
  }));
  if (!mine.length) $("shown-list").append(element("li", "Nothing yet. Press «Record a task» first.", "muted"));
  if (!$("shown").open) $("shown").showModal();
}
$("shown-open").onclick = showShown;
$("shown-close").onclick = () => $("shown").close();

function renderHistory() {
  const wanted = $("history-search").value.trim().toLowerCase();
  const outcome = $("history-filter").value;
  const acts = historyTab === "actions";
  $("history-filter").hidden = !acts;
  $("history-clear").hidden = historyTab === "changes" || historyTab === "recordings";
  const list = { actions, commands, changes, recordings }[historyTab];
  const found = list.filter((entry) => {
    const text = acts
      ? `${entry.tool} ${t(readable(entry.tool))} ${Object.values(entry.args).flat().join(" ")}`
      : entry.title ?? entry.text ?? entry.path;
    return text.toLowerCase().includes(wanted) && (!acts || !outcome || entry.outcome === outcome);
  });
  const rows = [];
  let last = "";
  for (const entry of found) {
    const date = day(entry.time);
    if (date !== last) rows.push(element("li", date, "day"));
    last = date;
    const make = { actions: actionRow, commands: commandRow, changes: changeRow,
      recordings: recordingRow }[historyTab];
    rows.push(make(entry));
  }
  const nothing = { actions: "No actions yet.", commands: "No commands yet.",
    changes: "No file changes to undo.",
    recordings: "No recordings yet. Every task that does something is recorded." }[historyTab];
  $("history").replaceChildren(...(rows.length ? rows : [emptyRow(t(nothing))]));
}

async function showHistory() {
  [actions, commands] = [(await api.history()) || [], (await api.command_history()) || []];
  changes = (await api.changes()) || [];
  recordings = (await api.recordings()) || [];
  renderHistory();
}

// Recording a task the user shows. F9, or the same button, ends it.
let removed = new Set();

function renderDemoButton(steps) {
  const recording = steps !== null && steps !== undefined;
  $("record").classList.toggle("on", recording);
  $("record-title").textContent = recording ? "Stop recording" : "Record a task";
  $("record-hint").textContent = recording
    ? `${steps} steps · F9 stops. Do not type passwords.` : "Show it once, MeMo repeats it";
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
