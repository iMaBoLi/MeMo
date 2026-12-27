"use strict";

// Small helpers used by both windows.

const $ = (id) => document.getElementById(id);

// Fill the {blanks} of a message.
function t(text, values = {}) {
  return text.replace(/\{(\w+)\}/g, (blank, name) => (name in values ? values[name] : blank));
}

function element(tag, text = "", className = "") {
  const made = document.createElement(tag);
  made.textContent = text;
  made.className = className;
  return made;
}

// An element holding words of the user or the model: Persian reads right to left.
function words(tag, text = "", className = "") {
  const made = element(tag, text, className);
  made.dir = "auto";
  return made;
}

function item(list, text, kind = "") {
  const made = words("li", text, kind);
  list.append(made);
  return made;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#${name}`);
  svg.append(use);
  return svg;
}

// Writing the same text again would still cost a layout.
function setText(node, text) {
  if (node.textContent !== text) node.textContent = text;
}

// A ring that fills with the percentage; without one it spins.
function setRing(node, percent) {
  node.classList.toggle("spinning", percent === null);
  node.style.setProperty("--percent", percent === null ? 25 : percent.toFixed(1));
}

const gigabytes = (bytes) =>
  bytes > 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.ceil(bytes / 1e6)} MB`;
const readable = (tool) => tool.replaceAll("_", " ");
const clock = (time) =>
  new Date(time).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
const seconds = (count) => `${Math.floor(count / 60)}:${String(count % 60).padStart(2, "0")}`;
