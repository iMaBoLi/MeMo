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

// One message for each command, rewritten in place while MeMo works on it.
let progress = null;

function progressMessage() {
  const line = item($("log"), "", "action running");
  const dots = element("div", "", "dots"); // shown until there is something to say
  dots.append(element("i"), element("i"), element("i"));
  line.append(words("div", "", "rewritten"), words("div", "", "said"), words("div", "", "step"), dots);
  line.count = 0;
  return line;
}

function replayButton(id) {
  const button = element("button", t("Replay"), "small replay");
  button.onclick = () => replay(id);
  return button;
}

function report({ rewritten, said, step }) {
  const follow = atEnd();
  progress ||= progressMessage();
  const [asked, note, now] = progress.children;
  if (rewritten) asked.textContent = rewritten;
  if (said) note.textContent = said.trim();
  if (step) {
    progress.count += 1;
    now.textContent = `${progress.count}. ${step}`;
    // Start the entrance of the new step again.
    now.classList.remove("changed");
    void now.offsetWidth;
    now.classList.add("changed");
  }
  progress.raw = [...progress.children].filter((part) => part.tagName !== "BUTTON").map((part) => part.textContent).filter(Boolean).join("\n");
  progress.classList.toggle("thinking", !progress.raw);
  if (follow) progress.scrollIntoView({ block: "nearest" });
}

// The task was recorded: its message can play it again.
function offerReplay(id) {
  progress?.append(replayButton(id));
}

function endProgress(kind = "") {
  if (!progress) return;
  if (!progress.raw) progress.remove(); // nothing was done: only the waiting dots
  progress.classList.remove("running");
  if (kind) progress.classList.add(kind);
  progress = null;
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

// One press for the things asked for most.
const QUICK_ACTIONS = [
  ["i-search", "Explain screen", "what is on my screen"],
  ["i-edit", "Screenshot", "take a screenshot"],
  ["i-volume", "Volume 50%", "volume 50"],
  ["i-mute", "Mute", "mute"],
  ["i-play", "Play / pause", "play"],
  ["i-next", "Next song", "next song"],
  ["i-tasks", "My notes", "read my notes"],
  ["i-lock", "Lock screen", "lock the screen"],
  ["i-history", "Time", "what time is it"],
];

$("quick").replaceChildren(...QUICK_ACTIONS.map(([picture, label, command]) => {
  const button = element("button");
  button.type = "button";
  button.append(icon(picture), element("span", t(label)));
  button.onclick = () => send(command);
  return button;
}));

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
  box.style.height = `${Math.min(box.scrollHeight, 160)}px`;
}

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
  const earlier = stored("recent-commands");
  if ($("text").value && $("text").value !== earlier[recalled]) return; // editing: move the caret
  recalled = Math.max(-1, Math.min(earlier.length - 1, recalled + (up ? 1 : -1)));
  event.preventDefault();
  setComposer(earlier[recalled] || "");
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
