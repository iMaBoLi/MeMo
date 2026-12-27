"use strict";

// To-do list and scheduled commands.

function checkbox(checked, label, changed) {
  const box = element("input", "", "switch");
  box.type = "checkbox";
  box.checked = checked;
  box.setAttribute("aria-label", label);
  box.onchange = () => changed(box.checked);
  return box;
}

function deleteButton(remove) {
  const button = element("button", t("Delete"), "small danger");
  button.onclick = async () => {
    if (!(await ask(t("Delete this?")))) return;
    await remove();
    showTasks();
  };
  return button;
}

async function showTasks() {
  const [tasks, schedules] = [(await api.tasks()) || [], (await api.schedules()) || []];
  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local time
  const rows = tasks.map((task) => {
    const row = element("li", "", task.done ? "finished" : "");
    const text = element("div", "", "grow");
    const title = element("b", task.title);
    title.dir = "auto";
    const late = !task.done && task.due && task.due < today;
    const about = element("small", [t({ high: "High", normal: "Normal", low: "Low" }[task.priority]),
      task.due && new Date(`${task.due}T00:00`).toLocaleDateString(),
      late && t("Overdue")].filter(Boolean).join(" · "), late ? "error" : "");
    text.append(title, about);
    row.append(checkbox(task.done, t("Done"), async (done) => {
      await api.change_task(task.id, done);
      showTasks();
    }), text, deleteButton(() => api.change_task(task.id)));
    row.dataset.priority = task.priority;
    return row;
  });
  $("tasks").replaceChildren(...(rows.length ? rows : [emptyRow(t("No tasks."))]));
  const planned = schedules.map((item) => {
    const row = element("li", "");
    const text = element("div", "", "grow");
    const command = element("b", item.command);
    command.dir = "auto";
    const often = item.kind === "daily" ? t("Every day at {time}", { time: item.value })
      : t("Every {minutes} minutes", { minutes: item.value });
    text.append(command, element("small", `${often} · ` +
      t("Next: {time}", { time: new Date(item.next).toLocaleString() })));
    row.append(checkbox(item.enabled, t("On"), async (on) => {
      await api.change_schedule(item.id, on);
      showTasks();
    }), text, deleteButton(() => api.change_schedule(item.id)));
    return row;
  });
  $("schedules").replaceChildren(
    ...(planned.length ? planned : [emptyRow(t("Nothing is scheduled."))]));
}

$("task-add").onsubmit = async (event) => {
  event.preventDefault();
  if (!$("task-title").value.trim()) return;
  const problem = await api.add_task($("task-title").value, $("task-priority").value,
    $("task-due").value);
  if (problem) return toast(problem, "error");
  $("task-title").value = "";
  showTasks();
};
$("schedule-kind").onchange = () => {
  const every = $("schedule-kind").value === "every";
  Object.assign($("schedule-value"), { type: every ? "number" : "time", min: every ? 5 : "",
    max: every ? 1440 : "", value: every ? "60" : "" });
};
$("schedule-add").onsubmit = async (event) => {
  event.preventDefault();
  const problem = await api.add_schedule($("schedule-command").value, $("schedule-kind").value,
    $("schedule-value").value);
  $("schedule-result").textContent = t(problem);
  if (!problem) $("schedule-command").value = "";
  showTasks();
};

