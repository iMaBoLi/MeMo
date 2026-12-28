// Puts the saved appearance on a window: the main window and the status box.
"use strict";

const darkSystem = window.matchMedia("(prefers-color-scheme: dark)");

function applyAppearance(prefs) {
  const body = document.body;
  body.dataset.theme = prefs.THEME === "system" ? (darkSystem.matches ? "dark" : "light")
    : prefs.THEME === "light" ? "light" : "dark";
  body.dataset.accent = prefs.ACCENT || "violet";
  body.dataset.motion = prefs.ANIMATIONS === "off" ? "off" : "on";
}
