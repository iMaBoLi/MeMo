"use strict";

// The conversation and the box to write in.

// The window's own clipboard is refused in some places, so the program does the copying.
async function copyText(text) {
  if (await api.clipboard_write(text)) toast("Copied.", "good");
}

// Text between ``` marks is shown as a block of code.
function formatMessage(body, text) {
  const parts = text.split(/```[\w+-]*\n?/);
  body.replaceChildren(...parts.map((part, index) =>
    index % 2 ? element("pre", part.replace(/\n$/, "")) : document.createTextNode(part)));
}

function tool(icon, title, act) {
  const button = element("button", "", "small icon");
  button.type = "button";
  button.title = t(title);
  button.setAttribute("aria-label", t(title));
  button.innerHTML = `<svg><use href="#i-${icon}"/></svg>`; // our own fixed icon names
  button.onclick = act;
  return button;
}

// The name and time above a message.
function sign(line, who, time = Date.now()) {
  line.dataset.who = who;
  line.dataset.time = clock(time);
}

// Follow the conversation, unless the user has scrolled up to read.
const atEnd = () => $("log").scrollHeight - $("log").scrollTop - $("log").clientHeight < 60;

function say(text, kind, time) {
  const follow = atEnd() || kind === "you";
  const line = item($("log"), "", kind);
  if (kind === "you" || kind === "reply") sign(line, kind === "you" ? t("You") : "MeMo", time);
  const body = element("div", "", "body");
  body.dir = "auto";
  line.raw = text;
  formatMessage(body, text);
  line.append(body);
  if (kind !== "action") {
    const tools = element("div", "", "tools");
    tools.append(tool("copy", "Copy", () => copyText(line.raw)));
    if (kind === "you") {
      tools.append(tool("edit", "Edit and send again", () => setComposer(line.raw)),
        tool("repeat", "Send again", () => send(line.raw)));
    }
    line.append(tools);
  }
  if (follow) line.scrollIntoView({ block: "nearest" });
  return line;
}

// One card for each command, filled in while MeMo works on it.
let progress = null;

const STEPS_SHOWN = 50; // the card keeps the latest ones

function progressMessage() {
  const line = item($("log"), "", "action task-card running unfolded");
  const head = element("button", "", "task-head");
  head.type = "button";
  head.disabled = true; // nothing to fold before there are steps
  head.setAttribute("aria-expanded", "true");
  const badge = element("span", "", "task-badge");
  badge.innerHTML = '<svg viewBox="0 0 24 24"><path class="tick" d="M5 12.5l4.5 4.5L19 7.5"/>' +
    '<path class="cross" d="M7 7l10 10M17 7L7 17"/></svg>'; // our own fixed drawing
  head.append(badge, element("span", "Thinking…", "task-label"), element("span", "", "task-meta"),
    element("i", "", "task-chevron"));
  head.onclick = () => fold(line, line.classList.contains("unfolded"));
  const wrap = element("div", "", "trail-wrap");
  wrap.append(element("div", "", "trail"));
  line.append(head, words("div", "", "rewritten"), words("div", "", "said"), wrap);
  line.count = 0;
  return line;
}

const part = (line, name) => line.querySelector(`.${name}`);

function fold(line, folded) {
  line.classList.toggle("unfolded", !folded);
  part(line, "task-head").setAttribute("aria-expanded", String(!folded));
}

function addTrail(line, text) {
  const trail = part(line, "trail");
  const step = element("div", "", "trail-step");
  step.append(element("i"), words("span", text));
  trail.append(step);
  if (trail.children.length > STEPS_SHOWN) trail.firstChild.remove();
  part(line, "task-head").disabled = false;
  trail.scrollTop = trail.scrollHeight;
}

// The count of steps and how long the task has been going.
function describe(line) {
  const facts = [];
  if (line.count) facts.push(line.count === 1 ? "1 step" : `${line.count} steps`);
  if (line.started) facts.push(seconds(Math.round((Date.now() - line.started) / 1000)));
  setText(part(line, "task-meta"), facts.join(" · "));
}

function remember(line) {
  line.raw = [part(line, "rewritten").textContent, part(line, "said").textContent,
    ...[...line.querySelectorAll(".trail-step span")].map((step) => step.textContent)].filter(Boolean).join("\n");
}

// How the task ended: "finished", "failed", or neither.
function settle(line, kind) {
  clearInterval(line.timer);
  line.classList.remove("running");
  if (kind) line.classList.add(kind);
  setText(part(line, "task-label"), kind === "failed" ? "Not finished" : "Done");
  describe(line);
}

function replayButton(id) {
  const button = element("button", t("Replay"), "small replay");
  button.onclick = () => replay(id);
  return button;
}

function report({ rewritten, said, step }) {
  const follow = atEnd();
  if (!progress) {
    const line = (progress = progressMessage());
    line.started = Date.now();
    line.timer = setInterval(() => (line.isConnected ? describe(line) : clearInterval(line.timer)), 1000);
  }
  if (rewritten) part(progress, "rewritten").textContent = rewritten;
  if (said) part(progress, "said").textContent = said.trim();
  if (step) {
    progress.count += 1;
    addTrail(progress, step);
    setText(part(progress, "task-label"), "Working…");
  }
  describe(progress);
  remember(progress);
  if (follow) progress.scrollIntoView({ block: "nearest" });
}

// The task was recorded: its message can play it again.
function offerReplay(id) {
  progress?.append(replayButton(id));
}

function endProgress(kind = "") {
  const line = progress;
  if (!line) return;
  progress = null;
  clearInterval(line.timer);
  if (!line.raw) return line.remove(); // nothing was done: only the waiting card
  settle(line, kind);
  // The ticks are seen for a moment, then the steps fold away. A failure stays open.
  if (kind !== "failed") setTimeout(() => fold(line, true), 1400);
}

// The answer while it is still being written.
let writing = null;
function write(piece) {
  const follow = atEnd();
  writing ||= say("", "reply");
  writing.raw += piece;
  formatMessage(writing.firstChild, writing.raw);
  if (follow) writing.scrollIntoView({ block: "end" });
}

let suggested = false;

async function loadSuggestions() {
  if (suggested || !api.library) return;
  suggested = true;
  const titles = ["Open Chrome", "Set the volume", "Open YouTube", "What time is it"];
  const entries = (await api.library()) || [];
  $("empty").querySelector(".suggestions").replaceChildren(...titles.flatMap((title) => {
    const entry = entries.find((one) => one.title === title);
    if (!entry) return [];
    const button = element("button", bare(entry.phrase));
    button.onclick = () => api.command(button.textContent);
    return [button];
  }));
}

function setComposer(text) {
  $("text").value = text;
  grow();
  $("text").focus();
}

function grow() {
  const box = $("text");
  box.style.height = "auto";
  // On another page the box has no height to measure; leave it to the browser.
  if (box.scrollHeight) box.style.height = `${Math.min(box.scrollHeight, 160)}px`;
}

// A new window size: keep the end of the conversation in sight and refit the box.
let followed = true;
$("log").addEventListener("scroll", () => { followed = atEnd(); });
new ResizeObserver(() => {
  if (followed) $("log").scrollTop = $("log").scrollHeight;
}).observe($("log"));
window.addEventListener("resize", grow);

let recalled = -1; // which earlier command the arrow keys are showing

$("text").addEventListener("keydown", (event) => {
  // isComposing: Enter that only finishes a word of an input method sends nothing.
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("compose").requestSubmit();
    return;
  }
  const up = event.key === "ArrowUp";
  if (!up && event.key !== "ArrowDown") return;
  if ($("text").value && $("text").value !== sent[recalled]) return; // editing: move the caret
  recalled = Math.max(-1, Math.min(sent.length - 1, recalled + (up ? 1 : -1)));
  event.preventDefault();
  setComposer(sent[recalled] || "");
});

$("compose").onsubmit = async (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (!text) return;
  // What was written stays in the box until the program has taken it.
  if (!(await send(text))) return toast("The model is not ready yet. Wait a moment.", "error");
  recalled = -1;
  setComposer("");
  $("compose").classList.remove("sent");
  void $("compose").offsetWidth; // start the animation again
  $("compose").classList.add("sent");
};

$("text").oninput = () => {
  grow();
  if ($("text").value !== "/") return;
  $("text").value = "";
  openPalette("/");
};
