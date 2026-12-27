// The status box: always above every program, one line of what MeMo is doing.
// A click on it opens a text field and the latest answer.
"use strict";

const root = document.getElementById("root");
let api = null;
let shown = "";
let language = "en";
let draft = "";

const STATES = { idle: "Ready", listening: "Listening", thinking: "Thinking", working: "Working",
  waiting: "Waiting for you", success: "Done", error: "Something went wrong" };

function make(tag, text = "", className = "") {
  const found = document.createElement(tag);
  if (text !== "") found.textContent = text;
  if (className) found.className = className;
  return found;
}

// Text that comes from the user or the model is never translated.
function own(tag, text, className) {
  const found = make(tag, text, className);
  found.dataset.raw = "";
  found.dir = "auto";
  return found;
}

async function act(action, value = "") {
  const answer = await api.act(action, value);
  shown = "";
  await refresh();
  if (answer) root.firstElementChild?.append(make("div", t(answer), "note"));
}

function press(label, title, run, className = "") {
  const found = make("button", label, className);
  found.type = "button";
  found.title = t(title);
  found.onclick = run;
  return found;
}

// Drags the window by an element; a press that does not move is a click.
function draggable(element, onclick) {
  let from = null;
  let moved = 0;
  element.onpointerdown = (event) => {
    if (event.target.closest("button, input")) return;
    from = [event.screenX, event.screenY];
    moved = 0;
    element.setPointerCapture(event.pointerId);
  };
  element.onpointermove = (event) => {
    if (!from) return;
    const [dx, dy] = [event.screenX - from[0], event.screenY - from[1]];
    moved += Math.abs(dx) + Math.abs(dy);
    if (moved < 5) return;
    from = [event.screenX, event.screenY];
    api.move(dx, dy);
  };
  element.onpointerup = () => {
    if (!from) return;
    from = null;
    if (moved < 5) onclick();
    else api.dropped();
  };
}

async function expand(on) {
  await api.expand(on);
  shown = "";
  await refresh();
  if (on) root.querySelector("input")?.focus();
}

function draw(view) {
  const starting = view.phase !== "ready";
  const box = make("section", "", `card box ${starting ? "thinking" : view.state}`);
  const head = make("div", "", "head");
  const text = make("div", "", "said");
  text.append(make("b", t(starting ? "Starting…" : STATES[view.state] || "Ready")));
  const detail = [view.step && t(view.step), view.task].filter(Boolean).join(" · ");
  if (detail) text.append(own("small", detail));
  head.append(make("i", "", "dot"), text,
    press(view.microphone ? "🎙" : "🔇", "Microphone", () => act("listen")),
    press("■", "Stop", () => act("stop")), press("↗", "Open MeMo", () => act("open")));
  draggable(head, () => expand(!view.open));
  box.append(head);
  if (view.confirm.id) {
    const ask = make("div", "", "ask");
    ask.append(make("span", t(view.confirm.tool)),
      press(t("Approve"), "Approve", () => act("approve"), "primary"),
      press(t("Deny"), "Deny", () => act("deny")));
    box.append(ask);
  }
  if (!view.open) return box;
  box.append(own("div", view.reply, "reply"));
  const form = make("form");
  const input = make("input");
  input.placeholder = t("Type a command");
  input.dir = "auto";
  input.value = draft;
  input.oninput = () => { draft = input.value; };
  form.append(input);
  form.onsubmit = (event) => {
    event.preventDefault();
    const value = draft.trim();
    draft = "";
    input.value = "";
    if (value) act("command", value);
  };
  box.append(form);
  return box;
}

async function refresh() {
  const view = await api.view();
  if (!view?.prefs) return;
  const wanted = view.prefs.UI_LANGUAGE || "en";
  if (wanted !== language) {
    language = wanted;
    setLanguage(language);
  }
  applyAppearance(view.prefs);
  // A confirmation needs room for its buttons.
  if (view.confirm.id && !view.open) return expand(true);
  const key = JSON.stringify([view.phase, view.state, view.task, view.step, view.reply,
    view.confirm, view.microphone, view.open, language]);
  if (key === shown) return;
  shown = key;
  const typing = document.activeElement?.tagName === "INPUT";
  root.replaceChildren(draw(view));
  if (typing) root.querySelector("input")?.focus();
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && api) expand(false);
});

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  refresh();
  setInterval(refresh, 500);
});
