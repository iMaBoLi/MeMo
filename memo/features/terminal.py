"""Terminal intelligence: commands from plain words, explained, confirmed when dangerous,
with live output and history."""

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    item,
    items,
    note,
    text,
)
from memo.features.common import folder, unfenced
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj
from memo.tools.risk import COMMANDS

# Anything that changes or removes, sends elsewhere, or raises its own rights.
CHANGING = re.compile(
    r"(?:^|[;&|(]\s*)(?:sudo|doas|su|rm|rmdir|del|erase|rd|mv|move|dd|mkfs\S*|format|shutdown|"
    r"reboot|kill|killall|taskkill|chmod|chown|apt|apt-get|dnf|pacman|yum|winget|choco|pip|npm|"
    r"reg|sc|systemctl|service|truncate|shred|scp|rsync|curl|wget|iwr|irm|Invoke-\w+|"
    r"Remove-\w+|Set-\w+|Stop-\w+)\b|>|\bgit\s+(?:push|reset|clean|checkout|restore|rebase)\b|"
    r"\bfind\b.*-(?:delete|exec)\b|\$\(|`", re.IGNORECASE)
SAFE_START = ("ls", "dir", "pwd", "cd", "cat", "type", "echo", "head", "tail", "grep", "find",
              "wc", "df", "du", "free", "ps", "whoami", "date", "uname", "ver", "hostname",
              "ping", "which", "where", "git", "python", "node", "ipconfig", "ip", "ss")
CATEGORIES = {
    "Files": ("ls", "dir", "cp", "mv", "rm", "mkdir", "find", "cat", "du", "df", "copy", "del"),
    "Git": ("git", "gh"), "Network": ("ping", "curl", "wget", "ip", "ss", "ssh", "ipconfig"),
    "Packages": ("apt", "pip", "npm", "winget", "dnf", "uv"), "System": (
        "ps", "kill", "free", "uname", "systemctl", "tasklist", "shutdown"),
}
EXPLAIN = {
    "ls": "lists files", "dir": "lists files", "cd": "changes folder", "cat": "shows a file",
    "rm": "deletes files", "cp": "copies", "mv": "moves or renames", "grep": "searches text",
    "find": "searches for files", "df": "shows free disk space", "du": "shows folder sizes",
    "ps": "lists processes", "kill": "ends a process", "ping": "tests a connection",
    "git": "works with a Git repository", "sudo": "runs with administrator rights",
    "pip": "manages Python packages", "apt": "manages system packages", "chmod":
    "changes permissions", "mkdir": "makes a folder", "echo": "prints text",
}
TO_COMMAND = ("Write one {shell} command for the request. Answer with the command only. "
              + DATA_RULE)


def dangerous(command: str) -> bool:
    """Whether to ask before running. It leans to asking."""
    first = command.strip().split(" ")[0].lower() if command.strip() else ""
    return bool(COMMANDS.search(command) or CHANGING.search(command)
                or "\n" in command or first not in SAFE_START
                or (first in ("python", "node") and len(command.split()) > 2))


def category(command: str) -> str:
    words = command.split()
    first = words[1] if words[:1] == ["sudo"] and len(words) > 1 else (words or [""])[0]
    return next((name for name, found in CATEGORIES.items() if first in found), "Other")


def explain(command: str) -> str:
    out = []
    for part in re.split(r"\s*(?:\|\||&&|[;|])\s*", command.strip()):
        words = part.split()
        if not words:
            continue
        meaning = EXPLAIN.get(words[0], "runs the program " + words[0])
        options = [w for w in words[1:] if w.startswith("-")]
        out.append(f"{words[0]}: {meaning}" + (f" (options {' '.join(options)})"
                                               if options else ""))
    if ">" in command:
        out.append("The output is written into a file.")
    if "|" in command:
        out.append("Each part passes its output to the next.")
    return "\n".join(out)


def shell(command: str) -> list[str]:
    if sys.platform == "win32":
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", command]
    return ["/bin/sh", "-c", command]


class Session:
    """One running command, its output collected as it comes."""

    def __init__(self, command: str, where: Path, seconds: float = 600) -> None:
        self.command, self.output, self.code = command, "", None
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        self.process = subprocess.Popen(
            shell(command), cwd=where, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, creationflags=flags, start_new_session=os.name != "nt")
        self.started, self.seconds = time.monotonic(), seconds
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self.timer = threading.Timer(seconds, self.stop)
        self.timer.daemon = True
        self.timer.start()

    def _read(self) -> None:
        while block := self.process.stdout.read1(4096):
            self.output = (self.output + block.decode(errors="replace"))[-40000:]
        self.code = self.process.wait()
        self.timer.cancel()

    def stop(self) -> None:
        if self.process.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.process.pid)],
                               capture_output=True)
            else:
                import signal

                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def wait(self) -> None:
        self.reader.join(self.seconds + 5)


class Terminal(Feature):
    id = "terminal"
    title = "Smart terminal"
    summary = "Commands from your words, explained before they run"
    group = "Studios"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.where = Path.home()
        self.session: Session | None = None
        self.pending = ""
        self.explained = ""
        self._recorded = True

    def data(self):
        return self.store({"saved": [], "history": []})

    def start(self, command: str, seconds: float = 600) -> Session:
        command = command.strip()
        if not command:
            raise FeatureError("Write a command first.")
        if len(command) > 4000:
            raise FeatureError("That command is too long.")
        if self.session and self.session.code is None:
            raise FeatureError("A command is still running.")
        try:
            self.session = Session(command, self.where, seconds)
        except OSError as error:
            raise FeatureError(f"Could not start it: {error.strerror}") from error
        self._recorded, self.pending, self.explained = False, "", ""
        return self.session

    def record(self) -> None:
        session = self.session
        if self._recorded or not session or session.code is None:
            return
        self._recorded = True
        saved = self.data().load()
        entry = {"command": session.command, "code": session.code,
                 "when": time.strftime("%Y-%m-%d %H:%M"), "kind": category(session.command)}
        saved["history"] = [entry, *saved["history"]][:200]
        self.data().save(saved)

    def tick(self) -> None:
        self.record()

    def close(self) -> None:
        if self.session:
            self.session.stop()

    def fix(self, session: Session) -> str:
        """A better command after a failure."""
        known = re.search(r"(?:not found|not recognized)", session.output)
        try:
            return unfenced(self.hub.ask(
                TO_COMMAND.format(shell="PowerShell" if sys.platform == "win32" else "sh"),
                f"This failed:\n{session.command}\nOutput:\n{session.output[-2000:]}\n"
                "Give a corrected command."))
        except FeatureError:
            if known:
                raise FeatureError("The program was not found. Check its name or install it.") \
                    from None
            raise

    def tools(self) -> list[Tool]:
        def risk(args: Args) -> Risk:
            return Risk.HIGH if dangerous(args.get("command", "")) else Risk.MEDIUM

        async def terminal(args: Args) -> str:
            import asyncio

            session = self.start(args["command"], 120)
            await asyncio.to_thread(session.wait)
            self.record()
            return f"Exit code {session.code}\n{session.output[-3500:]}"

        return [Tool("terminal", "Run one shell command line (pipes work) and read its output.",
                     obj(["command"], command={"type": "string"}), risk, terminal)]

    def page(self):
        saved = self.data().load()
        blocks = [
            form("plain", "Make command", field("request", "What do you want to do", "text")),
            form("check", "Explain", field("command", "Command", "text", self.pending)),
            form("folder", "Change folder", field("folder", "Folder", "folder",
                                                  str(self.where))),
        ]
        if self.pending:
            blocks += [text(f"$ {self.pending}\n\n{self.explained}"),
                       buttons(button("Run", "go", "Run this command?"
                                      if dangerous(self.pending) else ""),
                               button("Save command", "keep"))]
        if session := self.session:
            state = "Running" if session.code is None else f"exit {session.code}"
            blocks.append(text(f"$ {session.command}\n{session.output}\n[{state}]"))
            if session.code is None:
                blocks.append(buttons(button("Stop", "stop")))
            elif session.code:
                blocks.append(buttons(button("Suggest a fix", "fix")))
        blocks += [
            items([item(c, category(c), button("Use", "use", command=c),
                        button("Remove", "forget", command=c)) for c in saved["saved"]],
                  "No saved commands yet."),
            items([item(h["command"], f"{h['kind']} · {h['when']} · exit {h['code']}",
                        button("Use", "use", command=h["command"]))
                   for h in saved["history"][:30]], "No history yet."),
            note("Dangerous commands always ask before they run."),
        ]
        return blocks

    def _set(self, command: str) -> None:
        self.pending = command.strip()
        self.explained = explain(self.pending)

    def act_plain(self, args):
        request = str(args.get("request", "")).strip()
        if not request:
            raise FeatureError("Write what you want first.")
        kind = "PowerShell" if sys.platform == "win32" else "sh"
        self._set(unfenced(self.hub.ask(TO_COMMAND.format(shell=kind), request[:2000])))

    def act_check(self, args):
        command = str(args.get("command", "")).strip()
        if not command:
            raise FeatureError("Write a command first.")
        self._set(command)

    def act_use(self, args):
        self._set(str(args.get("command", "")))

    def act_go(self, _):
        self.start(self.pending).reader.join(1.0)
        self.record()

    def act_stop(self, _):
        if self.session:
            self.session.stop()

    def act_fix(self, _):
        if not self.session or not self.session.code:
            raise FeatureError("There is no failed command.")
        self._set(self.fix(self.session))

    def act_folder(self, args):
        self.where = folder(args.get("folder"))

    def act_keep(self, _):
        saved = self.data().load()
        if self.pending and self.pending not in saved["saved"]:
            saved["saved"].insert(0, self.pending)
            self.data().save(saved)

    def act_forget(self, args):
        saved = self.data().load()
        saved["saved"] = [c for c in saved["saved"] if c != args.get("command")]
        self.data().save(saved)
