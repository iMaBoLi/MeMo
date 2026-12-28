"use strict";

// Appearance, preferences and the search over settings.

// Appearance follows the saved choices; "system" follows the operating system.
let shownLook = "";

function applyLook() {
  const system = darkSystem.matches;
  const look = [JSON.stringify(state.prefs), system].join();
  if (look === shownLook) return;
  shownLook = look;
  applyAppearance(state.prefs);
  showPreferences(); // the switches on the main page show the saved choices too
  // Only the main window: the panel at the top of the screen has a fixed size.
  document.body.style.setProperty("--zoom", String(Number(state.prefs.UI_SCALE || 100) / 100));
  $("theme-toggle").querySelector("use")
    .setAttribute("href", document.body.dataset.theme === "dark" ? "#i-sun" : "#i-moon");
  $("nav-toggle").setAttribute("aria-expanded", String(document.body.dataset.nav !== "off"));
}

function showPreferences() {
  for (const control of document.querySelectorAll("[data-pref]")) {
    const value = state.prefs[control.dataset.pref];
    if (control.type === "checkbox") control.checked = value === "on";
    else control.value = value;
  }
  for (const button of document.querySelectorAll("[data-choice] button")) {
    const on = state.prefs[button.parentElement.dataset.choice] === button.dataset.value;
    button.classList.toggle("active", on);
    button.setAttribute("aria-pressed", String(on));
  }
}

async function setPreference(name, value) {
  state.prefs[name] = value;
  applyLook();
  showPreferences();
  await api.set_preference(name, value);
}

// The left panel, put away to give the page the whole window.
function toggleMenu() {
  if (state) setPreference("SIDE_MENU", document.body.dataset.nav === "off" ? "on" : "off");
}

async function fillSettings() {
  const about = await api.environment();
  if (about) {
    await fillMicrophones(about);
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
  form.LOCAL_GPU.value = state.settings.gpu;
  form.LLM_API_KEY.value = "";
  form.LLM_API_KEY.placeholder = state.settings.keys ? `${state.settings.keys} saved` : "";
}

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

async function fillMicrophones(about) {
  const names = (about || (await api.environment()))?.microphones || [];
  for (const select of [$("microphones"), $("test-microphones")]) {
    select.replaceChildren(new Option(t("System default"), ""),
      ...names.map((name) => new Option(name, name)));
    select.value = state.prefs.MIC_DEVICE;
  }
}
