"use strict";

// Short notices, and our own dialog for questions.

// A short notice in the corner, for what happens away from the page being looked at.
const TOASTS = 4;
function toast(text, kind = "") {
  const note = element("div", t(text), `toast ${kind}`);
  note.dir = "auto";
  note.setAttribute("role", kind === "error" ? "alert" : "status");
  note.onclick = () => note.remove();
  $("toasts").append(note);
  while ($("toasts").children.length > TOASTS) $("toasts").firstChild.remove();
  setTimeout(() => note.remove(), kind === "error" ? 8000 : 4500);
}

// window.confirm() cannot be styled, so questions use our own dialog.
function ask(question) {
  const dialog = $("ask");
  $("ask-text").textContent = question;
  dialog.returnValue = "";
  dialog.showModal();
  $("ask-no").focus();
  return new Promise((done) => {
    dialog.addEventListener("close", () => done(dialog.returnValue === "yes"), { once: true });
  });
}
