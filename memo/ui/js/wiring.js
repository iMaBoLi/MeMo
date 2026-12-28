"use strict";

// Connects buttons and keys, then starts. Loaded last.

document.addEventListener("keydown", (event) => {
  // event.code, so the shortcut also works with any keyboard layout.
  if ((event.ctrlKey || event.metaKey) && event.code === "KeyK") {
    event.preventDefault();
    $("palette").open ? $("palette").close() : openPalette();
  }
  if ((event.ctrlKey || event.metaKey) && event.code === "KeyB") {
    event.preventDefault();
    toggleMenu();
  }
});


for (const button of document.querySelectorAll("nav button[data-view]")) {
  button.onclick = () => show(button.dataset.view);
}

$("nav-toggle").onclick = toggleMenu;
$("theme-toggle").onclick = () =>
  setPreference("THEME", document.body.dataset.theme === "dark" ? "light" : "dark");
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
choices("model-kind", "kind", (value) => {
  modelKind = value;
  $("add-result").textContent = "";
  renderModels();
});
choices("recording-kind", "kind", (value) => {
  recordingKind = value;
  renderRecordings();
});
$("recording-search").oninput = renderRecordings;
choices("history-tab", "tab", (value) => {
  historyTab = value;
  renderHistory();
});
choices("settings-tabs", "tab", (value) => {
  settingsTab = value;
  $("settings-search").value = "";
  filterSettings();
});
$("history-filter").onchange = renderHistory;
$("memory-search").oninput = renderFacts;
$("settings-search").oninput = filterSettings;
for (const button of document.querySelectorAll("[data-import]")) {
  button.onclick = () => api.import_models(button.dataset.import === "folder");
}
$("choose").onclick = () => show("models");
$("setup-done").onclick = () => {
  testing = false;
  render();
};
for (const list of [$("pick-llm"), $("pick-stt")]) {
  list.onchange = () => api.choose($("pick-llm").value, $("pick-stt").value);
}
$("fetch-cancel").onclick = () => api.cancel_fetch();
$("add-model").onsubmit = async (event) => {
  event.preventDefault();
  const repo = $("add-repo").value.trim();
  if (!repo) return;
  $("add-result").textContent = "Looking it up…";
  const result = await api.add_model(repo, modelKind);
  $("add-result").textContent = result;
  if (result.startsWith("Added")) $("add-repo").value = "";
  picksFor = "";
  showModels();
};
$("install").onclick = () => {
  testing = true;
  api.install();
};
$("approve").onclick = () => answer(true);
$("deny").onclick = () => answer(false);
$("confirm").oncancel = () => api.answer(confirmId, false);
$("orb").onclick = () => api.listen(!state.listening);
$("stop").onclick = () => api.stop();
$("always").onchange = () => setPreference("WAKE_WORD", $("always").checked ? "off" : "on");
$("resume").onclick = () => api.resume();

for (const control of document.querySelectorAll("[data-pref]")) {
  control.onchange = () => {
    const value = control.type === "checkbox" ? (control.checked ? "on" : "off") : control.value;
    setPreference(control.dataset.pref, value);
  };
}
for (const button of document.querySelectorAll("[data-choice] button")) {
  button.onclick = () => setPreference(button.parentElement.dataset.choice, button.dataset.value);
}
$("copy").onclick = () => {
  copyText([...$("log").children]
    .map((line) => (line.dataset.who ? `${line.dataset.who}: ${line.raw}` : line.raw))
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
  $("settings-result").textContent = t(await api.export_settings());
};
$("settings-load").onclick = async () => {
  const result = await api.load_settings_file();
  $("settings-result").textContent = t(result);
  // Give the restart a moment, then show the loaded choices.
  if (result) setTimeout(fillSettings, 600);
};
$("settings-reset").onclick = async () => {
  if (!(await ask(t("Put every setting back to its default?")))) return;
  $("settings-result").textContent = t(await api.reset_settings());
  setTimeout(fillSettings, 600);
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

orb = new Orb($("core"));
$("boot-retry").onclick = () => api.install();
$("boot-models").onclick = () => show("models");
$("boot-settings").onclick = () => show("settings");

function connect() {
  if (api) return;
  api = window.pywebview.api;
  poll();
}
// The bridge may be ready before this script runs, or after.
if (window.pywebview?.api?.poll) connect();
window.addEventListener("pywebviewready", connect);
