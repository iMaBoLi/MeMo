"use strict";

// What MeMo may use, and how much it asks first.

function accessRow(group, never) {
  const row = element("label", "", "row");
  const label = element("span", group.title);
  if (group.level === "ask") label.append(element("span", "Always asks", "chip"));
  if (group.level === "always" && !never) label.append(element("span", "Never asks", "chip bad"));
  label.append(element("small", group.description));
  const toggle = element("input", "", "switch");
  toggle.type = "checkbox";
  toggle.checked = group.level !== "off";
  toggle.onchange = async () => {
    await api.set_permission(group.id, toggle.checked ? (never ? "always" : "normal") : "off");
    showPermissions();
  };
  row.append(label, toggle);
  return row;
}

async function showPermissions() {
  const groups = (await api.permissions()) || [];
  const enabled = groups.filter((group) => group.level !== "off");
  const never = enabled.length > 0 && enabled.every((group) => group.level === "always");
  const mode = never ? "never" : state.prefs.ASK;
  for (const button of document.querySelectorAll("[data-mode]")) {
    button.classList.toggle("active", button.dataset.mode === mode);
    button.setAttribute("aria-checked", String(button.dataset.mode === mode));
  }
  $("permissions").replaceChildren(...groups.map((group) => accessRow(group, never)));
  showPreferences();
}

for (const button of document.querySelectorAll("[data-mode]")) {
  button.onclick = async () => {
    const mode = button.dataset.mode;
    if (mode === "never" && !(await ask(
      "Let MeMo do everything without asking, including deleting files and shutting down?"))) {
      return;
    }
    await api.set_access_mode(mode);
    if (mode !== "never") state.prefs.ASK = mode;
    showPermissions();
  };
}
