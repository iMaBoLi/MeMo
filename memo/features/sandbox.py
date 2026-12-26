"""Sandbox: run generated code away from the computer.

Linux uses bubblewrap: a read-only system, one private scratch folder, no network, and limits
on memory, processor time and file size. Without such isolation the code is not run at all.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import threading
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
from memo.features.common import size, target
from memo.tools.base import Args, Risk, Tool, obj

LANGUAGES = {"python": ("main.py", "python3"), "shell": ("main.sh", "sh"),
             "javascript": ("main.js", "node")}
MAX_OUTPUT = 20000
MAX_FILE = 50_000_000


def isolation() -> str:
    """The path of bubblewrap when it can really isolate here; else ""."""
    program = shutil.which("bwrap") if sys.platform.startswith("linux") else None
    if not program:
        return ""
    try:
        done = subprocess.run(
            [program, "--unshare-all", "--ro-bind", "/", "/", "true"], capture_output=True,
            timeout=15)
    except (OSError, subprocess.SubprocessError):
        return ""
    return program if not done.returncode else ""


def argv(bwrap: str, work: Path, language: str) -> list[str]:
    name, runner = LANGUAGES[language]
    interpreter = shutil.which(runner, path="/usr/bin:/bin:/usr/local/bin")
    if not interpreter:
        raise FeatureError(f"This needs the program {runner}, which is not installed.")
    found = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
             "--setenv", "PATH", "/usr/bin:/bin:/usr/local/bin", "--setenv", "HOME", "/work",
             "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for system in ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/etc/alternatives",
                   "/etc/ld.so.cache"):
        if os.path.exists(system):
            found += ["--ro-bind", system, system]
    return [*found, "--bind", str(work), "/work", "--chdir", "/work", interpreter, name]


class Run:
    def __init__(self, code: str, language: str, seconds: int = 20, memory_mb: int = 512,
                 inputs: list[Path] = ()) -> None:
        if language not in LANGUAGES:
            raise FeatureError("Choose Python, shell or JavaScript.")
        bwrap = isolation()
        if not bwrap:
            raise FeatureError(
                "No isolation is available on this computer, so the code was not run. On Linux "
                "install bubblewrap.")
        self.work = Path(tempfile.mkdtemp(prefix="memo-sandbox-"))
        self.output, self.code, self.stopped = "", None, ""
        for path in inputs:
            shutil.copy(path, self.work / path.name)
        (self.work / LANGUAGES[language][0]).write_text(code, "utf-8")
        seconds, memory_mb = max(1, min(300, seconds)), max(64, min(4096, memory_mb))

        def limit() -> None:
            import resource

            resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 1))
            resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
            resource.setrlimit(resource.RLIMIT_NPROC, (512, 512))
            # Node reserves far more address space than it uses, so it gets a heap limit instead.
            if language != "javascript":
                resource.setrlimit(resource.RLIMIT_AS, (memory_mb << 20, memory_mb << 20))

        command = argv(bwrap, self.work, language)
        if language == "javascript":
            command.insert(-1, f"--max-old-space-size={memory_mb}")
        self.process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            preexec_fn=limit, start_new_session=True)
        self.timer = threading.Timer(seconds, self.stop, ["It took too long and was stopped."])
        self.timer.daemon = True
        self.timer.start()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self) -> None:
        while block := self.process.stdout.read1(4096):
            if len(self.output) < MAX_OUTPUT:
                self.output += block.decode(errors="replace")
        self.code = self.process.wait()
        self.timer.cancel()

    def stop(self, why: str = "Stopped.") -> None:
        if self.process.poll() is None:
            self.stopped = why
            self.process.kill()

    def files(self) -> list[Path]:
        return sorted(p for p in self.work.rglob("*")
                      if p.is_file() and not p.is_symlink())[:100]

    def discard(self) -> None:
        self.stop()
        shutil.rmtree(self.work, ignore_errors=True)


class Sandbox(Feature):
    id = "sandbox"
    title = "Code sandbox"
    summary = "Run generated code apart from your files and the network"
    group = "Studios"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.run_: Run | None = None
        self.source = ""
        self.language = "python"

    def start(self, code: str, language: str, seconds: int = 20, memory: int = 512) -> Run:
        if not code.strip():
            raise FeatureError("Write some code first.")
        made = Run(code, language, seconds, memory)
        if self.run_:
            self.run_.discard()
        self.run_, self.source, self.language = made, code, language
        return made

    def close(self) -> None:
        if self.run_:
            self.run_.discard()

    def tools(self) -> list[Tool]:
        async def sandbox_run(args: Args) -> str:
            import asyncio

            made = self.start(args["code"], args.get("language", "python"))
            await asyncio.to_thread(made.reader.join, 30)
            names = ", ".join(p.name for p in made.files())
            return (f"Exit code {made.code} {made.stopped}\n{made.output[:3000]}\n"
                    f"Files in the sandbox: {names}")

        return [Tool(
            "sandbox_run",
            "Run Python, shell or JavaScript code in an isolated sandbox without network or "
            "access to the user's files.",
            obj(["code"], code={"type": "string"},
                language={"type": "string", "enum": list(LANGUAGES)}), Risk.MEDIUM,
            sandbox_run)]

    def page(self):
        blocks = [
            note("Code runs with no network and cannot see your files."),
            form("go", "Run", field("code", "Code", "textarea", self.source),
                 field("language", "Language", "select", self.language, list(LANGUAGES)),
                 field("seconds", "Time limit (seconds)", "number", 20),
                 field("memory", "Memory limit (MB)", "number", 512)),
        ]
        if made := self.run_:
            state = "Running" if made.code is None else f"exit {made.code} {made.stopped}"
            blocks.append(text(f"{made.output}\n[{state}]"))
            if made.code is None:
                blocks.append(buttons(button("Stop", "stop")))
            blocks.append(items(
                [item(p.name, size(p.stat().st_size),
                      button("Copy out", "keep", "Copy this file to your computer?",
                             name=p.relative_to(made.work).as_posix()))
                 for p in made.files()], "The sandbox made no files."))
            blocks.append(buttons(button("Empty the sandbox", "clear")))
        return blocks

    def act_go(self, args):
        made = self.start(str(args.get("code", "")), str(args.get("language", "python")),
                          int(args.get("seconds") or 20), int(args.get("memory") or 512))
        made.reader.join(1.0)

    def act_stop(self, _):
        if self.run_:
            self.run_.stop()

    def act_keep(self, args):
        made = self.run_
        wanted = str(args.get("name", ""))
        path = next((p for p in (made.files() if made else [])
                     if p.relative_to(made.work).as_posix() == wanted), None)
        if not path:
            raise FeatureError("That file no longer exists.")
        goal = target("", Path.home() / "MeMo sandbox" / path.name)
        shutil.copyfile(path, goal)
        return {"message": "Saved.", "output": str(goal)}

    def act_clear(self, _):
        if self.run_:
            self.run_.discard()
        self.run_ = None
