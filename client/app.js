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

function addLine(text, kind) {
  const item = document.createElement("li");
  item.textContent = text;
  item.className = kind;
  item.dir = "auto";
  $("log").append(item);
  item.scrollIntoView();
}

function send(message) {
  if (!ready) return false;
  socket.send(JSON.stringify(message));
  return true;
}

// Commands are never queued while offline: running them later could surprise the user.
function command(text) {
  if (send({ type: "command", text })) addLine(text, "you");
  else addLine(`Not connected, so this was not sent: ${text}`, "error");
}

function connect() {
  const token = localStorage.getItem("token");
  $("pair").hidden = Boolean(token);
  if (!token) {
    $("status").textContent = "Not paired";
    return;
  }
  socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  socket.onopen = () => socket.send(JSON.stringify({ type: "auth", token }));
  socket.onmessage = (event) => receive(JSON.parse(event.data));
  socket.onclose = (event) => {
    ready = false;
    closeConfirm();
    if (event.code === 4401) {
      localStorage.removeItem("token");
      addLine("The token was rejected. Pair this phone again.", "error");
      stopListening();
      connect();
    } else {
      $("status").textContent = "Reconnecting…";
      setTimeout(connect, 2000);
    }
  };
}

function receive(message) {
  if (message.type === "ready") {
    ready = true;
    $("status").textContent = "Connected";
  } else if (message.type === "transcript") {
    addLine(message.text, "you");
  } else if (message.type === "reply") {
    addLine(message.text, "reply");
    speak(message.text);
  } else if (message.type === "action") {
    addLine(`Running ${message.tool} ${JSON.stringify(message.args)}`, "action");
  } else if (message.type === "error") {
    addLine(message.text, "error");
  } else if (message.type === "stopped") {
    addLine("Stopped.", "action");
  } else if (message.type === "confirm") {
    confirmId = message.id;
    $("confirm-title").textContent = `Allow ${message.tool}? (${message.risk} risk)`;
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
  if (!send({ type: "audio", data, language: $("language").value })) {
    addLine("Not connected, so the recording was not sent.", "error");
  }
}

async function startListening() {
  const useBrowser = $("engine").value === "browser";
  if (useBrowser && !Recognition) {
    addLine("This browser has no speech recognition. Choose Gemini voice.", "error");
    return;
  }
  live = true;
  $("live").textContent = "Listening… tap to pause";
  $("live").classList.add("on");
  if (useBrowser) {
    listen();
  } else {
    const mine = new VoiceRecorder(sendRecording, () => speaking);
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
  $("live").textContent = "Start live voice";
  $("live").classList.remove("on");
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
