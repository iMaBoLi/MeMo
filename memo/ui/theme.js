// Puts the saved appearance on a window. The main window and the desktop windows both
// use it, so one choice looks the same everywhere.
"use strict";

const darkSystem = window.matchMedia("(prefers-color-scheme: dark)");
const TEXT_SCALE = { small: 0.9, normal: 1, large: 1.15 };

// prefs: the Settings choices. look: what Theme Studio saved; {} changes nothing.
// A look says who decides the accent and the glass: the theme or the Settings page.
function applyAppearance(prefs, look = {}, { overlay = "" } = {}) {
  const body = document.body;
  const mode = prefs.THEME === "system" ? (darkSystem.matches ? "dark" : "light")
    : prefs.THEME === "light" ? "light" : "dark";
  Object.assign(body.dataset, {
    theme: mode,
    style: look.theme || "default",
    accent: prefs.ACCENT || "violet",
    size: prefs.TEXT_SIZE || "normal",
    motion: prefs.ANIMATIONS || "on",
    glass: prefs.GLASS || "medium",
    background: look.background || "none",
    glow: look.glow ? "on" : "off",
    contrast: look.contrast ? "high" : "normal",
  });
  const set = (name, value) => (value === undefined ? body.style.removeProperty(name)
    : body.style.setProperty(name, value));
  const px = (value) => (value === undefined ? undefined : `${value}px`);
  const own = prefs.ACCENT === "custom" && /^#[0-9a-f]{6}$/i.test(prefs.ACCENT_COLOR);
  let accent = own ? prefs.ACCENT_COLOR : undefined;
  if (look.accent_from === "theme") accent = look.accent;
  // High contrast has colors of its own.
  set("--accent", look.contrast ? undefined : accent);
  set("--accent-2", look.contrast ? undefined : look.second);
  set("--radius", px(look.radius));
  set("--glow", look.glow ? px(look.glow) : undefined);
  set("--depth", look.shadow === undefined ? undefined : look.shadow / 40);
  const share = (value) => (value === undefined ? undefined : value / 100);
  set("--effects", share(look.effects));
  set("--speed", share(look.speed));
  set("--density", share(look.density));
  const glass = look.glass_from === "theme";
  set("--blur", glass ? px(look.blur) : undefined);
  // A desktop window has other programs behind it, so its panels stay readable.
  set("--solid", glass && look.solid !== undefined
    ? `${overlay ? Math.max(look.solid, 90) : look.solid}%` : undefined);
  // Text size and the size of everything multiply. The area picker works in screen
  // coordinates and a small window has little room, so they are limited there.
  let zoom = (TEXT_SCALE[prefs.TEXT_SIZE] || 1) * ((look.scale || 100) / 100);
  if (overlay) zoom = overlay === "region" ? 1 : Math.min(zoom, 1.25);
  set("zoom", zoom === 1 ? undefined : zoom);
  set("height", zoom === 1 || overlay ? undefined : `calc(100vh / ${zoom})`);
}

// Tips of our own in place of the system's, so they follow the theme. The title is put
// back when the pointer leaves, so translation and screen readers keep working.
let tipFor = null;
let tipBox = null;

function hideTip() {
  if (!tipFor) return;
  if (tipFor.dataset.held !== undefined) tipFor.title = tipFor.dataset.held;
  delete tipFor.dataset.held;
  tipFor = null;
  tipBox.remove();
}

document.addEventListener("pointerover", (event) => {
  const found = event.target.closest?.("[title], [data-held], body[data-sidebar='collapsed'] nav button");
  if (found === tipFor) return;
  hideTip();
  if (!found) return;
  const text = found.getAttribute("title") || found.getAttribute("data-tip");
  if (!text) return;
  tipFor = found;
  if (found.title) {
    found.dataset.held = found.title;
    if (!found.hasAttribute("aria-label") && !found.textContent.trim()) found.setAttribute("aria-label", found.title);
    found.removeAttribute("title");
  }
  tipBox = document.createElement("div");
  tipBox.className = "tip";
  tipBox.setAttribute("role", "tooltip");
  tipBox.dataset.raw = "";
  tipBox.dir = "auto";
  tipBox.textContent = text;
  // Inside an open dialog the tip must be part of it, or it would be drawn behind.
  (found.closest("dialog") || document.body).append(tipBox);
  const at = found.getBoundingClientRect();
  const zoom = Number(document.body.style.zoom) || 1;
  const size = tipBox.getBoundingClientRect();
  const left = Math.max(6, Math.min(at.left + (at.width - size.width) / 2, innerWidth - size.width - 6));
  const top = at.bottom + size.height + 10 > innerHeight ? at.top - size.height - 6 : at.bottom + 6;
  tipBox.style.left = `${left / zoom}px`;
  tipBox.style.top = `${top / zoom}px`;
});
document.addEventListener("pointerdown", hideTip);
