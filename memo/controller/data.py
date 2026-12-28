"""What the user has saved: history, tasks, schedules, memories and files."""

import json
import logging
import threading
import webbrowser
from collections import deque
from pathlib import Path
from typing import Any

from memo.commands import instant, library, routines
from memo.core.audit import redact
from memo.core.commands_log import CommandLog
from memo.core.recordings import Recordings
from memo.core.schedules import ScheduleProblem, Schedules
from memo.core.undo import UndoProblem
from memo.settings import settings_file
from memo.settings.config import load_settings
from memo.system import clipboard, recorder
from memo.tools import files
from memo.tools.memory import Memory
from memo.tools.process import current_os
from memo.tools.tasks import Tasks
HISTORY_SHOWN = 200

log = logging.getLogger(__name__)


class DataMixin:
    def history(self, count: int = HISTORY_SHOWN) -> list[dict[str, Any]]:
        """The latest executed actions, newest first."""
        path = load_settings().data_dir / "logs" / "audit.log"
        if not path.is_file():
            return []
        with path.open(encoding="utf-8") as file:
            lines = deque(file, maxlen=count)
        return [json.loads(line) for line in reversed(lines) if line.startswith("{")]

    def clear_history(self) -> None:
        (load_settings().data_dir / "logs" / "audit.log").unlink(missing_ok=True)
        self._commands().clear()

    def chats(self) -> dict[str, Any]:
        return {"current": self._chats.current, "chats": self._chats.listing()}

    def chat_messages(self) -> list[dict[str, Any]]:
        return self._chats.messages()

    def new_chat(self) -> bool:
        """False while a task runs: its answer belongs to the chat it was asked in."""
        if self._busy():
            return False
        self._chats.new()
        self._load_chat()
        return True

    def open_chat(self, key: str) -> bool:
        if self._busy() or not self._chats.open(str(key)):
            return False
        self._load_chat()
        return True

    def rename_chat(self, key: str, title: str) -> None:
        self._chats.rename(str(key), str(title))

    def delete_chat(self, key: str) -> bool:
        current = str(key) == self._chats.current
        if current and self._busy():
            return False
        self._chats.delete(str(key))
        if current:
            self._load_chat()
        return True

    def _busy(self) -> bool:
        return bool(self._assistant and not self._assistant.idle)

    def _load_chat(self) -> None:
        if self._assistant:
            self._assistant.load_conversation(self._chats.turns())

    def recordings(self) -> list[dict[str, Any]]:
        """Finished tasks that can be played again, newest first."""
        return self._recordings().all()

    def replay_recording(self, key: str, times: int = 1) -> str:
        """Hide MeMo, count down and play it; return "" or why it cannot."""
        found = self._recordings().get(str(key))
        if not found:
            return "That recording is gone."
        if problem := self._not_now():
            return problem
        title = str(found["title"])
        steps = found["steps"] * min(max(int(times), 1), 100)
        self._behind("replay", lambda: self._assistant.replay(title, steps))
        return ""

    def _not_now(self) -> str:
        if not self._assistant:
            return "The model is not ready yet. Wait a moment."
        if self._quiet or self._demo or self._busy():
            return "Wait until the running task is finished."
        return ""

    def _behind(self, purpose: str, then) -> None:
        """Get all of MeMo out of sight, count 3, 2, 1, then go."""
        self._quiet = purpose

        def run() -> None:
            try:
                self.on_control()
                self.countdown(
                    int(self._prefs["COUNTDOWN"]), purpose, self._prefs["RECORD_KEY"].upper())
                if self._quiet == purpose:  # not stopped during the countdown
                    then()
            except Exception as error:  # no display, or the desktop does not allow it
                log.warning("Could not start", exc_info=True)
                self._leave_quiet()
                self._emit("error", text=f"Could not start: {error}"[:200])
                self.on_attention()

        threading.Thread(target=run, daemon=True).start()

    def _leave_quiet(self) -> None:
        self._quiet = ""
        self.end_quiet()

    def rename_recording(self, key: str, title: str) -> None:
        self._recordings().rename(str(key), str(title))

    def edit_recording_step(self, key: str, number: int, pause: float | None = None) -> None:
        """Change the wait before a step, or take the step out (no pause given)."""
        self._recordings().edit_step(
            str(key), int(number), None if pause is None else float(pause))

    def delete_recording(self, key: str) -> None:
        self._recordings().delete(str(key))

    def start_demo(self) -> str:
        """Record what the user does; return "" or why it cannot start."""
        if self._demo or self._quiet == "record":
            return ""
        if problem := self._not_now():
            return problem
        self._shown_demo = None

        def begin() -> None:
            demo = recorder.Recorder(self.stop_demo, self._prefs["RECORD_KEY"])
            try:
                demo.start()
            except Exception:
                demo.stop()
                raise
            self._demo = demo

        self._behind("record", begin)
        return ""

    def stop_demo(self) -> None:
        demo, self._demo = self._demo, None
        if not demo:
            return
        demo.stop()
        self._leave_quiet()
        self._shown_demo = demo
        self._emit("demonstrated", steps=recorder.timed(demo.steps))
        self.on_attention()

    def finish_demo(self, title: str, removed: list[int], action: str) -> str:
        """Keep the recording and, on request, do it again: exactly or through the AI."""
        demo, self._shown_demo = self._shown_demo, None
        if not demo or action == "discard":
            return ""
        kept = [(step, picture)
                for number, (step, picture) in enumerate(zip(demo.steps, demo.pictures, strict=True))
                if number not in removed]
        if not kept:
            return ""
        steps = [step for step, _ in kept]
        title = str(title).strip() or "Shown task"
        # A typed secret is never written down, as with recorded tasks.
        private = any(redact(step["args"]) != step["args"] for step in steps)
        if not private:
            try:
                key = self._recordings().add(title, steps, shown=True)
                self._recordings().rename(key, title)  # named: it stays until deleted
            except OSError as error:
                return f"Could not save the recording: {error.strerror}"
        if action == "save":
            if private:
                return "Not saved: it holds a password or key."
            return "Saved. Replay it from the Recordings page."
        if problem := self._not_now():
            return f"Saved, but not run. {problem}"
        if action == "replay":
            self._behind("replay", lambda: self._assistant.replay(title, steps))
        else:
            pictures = recorder.pictures_for_model(steps, [picture for _, picture in kept])
            told = recorder.instructions(title, steps)
            self._behind("replay", lambda: self._assistant.imitate(title, told, pictures))
        return ""

    def command_history(self) -> list[dict[str, str]]:
        """What was asked, newest first."""
        return self._commands().latest()

    def changes(self) -> list[dict[str, str]]:
        """File changes that can be taken back, newest first."""
        keys = ("id", "time", "kind", "path")
        return [{key: entry[key] for key in keys} for entry in files.journal().entries()]

    def undo(self, change: str) -> dict[str, Any]:
        try:
            return {"ok": True, "text": files.journal().undo(str(change), files.resolve)}
        except (UndoProblem, files.ToolError) as error:
            return {"ok": False, "text": str(error)}

    def tasks(self) -> list[dict[str, Any]]:
        return self._tasks().all()

    def add_task(self, title: str, priority: str, due: str) -> str:
        """Return "" or why the task was not added."""
        try:
            self._tasks().add(str(title), str(priority), str(due))
        except files.ToolError as error:
            return str(error)
        return ""

    def change_task(self, task_id: str, done: bool | None = None) -> None:
        try:
            self._tasks().change(str(task_id), done if done is None else done is True)
        except files.ToolError:
            log.debug("The task is already gone")

    def schedules(self) -> list[dict[str, Any]]:
        return self._schedules().all()

    def add_schedule(self, command: str, kind: str, value: str) -> str:
        try:
            self._schedules().add(str(command), str(kind), str(value))
        except ScheduleProblem as error:
            return str(error)
        return ""

    def change_schedule(self, item_id: str, enabled: bool | None = None) -> None:
        self._schedules().change(str(item_id), enabled if enabled is None else enabled is True)

    def facts(self) -> list[str]:
        return self._memory().facts()

    def add_fact(self, text: str) -> None:
        self._memory().add(str(text))

    def delete_fact(self, number: int) -> None:
        self._memory().remove(int(number))

    def open_data_folder(self) -> None:
        folder = load_settings().data_dir
        folder.mkdir(parents=True, exist_ok=True)
        webbrowser.open(folder.as_uri())

    def export_settings(self) -> str:
        """Save a copy of the settings; return what happened."""
        if not (path := self.pick_save("memo-settings.json")):
            return ""
        try:
            settings_file.export(Path(path))
        except OSError as error:
            return f"Could not save the settings: {error.strerror}"
        return "Settings saved."

    def clipboard_read(self) -> str:
        """For pasting into the window."""
        try:
            return clipboard.read()
        except clipboard.ClipboardError:
            return ""

    def clipboard_write(self, text: str) -> bool:
        try:
            clipboard.write(str(text))
        except clipboard.ClipboardError:
            log.warning("Could not copy", exc_info=True)
            return False
        return True

    def library(self) -> list[dict[str, str]]:
        """What the command panel suggests: the user's own commands, then the ready ones."""
        own = routines.sentences(load_settings().data_dir / "config" / "commands.json")
        mine = [
            {"group": "Mine", "icon": "i-star", "title": text, "phrase": text}
            for text in own
        ]
        return mine + library.entries()

    def preview(self, text: str) -> str:
        """How a typed command would run: at once ("instant"), or through the AI ("ai")."""
        text = str(text).strip()
        if not text:
            return ""
        own = routines.steps(load_settings().data_dir / "config" / "commands.json", text)
        return "instant" if own or instant.match(text, current_os()) else "ai"

    def open_commands_file(self) -> None:
        path = load_settings().data_dir / "config" / "commands.json"
        routines.create(path)
        webbrowser.open(path.as_uri())

    def _commands(self) -> CommandLog:
        return CommandLog(load_settings().data_dir / "logs" / "commands.log")

    def _recordings(self) -> Recordings:
        path = load_settings().data_dir / "data" / "recordings.json"
        return Recordings(path, int(self._prefs["KEEP_RECORDINGS"]))

    def _tasks(self) -> Tasks:
        return Tasks(load_settings().data_dir / "data" / "tasks.json")

    def _schedules(self) -> Schedules:
        return Schedules(load_settings().data_dir / "data" / "schedules.json")

    def _memory(self) -> Memory:
        return Memory(load_settings().data_dir / "data" / "memory.json")
