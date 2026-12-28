"use strict";

// Our own right-click menu: cut, copy, paste, select all.

// Right click: the window has no menu of its own for copying and pasting.
let menuTarget = null;
const isField = (node) => node?.matches?.("textarea, input:not([type=checkbox], [type=radio])");
const chosen = () => (isField(menuTarget)
  ? menuTarget.value.slice(menuTarget.selectionStart ?? 0, menuTarget.selectionEnd ?? 0)
  : String(getSelection()));

document.addEventListener("contextmenu", (event) => {
  event.preventDefault();
  menuTarget = event.target;
  const editable = isField(menuTarget);
  const line = menuTarget.closest?.("#log li");
  const items = { cut: editable && chosen(), copy: chosen() || line, paste: editable, all: true };
  for (const button of $("menu").children) button.hidden = !items[button.dataset.edit];
  // A dialog covers the page, so the menu has to be inside it.
  (menuTarget.closest?.("dialog[open]") || document.body).append($("menu"));
  $("menu").hidden = false;
  const box = $("menu").getBoundingClientRect();
  const zoom = Number(document.body.style.getPropertyValue("--zoom")) || 1;
  $("menu").style.left = `${Math.min(event.clientX, innerWidth - box.width - 8) / zoom}px`;
  $("menu").style.top = `${Math.min(event.clientY, innerHeight - box.height - 8) / zoom}px`;
});

function replaceSelection(text) {
  menuTarget.focus();
  const start = menuTarget.selectionStart ?? menuTarget.value.length;
  menuTarget.setRangeText(text, start, menuTarget.selectionEnd ?? start, "end");
  menuTarget.dispatchEvent(new Event("input", { bubbles: true }));
}

$("menu").onmousedown = (event) => event.preventDefault(); // keep the selection
$("menu").onclick = async (event) => {
  const action = event.target.dataset.edit;
  $("menu").hidden = true;
  if (action === "copy") {
    await copyText(chosen() || menuTarget.closest("#log li").raw);
  } else if (action === "cut") {
    await copyText(chosen());
    replaceSelection("");
  } else if (action === "paste") {
    replaceSelection(await api.clipboard_read());
  } else if (action === "all") {
    if (isField(menuTarget)) return menuTarget.select();
    getSelection().selectAllChildren(menuTarget.closest("#log li, .view") || document.body);
  }
};
document.addEventListener("click", (event) => {
  if (!$("menu").contains(event.target)) $("menu").hidden = true;
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") $("menu").hidden = true;
});
