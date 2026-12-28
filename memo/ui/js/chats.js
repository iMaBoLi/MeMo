"use strict";

// The saved chats: the drawer that lists them, and showing the one that is open.

let shownChat = null;
let chatList = [];

// One saved message, drawn as it looked when it arrived.
function restore(message) {
  const time = Date.parse(message.time) || Date.now();
  if (message.kind === "action") {
    const line = progressMessage();
    part(line, "rewritten").textContent = message.rewritten || "";
    // Saved steps look like "3. click Start"; older chats kept only the last one.
    const saved = message.steps || (message.step ? [message.step] : []);
    for (const step of saved) addTrail(line, step.replace(/^\d+\. /, ""));
    line.count = parseInt(message.step, 10) || saved.length;
    settle(line, message.state);
    remember(line);
    if (message.state !== "failed") fold(line, true);
    if (message.replay) line.append(replayButton(message.replay));
    line.classList.add("restored");
    return;
  }
  const kind = message.kind === "stopped" ? "action" : message.kind;
  say(message.text, kind, time).classList.add("restored");
}

async function loadChat(id) {
  const messages = (await api.chat_messages()) || [];
  shownChat = id;
  $("log").replaceChildren();
  writing = progress = null;
  for (const message of messages) restore(message);
  $("log").scrollTop = $("log").scrollHeight;
  await showChats();
}

async function showChats() {
  const found = await api.chats();
  if (!found) return;
  chatList = found.chats;
  const current = chatList.find((chat) => chat.id === found.current);
  setText($("chat-title"), current?.title || "New chat");
  if (!$("chats").hidden) renderChats();
}

const busyNote = "Wait until the current task is finished, or press Stop.";

function chatRow(chat) {
  const row = element("li", "", chat.id === shownChat ? "current" : "");
  const open = element("button", "", "open");
  open.type = "button";
  const title = words("b", chat.title);
  const when = new Date(chat.time).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  open.append(title, element("small", `${when} · ${clock(chat.time)}`));
  open.onclick = async () => {
    if (!(await api.open_chat(chat.id))) return toast(busyNote, "error");
    toggleChats(false);
  };
  const rename = tool("edit", "Rename", () => {
    const box = element("input");
    box.value = chat.title;
    box.dir = "auto";
    box.onkeydown = async (event) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        return renderChats();
      }
      if (event.key !== "Enter" || event.isComposing) return;
      await api.rename_chat(chat.id, box.value);
      showChats();
    };
    open.replaceWith(box);
    box.focus();
  });
  const remove = tool("trash", "Delete", async () => {
    if (!(await ask("Delete this chat?"))) return;
    if (!(await api.delete_chat(chat.id))) return toast(busyNote, "error");
    showChats();
  });
  row.append(open, rename, remove);
  return row;
}

function renderChats() {
  const wanted = $("chat-search").value.trim().toLowerCase();
  const rows = chatList.filter((chat) => chat.title.toLowerCase().includes(wanted)).map(chatRow);
  rows.forEach((row, index) => row.style.setProperty("--row", index)); // they arrive one by one
  $("chat-list").replaceChildren(...(rows.length ? rows : [element("li", "No saved chats yet.", "muted none")]));
}

function toggleChats(open = $("chats").hidden) {
  if (open) {
    // Filled before it slides in, so that the rows arrive with it.
    $("chat-search").value = "";
    renderChats();
  }
  $("chats").hidden = !open;
  $("chats-toggle").setAttribute("aria-expanded", String(open));
  if (open) showChats();
}

async function newChat() {
  if (!(await api.new_chat())) return toast(busyNote, "error");
  toggleChats(false);
  $("text").focus();
}

$("chats-toggle").onclick = () => toggleChats();
$("chat-search").oninput = renderChats;
$("clear").onclick = newChat;
// A press anywhere else closes the drawer.
document.addEventListener("pointerdown", (event) => {
  if ($("chats").hidden || event.target.closest("#chats, #chats-toggle, dialog, #menu")) return;
  toggleChats(false);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !$("chats").hidden && !document.querySelector("dialog[open]")) toggleChats(false);
});
