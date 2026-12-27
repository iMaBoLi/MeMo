"use strict";

// The window in another language. English is written in the page itself and is the key,
// the words are in fa.json and en.json, so anything without a translation simply stays in
// English. Text the user or the assistant wrote is inside [data-raw] and is never touched.

let uiLanguage = "en";
let words = {}; // the table of the chosen language

// Translate one string, filling in {blanks}.
function t(text, values = {}) {
  let found = text;
  if (uiLanguage !== "en") {
    if (Object.hasOwn(words, text) && words[text]) found = words[text];
    else found = filled(text);
  }
  return found.replace(/\{(\w+)\}/g, (blank, name) => (name in values ? values[name] : blank));
}

// Messages with a name or number in them are kept with {0}, {1} in its place.
let patterns = null;
let patternsOf = null;
function filled(text) {
  if (patternsOf !== words) {
    patternsOf = words;
    patterns = Object.keys(words).filter((key) => /\{\d\}/.test(key)).map((key) => {
      const parts = key.split(/\{\d\}/).map((one) => one.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      return [new RegExp(`^${parts.join("([\\s\\S]+?)")}$`), words[key]];
    });
    // The most exact first: "{0} rows with missing values." before "{0} rows."
    patterns.sort((a, b) => b[0].source.length - a[0].source.length);
  }
  for (const [pattern, translated] of patterns) {
    const match = typeof text === "string" && text.match(pattern);
    if (match) return translated.replace(/\{(\d)\}/g, (blank, n) => match[Number(n) + 1] ?? blank);
  }
  return text;
}

const ATTRIBUTES = ["title", "placeholder", "aria-label", "data-tip"];
// Where each changed piece of text came from, to go back to English.
const originals = new WeakMap();

function translateText(node) {
  if (node.parentElement?.closest("[data-raw], script, style")) return;
  let kept = originals.get(node);
  // Written again by the app since it was translated: that is the new original.
  if (!kept || node.data !== kept.shown) kept = { english: node.data, shown: node.data };
  const key = kept.english.replace(/\s+/g, " ").trim();
  const found = uiLanguage !== "en" && Object.hasOwn(words, key) ? words[key] : null;
  kept.shown = found === null ? kept.english : kept.english.replace(kept.english.trim(), () => found);
  originals.set(node, kept);
  if (node.data !== kept.shown) node.data = kept.shown;
}

function translateAttributes(element) {
  for (const name of ATTRIBUTES) {
    if (!element.hasAttribute(name)) continue;
    const saved = `data-en-${name}`;
    const english = element.getAttribute(saved) ?? element.getAttribute(name);
    element.setAttribute(saved, english);
    element.setAttribute(name, uiLanguage !== "en" && Object.hasOwn(words, english)
      ? words[english] : english);
  }
}

function translateTree(root) {
  if (root.nodeType === Node.TEXT_NODE) return translateText(root);
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let node = root; node; node = walker.nextNode()) {
    if (node.nodeType === Node.TEXT_NODE) translateText(node);
    else translateAttributes(node);
  }
}

// Text added later is translated as it arrives.
new MutationObserver((changes) => {
  if (uiLanguage === "en") return;
  for (const change of changes) {
    if (change.type === "characterData") translateText(change.target);
    else change.addedNodes.forEach(translateTree);
  }
}).observe(document.body, { childList: true, characterData: true, subtree: true });

// table: {rtl, strings}, the answer of api.strings(language).
function setLanguage(language, table) {
  if (language === uiLanguage) return;
  uiLanguage = language;
  words = table.strings;
  document.documentElement.lang = language;
  document.documentElement.dir = table.rtl ? "rtl" : "ltr";
  translateTree(document.body);
}

// The words come from fa.json and en.json; MeMo reads the file for the page.
let asked = "en";
async function useLanguage(api, language) {
  if (language === asked) return;
  asked = language;
  setLanguage(language, await api.strings(language));
}
