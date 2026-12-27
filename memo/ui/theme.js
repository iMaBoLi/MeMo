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
