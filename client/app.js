"use strict";

const $ = (id) => document.getElementById(id);
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

// A pairing link carries the token in the fragment, which is never sent to the server.
const linked = new URLSearchParams(location.hash.slice(1)).get("token");
if (linked) {
  localStorage.setItem("token", linked);
  history.replaceState(null, "", location.pathname);
}

let socket = null;
let ready = false;
let live = false;
let recognition = null;
let speaking = false;
let confirmId = null;
let wakeLock = null;
let recorder = null;

const TITLES = {
  open_app: "Open app",
  open_url: "Open page",
  set_volume: "Set volume",
  media_control: "Media",
  lock_screen: "Lock screen",
  power: "Power",
  system_info: "System info",
  search_files: "Search files",
  list_folder: "List folder",
  read_file: "Read file",
  write_file: "Write file",
  trash_file: "Move to trash",
  type_text: "Type text",
  press_keys: "Press keys",
  see_screen: "Look at screen",
  run_command: "Run command",
  remember: "Remember",
  forget: "Forget",
};
const title = (tool) => TITLES[tool] ?? tool;

function busy(on) {
  $("busy").hidden = !on;
  if (on) $("busy").scrollIntoView();
}

function status(text) {
  $("status").textContent = text;
  $("status").classList.toggle("online", ready);
}

function addLine(text, kind) {
  $("welcome").hidden = true;
  const item = document.createElement("li");
  item.textContent = text;
  item.className = kind;
  item.dir = "auto";
  $("log").append(item);
  item.scrollIntoView();
  if (!$("busy").hidden) $("busy").scrollIntoView();
}

function send(message) {
  if (!ready) return false;
  socket.send(JSON.stringify(message));
  return true;
}

// Commands are never queued while offline: running them later could surprise the user.
function command(text) {
  if (send({ type: "command", text })) {
    addLine(text, "you");
    busy(true);
  } else addLine(`Not connected, so this was not sent: ${text}`, "error");
}

function connect() {
  const token = localStorage.getItem("token");
  $("pair").hidden = Boolean(token);
  if (!token) {
    status("Not paired");
    return;
  }
  socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  socket.onopen = () => socket.send(JSON.stringify({ type: "auth", token }));
  socket.onmessage = (event) => receive(JSON.parse(event.data));
  socket.onclose = (event) => {
    ready = false;
    busy(false);
    closeConfirm();
    if (event.code === 4401) {
      localStorage.removeItem("token");
      addLine("The token was rejected. Pair this phone again.", "error");
      stopListening();
      connect();
    } else {
      status("Reconnecting…");
      setTimeout(connect, 2000);
    }
  };
}

function receive(message) {
  if (message.type === "ready") {
    ready = true;
    status("Connected");
  } else if (message.type === "transcript") {
    addLine(message.text, "you");
    busy(true);
  } else if (message.type === "idle") {
    busy(false);
  } else if (message.type === "done") {
    addLine(message.text, "action");
  } else if (message.type === "reply") {
    busy(false);
    addLine(message.text, "reply");
    speak(message.text);
  } else if (message.type === "action") {
    const detail = Object.values(message.args).flat().join(" ").slice(0, 80);
    addLine(`${title(message.tool)}${detail ? ` · ${detail}` : ""}`, "action");
  } else if (message.type === "error") {
    busy(false);
    addLine(message.text, "error");
  } else if (message.type === "stopped") {
    busy(false);
    addLine("Stopped.", "action");
  } else if (message.type === "confirm") {
    confirmId = message.id;
    $("confirm-title").textContent = `${title(message.tool)}?`;
    $("confirm-risk").textContent = `${message.risk} risk`;
    $("confirm-risk").className = `badge ${message.risk}`;
    $("confirm-args").textContent = JSON.stringify(message.args, null, 2);
    $("confirm").showModal();
    navigator.vibrate?.(200);
  } else if (message.type === "confirm_closed" && message.id === confirmId) {
    closeConfirm();
  }
}

function closeConfirm() {
  confirmId = null;
  if ($("confirm").open) $("confirm").close();
}

function answer(approved) {
  send({ type: "confirm_reply", id: confirmId, approved });
  closeConfirm();
}

function speak(text) {
  if (!$("speak").checked || !window.speechSynthesis) return;
  // Pause the microphone so MeMo does not hear itself and obey its own reply.
  speaking = true;
  recognition?.abort();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = $("language").value;
  utterance.onend = utterance.onerror = () => {
    speaking = false;
    listen();
  };
  speechSynthesis.cancel();
  speechSynthesis.speak(utterance);
}

function listen() {
  if (!live || speaking || recognition || $("engine").value !== "browser") return;
  recognition = new Recognition();
  recognition.lang = $("language").value;
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.onresult = (event) => {
    let interim = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const text = event.results[i][0].transcript.trim();
      if (!event.results[i].isFinal) interim += `${text} `;
      else if (text && live && !speaking) command(text);
    }
    $("interim").textContent = interim;
  };
  recognition.onerror = (event) => {
    if (["not-allowed", "service-not-allowed", "language-not-supported"].includes(event.error)) {
      addLine(`Speech recognition is unavailable: ${event.error}`, "error");
      stopListening();
    }
  };
  // Browsers end recognition after silence; restart while live mode is on.
  recognition.onend = () => {
    recognition = null;
    setTimeout(listen, 300);
  };
  recognition.start();
}

function sendRecording(data) {
  if (send({ type: "audio", data, language: $("language").value })) {
    busy(true);
  } else {
    addLine("Not connected, so the recording was not sent.", "error");
  }
}

function showLive(on) {
  $("live").classList.toggle("on", on);
  $("live").setAttribute("aria-pressed", on);
  $("live").setAttribute("aria-label", on ? "Pause live voice" : "Start live voice");
  $("hint").textContent = on ? "Listening… tap to pause" : "Tap to start live voice";
  if (!on) $("live").style.setProperty("--level", 0);
}

async function startListening() {
  const useBrowser = $("engine").value === "browser";
  if (useBrowser && !Recognition) {
    addLine("This browser has no speech recognition. Choose Computer voice.", "error");
    return;
  }
  live = true;
  showLive(true);
  if (useBrowser) {
    listen();
  } else {
    const mine = new VoiceRecorder(sendRecording, () => speaking, (level) =>
      $("live").style.setProperty("--level", Math.min(1, level * 6)),
    );
    recorder = mine;
    try {
      await mine.start();
    } catch (error) {
      addLine(`The microphone is unavailable: ${error.message}`, "error");
      stopListening();
      return;
    }
  }
  wakeLock = await navigator.wakeLock?.request("screen").catch(() => null);
}

function stopListening() {
  live = false;
  showLive(false);
  $("interim").textContent = "";
  recognition?.abort();
  recorder?.stop();
  recorder = null;
  wakeLock?.release();
  wakeLock = null;
}

$("live").onclick = () => (live ? stopListening() : startListening());
$("stop").onclick = () => {
  stopListening();
  window.speechSynthesis?.cancel();
  send({ type: "stop" });
};
$("approve").onclick = () => answer(true);
$("deny").onclick = () => answer(false);
$("confirm").oncancel = (event) => {
  event.preventDefault();
  answer(false);
};
$("language").value = localStorage.getItem("language") || "fa-IR";
$("language").onchange = () => {
  localStorage.setItem("language", $("language").value);
  recognition?.abort();
};
for (const button of document.querySelectorAll("[data-quick]")) {
  button.onclick = () => {
    navigator.vibrate?.(30);
    if (!send({ type: "quick", name: button.dataset.quick })) addLine("Not connected.", "error");
  };
}
for (const chip of document.querySelectorAll("[data-command]")) {
  chip.onclick = () => command(chip.dataset.command);
}
$("open-settings").onclick = () => $("settings").showModal();
$("close-settings").onclick = () => $("settings").close();
$("speak").checked = localStorage.getItem("speak") === "yes";
$("speak").onchange = () => localStorage.setItem("speak", $("speak").checked ? "yes" : "no");
$("forget").onclick = () => {
  localStorage.removeItem("token");
  location.reload();
};
$("engine").value = localStorage.getItem("engine") || "gemini";
$("engine").onchange = () => {
  localStorage.setItem("engine", $("engine").value);
  stopListening();
};
$("compose").onsubmit = (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  if (text) command(text);
  $("text").value = "";
};
$("pair").onsubmit = (event) => {
  event.preventDefault();
  localStorage.setItem("token", $("token").value.trim());
  $("token").value = "";
  connect();
};

connect();
