// Puts the saved appearance on a window: the main window and the status box.
"use strict";

const darkSystem = window.matchMedia("(prefers-color-scheme: dark)");

function applyAppearance(prefs) {
  const body = document.body;
  body.dataset.theme = prefs.THEME === "system" ? (darkSystem.matches ? "dark" : "light")
    : prefs.THEME === "light" ? "light" : "dark";
  body.dataset.accent = prefs.ACCENT || "violet";
  if (prefs.ACCENT === "custom" && /^#[0-9a-f]{6}$/i.test(prefs.ACCENT_COLOR)) {
    body.style.setProperty("--accent", prefs.ACCENT_COLOR);
  } else {
    body.style.removeProperty("--accent");
  }
}
