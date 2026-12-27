"use strict";

// What was done, what was asked, and the files that changed.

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
