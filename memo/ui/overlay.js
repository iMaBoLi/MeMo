// Draws one desktop window. Its name is the part after # in the address.
"use strict";

const NAME = location.hash.slice(1);
const root = document.getElementById("root");
let api = null;
let shown = "";
let language = "en";
let opened = "";
let said = "";

function make(tag, text = "", className = "") {
  const found = document.createElement(tag);
  if (text !== "") found.textContent = text;
  if (className) found.className = className;
  return found;
}

function own(tag, text, className) {
  const found = make(tag, text, className);
  found.dataset.raw = "";
  found.dir = "auto";
  return found;
}

async function act(action, value = "") {
  const answer = await api.act(action, value);
  if (answer) flash(t(answer));
  shown = "";
  await refresh();
}

function flash(message) {
  const found = make("div", message, "card bubble");
  root.firstElementChild?.append(found);
  setTimeout(() => found.remove(), 4000);
}

// Drawings for the small buttons, so they look the same on every computer.
const GLYPHS = { close: "M6 6l12 12M18 6L6 18", done: "M5 12l5 5 9-10",
  bell: "M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4" };

function glyph(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", GLYPHS[name]);
  svg.append(path);
  return svg;
}

function iconPress(name, label, run) {
  const found = press("", run, "icon-button");
  found.title = t(label);
  found.setAttribute("aria-label", t(label));
  found.append(glyph(name));
  return found;
}

function reminder(one) {
  const found = make("div", "", "line reminder");
  found.append(glyph("bell"), own("span", `${one.at} ${one.text}`));
  return found;
}

function press(label, run, className = "") {
  const found = make("button", t(label), className);
  found.type = "button";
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
    if (moved < 5) onclick?.();
    else api.dropped();
  };
}

function entry(placeholder, send) {
  const found = make("form");
  const input = make("input");
  input.placeholder = t(placeholder);
  input.dir = "auto";
  found.append(input);
  found.onsubmit = (event) => {
    event.preventDefault();
    const value = input.value.trim();
    input.value = "";
    input.blur();
    if (value) send(value);
  };
  return found;
}

// The character: one drawing per look; the mouth and eyes follow the state.
const MOUTHS = {
  idle: "M38 63 Q50 70 62 63", listening: "M42 64 Q50 72 58 64 Q50 60 42 64",
  thinking: "M40 66 L60 64", working: "M42 65 L58 65", waiting: "M44 66 a6 6 0 1 0 12 0 a6 6 0 1 0 -12 0",
  success: "M34 60 Q50 80 66 60", error: "M38 70 Q50 58 62 70",
};
const BODIES = {
  orb: '<circle cx="50" cy="50" r="38" fill="url(#g)"/><ellipse cx="38" cy="32" rx="14" ry="8" fill="#fff" opacity=".35"/>',
  robot: '<line x1="50" y1="6" x2="50" y2="18" stroke="url(#g)" stroke-width="4"/><circle cx="50" cy="7" r="5" fill="url(#g)"/><rect x="14" y="18" width="72" height="66" rx="18" fill="url(#g)"/><rect x="6" y="40" width="8" height="22" rx="4" fill="url(#g)"/><rect x="86" y="40" width="8" height="22" rx="4" fill="url(#g)"/>',
  cat: '<path d="M16 46 L18 8 L40 24 Z M84 46 L82 8 L60 24 Z" fill="url(#g)"/><circle cx="50" cy="52" r="36" fill="url(#g)"/><path d="M8 56 H28 M8 66 H28 M72 56 H92 M72 66 H92" stroke="#fff" stroke-width="1.5" opacity=".7"/>',
  ghost: '<path d="M16 88 V48 a34 34 0 0 1 68 0 V88 l-11 -8 -11 8 -12 -8 -11 8 -11 -8 Z" fill="url(#g)"/>',
};

function face(view) {
  const found = make("div", "", `face ${view.state}`);
  const look = BODIES[view.look] ? view.look : "orb";
  // Fixed drawings and state names only: nothing here comes from the user.
  const eyes = look === "orb" ? ""
    : '<circle class="eye" cx="37" cy="46" r="6" fill="#fff"/><circle class="eye" cx="63" cy="46" r="6" fill="#fff"/>'
      + `<path d="${MOUTHS[view.state] || MOUTHS.idle}" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/>`;
  found.innerHTML = '<div class="halo"></div><svg viewBox="0 0 100 100"><defs><radialGradient id="g" cx=".35" cy=".3" r=".9">'
    + '<stop offset="0" style="stop-color:var(--c1)"/><stop offset="1" style="stop-color:var(--c2)"/></radialGradient></defs>'
    + BODIES[look] + eyes + "</svg>";
  if (view.says) found.append(make("span", t(view.says), "says"));
  draggable(found, () => api.expand(!view.open).then(() => { shown = ""; refresh(); }));
  return found;
}

function orb(view) {
  const box = make("div", "", "assistant");
  box.append(face(view));
  if (view.confirm.id) {
    const ask = make("div", "", "card bubble toolbar");
    ask.append(make("span", t(view.confirm.tool)),
      press("Approve", () => act("approve"), "primary"), press("Deny", () => act("deny")));
    box.append(ask);
  }
  if (view.bubble) {
    box.append(own("div", view.bubble, view.bubble === said ? "card bubble" : "card bubble fresh"));
  }
  said = view.bubble;
  if (view.open) {
    const panel = make("div", "", "card panel");
    if (view.task) panel.append(own("small", view.task));
    if (view.step) panel.append(make("small", t(view.step)));
    panel.append(entry("Type a command", (value) => act("command", value)));
    const tools = make("div", "", "toolbar");
    tools.append(press("Microphone", () => act("listen")), press("Stop", () => act("stop")),
      press("Open MeMo", () => act("open")), press("Hide", () => act("hide")));
    panel.append(tools);
    box.append(panel);
  }
  return box;
}

function widget(title, ...content) {
  const box = make("section", "", "card widget");
  const header = make("header");
  header.append(title, iconPress("close", "Close", () => act("hide")));
  draggable(header);
  const body = make("div", "", "body");
  body.append(...content);
  box.append(header, body);
  return box;
}

const titled = (text) => make("span", t(text));

function line(label, value) {
  const found = make("div", "", "line");
  found.append(make("span", t(label)), value);
  return found;
}

function meters(system, wanted) {
  const found = [];
  for (const [key, label] of [["cpu", "Processor"], ["ram", "RAM"], ["gpu", "Graphics card"], ["vram", "Graphics memory"]]) {
    if (!wanted.includes(key === "vram" ? "gpu" : key)) continue;
    const value = system[key];
    const bar = make("div", "", "meter");
    const fill = make("i");
    fill.style.width = `${value ?? 0}%`;
    bar.append(fill);
    found.push(line(label, make("small", value === null ? "–" : `${value}%`)), bar);
  }
  return found;
}

function todo(view) {
  const found = view.tasks.map((one) => {
    const row = make("div", "", "line");
    row.append(own("span", one.due ? `${one.title} · ${one.due}` : one.title),
      iconPress("done", "Done", () => act("done", one.id)));
    return row;
  });
  found.push(...view.reminders.map(reminder));
  return found.length ? found : [make("small", t("Nothing is waiting."))];
}

function calendar(now) {
  const locale = language === "fa" ? "fa-IR-u-ca-persian" : language;
  const format = (options) => new Intl.DateTimeFormat(locale, options);
  const parts = (day) => new Intl.DateTimeFormat(
    language === "fa" ? "en-US-u-ca-persian" : "en-US", { day: "numeric" }).format(day);
  // The first day of this month, in the calendar that is shown.
  const first = new Date(now);
  first.setDate(first.getDate() - (parseInt(parts(now), 10) - 1));
  const grid = make("div", "", "calendar");
  const start = language === "fa" ? 6 : 1; // Saturday in Iran, else Monday
  const lead = (first.getDay() - start + 7) % 7;
  for (let i = 0; i < 7; i += 1) {
    const day = new Date(first);
    day.setDate(day.getDate() - lead + i);
    grid.append(make("b", format({ weekday: "narrow" }).format(day)));
  }
  for (let i = 0; i < lead; i += 1) grid.append(make("span"));
  const day = new Date(first);
  do {
    grid.append(make("span", format({ day: "numeric" }).format(day),
      day.toDateString() === now.toDateString() ? "today" : ""));
    day.setDate(day.getDate() + 1);
  } while (parseInt(parts(day), 10) !== 1);
  return [make("div", format({ timeStyle: "short" }).format(now), "big"),
    make("div", format({ dateStyle: "full" }).format(now), "muted"), grid];
}

const WINDOWS = {
  orb,
  hud(view) {
    const { fields, status } = view;
    const found = [];
    if (fields.includes("state")) {
      found.push(line("State", make("b", t(view.state))));
      if (view.task) found.push(own("small", view.task));
      if (view.step) found.push(make("small", t(view.step)));
    }
    if (fields.includes("microphone")) found.push(line("Microphone", make("small", t(status.microphone ? "On" : "Off"))));
    if (fields.includes("model")) found.push(line("Active model", own("small", status.model)));
    found.push(...meters(view.system, fields));
    if (fields.includes("tasks")) found.push(...view.tasks.map((one) => own("div", `• ${one.title}`)));
    if (fields.includes("reminders")) found.push(...view.reminders.map(reminder));
    return widget(titled("MeMo"), ...found);
  },
  clock: () => widget(titled("Clock and calendar"), ...calendar(new Date())),
  notes(view) {
    return widget(titled("Quick notes"), entry("Write a note and press Enter", (value) => act("note", value)),
      ...view.notes.map((text) => own("div", text)));
  },
  tasks(view) {
    return widget(titled("Tasks and reminders"), entry("Add a task and press Enter", (value) => act("task", value)),
      ...todo(view));
  },
  system: (view) => widget(titled("System status"), ...meters(view.system, ["cpu", "ram", "gpu"])),
  status(view) {
    return widget(titled("MeMo status"), line("State", make("b", t(view.state))),
      line("Active model", own("small", view.status.model)),
      line("Microphone", press(view.status.microphone ? "On" : "Off", () => act("listen"))),
      own("small", view.task || ""));
  },
};

// The status box: always above every program, one line of what MeMo is doing.
const STATES = { idle: "Ready", listening: "Listening", thinking: "Thinking", working: "Working",
  waiting: "Waiting for you", success: "Done", error: "Something went wrong" };
WINDOWS.pill = (view) => {
  const { status } = view;
  const starting = status.phase !== "ready";
  const box = make("section", "", `card pill ${starting ? "thinking" : view.state}`);
  const text = make("div", "", "said");
  text.append(make("b", t(starting ? "Starting…" : STATES[view.state] || "Ready")));
  const detail = [view.step && t(view.step), view.task].filter(Boolean).join(" · ");
  if (detail) text.append(own("small", detail));
  const mic = press(status.microphone ? "🎙" : "🔇", () => act("listen"));
  mic.title = t("Microphone");
  const stop = press("■", () => act("stop"));
  stop.title = t("Stop");
  const open = press("↗", () => act("open"));
  open.title = t("Open MeMo");
  box.append(make("i", "", "dot"), text, mic, stop, open);
  draggable(box);
  return box;
};

WINDOWS.selection = (view) => {
  const box = make("section", "", "card widget");
  const head = make("header");
  head.append(own("span", view.text), iconPress("close", "Close", () => act("hide")));
  draggable(head);
  const tools = make("div", "", "toolbar");
  tools.append(...view.actions.map(([key, label]) => press(label, async (event) => {
    event.target.disabled = true;
    await act("run", key);
  })));
  box.append(head, tools);
  if (view.result) {
    const body = make("div", "", "body");
    body.append(own("div", view.result, "answer"));
    box.append(body, press("Copy", () => act("copy")));
  }
  return box;
};

// The frozen screen; dragging marks the part that is wanted.
WINDOWS.region = (view) => {
  const frame = make("div", "", "picker");
  const picture = make("img");
  picture.src = view.picture || "";
  picture.draggable = false;
  const mark = make("i");
  mark.hidden = true;
  const at = (event) => [event.clientX / frame.clientWidth, event.clientY / frame.clientHeight];
  let from = null;
  let area = null;
  frame.onpointerdown = (event) => {
    from = at(event);
    frame.setPointerCapture(event.pointerId);
  };
  frame.onpointermove = (event) => {
    if (!from) return;
    const to = at(event);
    area = [Math.min(from[0], to[0]), Math.min(from[1], to[1]),
      Math.max(from[0], to[0]), Math.max(from[1], to[1])];
    mark.hidden = false;
    Object.assign(mark.style, { left: `${area[0] * 100}%`, top: `${area[1] * 100}%`,
      width: `${(area[2] - area[0]) * 100}%`, height: `${(area[3] - area[1]) * 100}%` });
  };
  frame.onpointerup = () => {
    from = null;
    if (area) act("select", area.join(","));
  };
  frame.append(picture, mark, make("p", t("Drag over the part you mean. Esc cancels."), "card hint"));
  return frame;
};

WINDOWS.regionask = (view) => {
  const picture = make("img", "", "crop");
  picture.src = view.picture || "";
  const tools = make("div", "", "toolbar");
  tools.append(...(view.asks || []).map(([key, label]) => press(label, () => act(key))));
  return widget(titled("Screen selection"), picture, tools,
    entry("Ask about this part", (value) => act("question", value)),
    own("div", view.answer || "", "answer"),
    entry("Name this area to save it", (value) => act("keep", value)));
};

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && api) act("hide");
});

function custom(view) {
  const one = view.custom;
  let body;
  if (one.kind === "commands") {
    body = one.content.split("\n").filter(Boolean).map((text) => {
      const found = own("button", text);
      found.onclick = () => act("command", text);
      return found;
    });
  } else if (one.kind === "countdown") {
    body = [make("div", String(one.days), "big"), make("div", t("days left"), "muted"), own("div", one.content, "muted")];
  } else {
    body = [own("div", one.content)];
  }
  return widget(own("span", one.title), ...body);
}

async function refresh() {
  const view = await api.view();
  if (!view?.name) return;
  const wanted = view.prefs?.UI_LANGUAGE || "en";
  if (wanted !== language) {
    language = wanted;
    setLanguage(language, ["en", "fa"].includes(language) ? undefined : await api.language(language));
  }
  applyAppearance(view.prefs || {}, view.look || {}, { overlay: view.name });
  root.style.opacity = view.opacity / 100;
  root.classList.toggle("still", !view.motion || view.prefs?.ANIMATIONS === "off");
  // Redraw only when something changed, and never under the user's typing.
  const key = JSON.stringify([view, NAME === "clock" ? new Date().getMinutes() : 0, language]);
  if (key === shown || document.activeElement?.value) return;
  const typing = document.activeElement?.tagName === "INPUT";
  shown = key;
  // A window moves when it opens, not every time its figures change.
  const state = `${view.name}:${Boolean(view.open)}`;
  root.classList.toggle("opening", state !== opened);
  opened = state;
  root.replaceChildren((WINDOWS[view.name] || custom)(view));
  if (typing) root.querySelector("input")?.focus();
}

window.addEventListener("pywebviewready", () => {
  api = window.pywebview.api;
  refresh();
  setInterval(refresh, 500);
});
