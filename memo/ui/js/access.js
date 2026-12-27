"use strict";

// What MeMo may do without asking.

const LEVELS = [["always", "Do without asking"], ["normal", "Normal"], ["ask", "Ask"],
  ["off", "Off"]];
let accessGroups = [];

async function setPermission(groups, level) {
  for (const group of groups) await api.set_permission(group, level);
  showPermissions();
}

function permissionRow(group) {
  const row = element("div", "", `card permission ${group.level}`);
  const label = element("div", "", "grow");
  label.append(element("b", t(group.title)), element("small", t(group.description)));
  const choice = element("div", "", "segmented wrap");
  for (const [level, text] of LEVELS) {
    const button = element("button", t(text), group.level === level ? `active ${level}` : "");
    button.setAttribute("aria-pressed", String(group.level === level));
    button.onclick = () => setPermission([group.id], level);
    choice.append(button);
  }
  row.append(label, choice);
  return row;
}

function drawPermissions() {
  const wanted = $("access-search").value.trim().toLowerCase();
  const rows = accessGroups.filter((group) => !wanted
    || `${group.title} ${group.description} ${t(group.title)} ${t(group.description)}`
      .toLowerCase().includes(wanted)).map(permissionRow);
  $("permissions").replaceChildren(...rows);
}

async function showPermissions() {
  accessGroups = (await api.permissions()) || [];
  drawPermissions();
  const count = (level) => accessGroups.filter((group) => group.level === level).length;
  $("access-summary").textContent = t(
    "{always} without asking · {normal} normal · {ask} ask first · {off} off",
    { always: count("always"), normal: count("normal"), ask: count("ask"), off: count("off") });
  for (const button of document.querySelectorAll("[data-all]")) {
    button.onclick = () => {
      const level = button.dataset.all;
      if (level === "always" && !confirm(t(
        "Let MeMo do everything without asking, including deleting files and shutting down?"))) {
        return;
      }
      setPermission(accessGroups.map((group) => group.id), level);
    };
  }
}

$("access-search").oninput = drawPermissions;
