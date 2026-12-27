"""Everything the window can ask for: download, start, listen, and run commands."""

import json
import logging
import shutil
import threading
import time
import webbrowser
from collections import deque
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from memo import __version__
from memo.ai import custom_models, engine, hardware, importing
from memo.ai.client import LLMClient, split_keys
from memo.ai.download import DownloadError, download
from memo.ai.models import CATALOG, Model
from memo.assistant import Assistant
from memo.commands import instant, library, routines
from memo.core.audit import AuditLog
from memo.core.commands_log import CommandLog
from memo.core.local_api import PORT, LocalApi, read_token
from memo.core.schedules import ScheduleProblem, Schedules
from memo.core.undo import UndoProblem
from memo.features import localization
from memo.features.hub import Hub
from memo.features.voicechat import ECHO_BOOST, PAUSE
from memo.settings import config, permissions, preferences, settings_file
from memo.settings.config import Settings, load_settings
from memo.system import autostart, clipboard, resources
from memo.system.hotkeys import Hotkeys
from memo.tools import all_tools, control, files
from memo.tools.memory import Memory
from memo.tools.notes import note_tools
from memo.tools.process import current_os
from memo.tools.reminders import Reminders
from memo.tools.screen import screen_tool, screenshot_tool
from memo.tools.tasks import Tasks
from memo.voice import languages
from memo.voice.audio import Microphone, Segmenter, chime, input_devices
from memo.voice.speech import LocalTranscriber
from memo.voice.wake import split_names

HISTORY_SHOWN = 200
RECENT_SHOWN = 6

log = logging.getLogger(__name__)

ENGINE_SIZE = 40_000_000  # roughly; only used for the progress bar


def wanted_models(settings: Settings) -> list[Model]:
    if not settings.local:
        return []
    return [CATALOG[settings.local_model], CATALOG[settings.stt_model]]


def missing(settings: Settings) -> list[dict[str, Any]]:
    """What still has to be downloaded before MeMo can start."""
    if not settings.local:
        return []
    found = []
    if not engine.installed(settings.data_dir, engine.use_gpu(settings.local_gpu)):
        found.append({"name": "AI engine (llama.cpp)", "size": ENGINE_SIZE})
    for model in wanted_models(settings):
        if files := model.missing(settings.data_dir):
            found.append({"name": model.title, "size": sum(size for _, size in files)})
    return found


def spoken(settings: Settings) -> list[str]:
    """The languages that can be chosen: those of the downloaded speech models."""
    if not settings.local:
        return [*languages.CODES, languages.AUTOMATIC]
    return languages.offered(
        model.languages
        for model in CATALOG.values()
        if model.kind == "stt"
        and (model.id == settings.stt_model or not model.missing(settings.data_dir))
    )


class Cancelled(Exception):
    """The user stopped a download; what arrived is kept and continued next time."""


class Controller:
    """Public methods are called by the window, from its own threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: deque[dict[str, Any]] = deque(maxlen=200)
        self._phase = "setup"  # setup, downloading, loading, ready, error
        self._error = ""
        self._done = 0
        self._total = 0
        self._assistant: Assistant | None = None
        self._api: LocalApi | None = None
        self._llm: LLMClient | None = None
        self._tools: dict = {}
        self._pending_command = ""
        self._hotkeys = Hotkeys()
        self._hub = Hub(self)
        self._engine: engine.Engine | None = None
        self._revived = float("-inf")  # when the local model was last started again
        self._microphone: Microphone | None = None
        self._voice = None  # the voice conversation, while it runs
        self._listening = True
        self._timers = threading.Event()  # set to end the reminder thread
        self.visible = True  # whether the window is on screen; it updates less when not
        self.on_attention = lambda: None  # set by the window, to come to the front
        self.on_control = lambda: None  # set by the window, to get out of the way
        # Set by the window: show a file picker and return the chosen paths.
        self.pick_paths: Callable[[bool], list[str]] = lambda folder: []
        # Set by the window: ask where to save a file ("" when cancelled).
        self.pick_save: Callable[[str], str] = lambda name: ""
        self._import: tuple[int, int] | None = None  # (bytes done, bytes to do)
        self._transcriber: LocalTranscriber | None = None
        self._fetch: dict[str, Any] | None = None  # a download beside the running models
        self._cancel = threading.Event()
        self._prefs = preferences.load()
        self._levels = permissions.load()
        self._meter = resources.Meter()
        control.prefer(int(self._prefs["MONITOR"]))

    @property
    def listening(self) -> bool:
        return self._listening

    def open(self) -> None:
        """Start right away when nothing is missing."""
        self._sync_api()
        settings = load_settings()
        if not missing(settings) and (settings.local or settings.llm_api_key):
            self._begin("loading")

    # Called by the window.

    def poll(self) -> dict[str, Any]:
        settings = load_settings()
        events = []
        while self._events:
            events.append(self._events.popleft())
        return {
            "phase": self._phase,
            "error": self._error,
            "needs": missing(settings) if self._phase in ("setup", "error") else [],
            "importing": self._import,
            "fetch": dict(self._fetch) if self._fetch else None,
            "done": self._done,
            "total": self._total,
            "listening": self._listening and self._microphone is not None,
            "level": self._microphone.level if self._microphone else 0.0,
            "awake": self._assistant.awake if self._assistant else False,
            "resumable": self._assistant.resumable if self._assistant else False,
            "settings": {
                "ai": "local" if settings.local else "gemini",
                "model": settings.local_model,
                "speech": settings.stt_model,
                "gpu": settings.local_gpu,
                "language": settings.language,
                "languages": spoken(settings),
                "keys": 0 if settings.local else len(split_keys(settings.llm_api_key)),
            },
            "prefs": self._prefs,
            "look": self._hub.features["appearance"].look(),
            "events": events,
            "visible": self.visible,
        }

    def models(self) -> dict[str, Any]:
        """The local models, and which of them suit this computer."""
        settings = load_settings()
        computer = hardware.detect()
        best = hardware.recommend(
            computer, settings.language, hardware.free_disk_gb(settings.data_dir)
        )
        chosen = (settings.local_model, settings.stt_model) if settings.local else ()
        return {
            "reason": best.reason,
            "best_in_use": chosen == (best.llm, best.speech),
            "hardware": {
                "ram": computer.ram_gb,
                "cores": computer.cores,
                "gpu": computer.gpu,
                "vram": computer.vram_gb,
                "disk": hardware.free_disk_gb(settings.data_dir),
            },
            "models": [
                {
                    "id": model.id,
                    "kind": model.kind,
                    "title": model.title,
                    "note": model.note,
                    "size": model.size,
                    "ram": model.ram_gb,
                    "installed": not model.missing(settings.data_dir),
                    "selected": model.id in chosen,
                    "recommended": model.id in (best.llm, best.speech),
                    "fits": hardware.fits(computer, model.ram_gb),
                    "custom": model.custom,
                }
                for model in CATALOG.values()
            ],
        }

    def use(self, model_id: str) -> None:
        """Switch to a local model, downloading it first when needed."""
        model = CATALOG.get(str(model_id))
        if not model or self._phase in ("downloading", "loading") or self._fetching(model.id):
            return
        key = "LOCAL_MODEL" if model.kind == "llm" else "STT_MODEL"
        self._restart({"MEMO_AI": "local", key: model.id})
        self.install()

    def choose(self, llm: str, speech: str, language: str = "") -> None:
        """The models picked on the first screen; "Download and start" fetches them."""
        if self._phase in ("downloading", "loading"):
            return
        picked = {"LOCAL_MODEL": CATALOG.get(str(llm)), "STT_MODEL": CATALOG.get(str(speech))}
        kinds = {"LOCAL_MODEL": "llm", "STT_MODEL": "stt"}
        values = {k: m.id for k, m in picked.items() if m and m.kind == kinds[k]}
        if language:
            values["MEMO_LANGUAGE"] = languages.known(str(language))
        config.save(values)

    def fetch(self, model_id: str) -> None:
        """Download a model without switching to it; MeMo keeps working meanwhile."""
        model = CATALOG.get(str(model_id))
        if not model or self._phase in ("downloading", "loading"):
            return
        with self._lock:
            if self._fetch or self._import:
                return
            self._cancel.clear()
            self._fetch = {"id": model.id, "done": 0, "total": model.size}
        threading.Thread(target=self._fetch_model, args=(model,), daemon=True).start()

    def cancel_fetch(self) -> None:
        self._cancel.set()

    def delete_model(self, model_id: str) -> None:
        """Remove a model's files; one the user added is also taken off the list."""
        settings = load_settings()
        model = CATALOG.get(str(model_id))
        in_use = [m.id for m in wanted_models(settings)] if self._phase != "setup" else []
        if not model or model.id in in_use or self._fetching(model.id) or self._import:
            return
        shutil.rmtree(model.folder(settings.data_dir), ignore_errors=True)
        if model.custom:
            custom_models.remove(self._custom_file(), model.id)
        self._emit("models_changed")

    def add_model(self, repo: str) -> str:
        """Add a model from Hugging Face to the list; return what happened."""
        try:
            model = custom_models.add(self._custom_file(), str(repo))
        except custom_models.ModelProblem as error:
            return str(error)
        except OSError as error:
            return f"Could not save the model list: {error.strerror}"
        kind = "command" if model.kind == "llm" else "speech"
        return f"Added {model.title} to the {kind} models."

    def import_models(self, folder: bool) -> None:
        """Ask for files the user downloaded and bring in the supported models."""
        if self._import or self._fetch or self._phase in ("downloading", "loading"):
            return
        if not (paths := self.pick_paths(folder is True)):
            return
        self._import = (0, 0)
        threading.Thread(target=self._bring_in, args=([Path(p) for p in paths],)).start()

    def use_recommended(self) -> None:
        """Switch to the models that suit this computer, downloading what is missing."""
        if self._fetch or self._phase in ("downloading", "loading"):
            return
        settings = load_settings()
        best = hardware.recommend(
            hardware.detect(), settings.language, hardware.free_disk_gb(settings.data_dir)
        )
        self._restart({"MEMO_AI": "local", "LOCAL_MODEL": best.llm, "STT_MODEL": best.speech})
        self.install()

    def ui_languages(self) -> list[dict]:
        """The languages the window can be shown in."""
        return localization.languages(load_settings().data_dir)

    def ui_language(self, code: str) -> dict:
        return localization.load(load_settings().data_dir, str(code))

    def set_preference(self, name: str, value: str) -> None:
        """Save one choice from the settings screen and apply it at once."""
        if not preferences.valid(name, value):
            return
        config.write({**config.read_saved(), name: value})
        self._prefs = preferences.load()
        self._hub.features["appearance"].preference_chosen(name)
        if name == "AUTOSTART":
            try:
                autostart.set_enabled(value == "on")
            except OSError as error:
                self._emit("error", text=f"Could not change the start-up setting: {error}")
        self._apply_preferences()
        if name == "LOCAL_API":
            self._sync_api()
        if name == "MIC_DEVICE" and self._microphone:
            self._microphone.stop()
            self.listen(self._listening)

    def local_api(self) -> dict[str, Any]:
        """What Settings shows: where other programs reach MeMo, and with which token."""
        if not self._api:
            return {"running": False, "port": PORT, "token": ""}
        return {"running": True, "port": self._api.port, "token": self._api_token()}

    def new_api_token(self) -> None:
        """Programs using the old token are refused from now on."""
        self._api_token(new=True)

    def poll_language(self) -> str:
        """The language the user speaks."""
        return load_settings().language

    def features(self) -> list[dict[str, str]]:
        return self._hub.list()

    def feature_page(self, name: str) -> list[dict[str, Any]]:
        found = self._hub.features.get(str(name))
        return found.page() if found else []

    def feature(self, name: str, action: str, args: dict[str, Any] | None = None) -> dict:
        """A button or form on a Toolbox page."""
        found = self._hub.features.get(str(name))
        if not found:
            return {"ok": False, "message": "That is not available."}
        return found.run(str(action), args if isinstance(args, dict) else {})

    def pick(self, folder: bool) -> str:
        """Ask the user for a file or folder; "" when cancelled."""
        found = self.pick_paths(folder is True)
        return found[0] if found else ""

    def permissions(self) -> list[dict[str, Any]]:
        return [
            {
                "id": group.id,
                "title": group.title,
                "description": group.description,
                "level": self._levels[group.id],
                "area": permissions.AREA_OF.get(group.id, "Other"),
            }
            for group in permissions.GROUPS
        ]

    def set_permission(self, group: str, level: str) -> None:
        if group not in self._levels or level not in permissions.LEVELS:
            return
        config.write({**config.read_saved(), permissions.key(group): level})
        self._levels = permissions.load()

    def environment(self) -> dict[str, Any]:
        """What the settings screen needs to know about this computer."""
        try:
            microphones = list(dict.fromkeys(name for _, name in input_devices()))
        except Exception:  # PortAudio raises its own types
            log.warning("Could not list microphones", exc_info=True)
            microphones = []
        try:
            monitors = [f"{m['width']} × {m['height']}" for m in control.monitors()]
        except Exception:  # mss raises platform-specific errors
            log.warning("Could not list monitors", exc_info=True)
            monitors = []
        return {
            "monitors": monitors,
            "microphones": microphones,
            "autostart": autostart.AVAILABLE,
            "version": __version__,
            "data": str(load_settings().data_dir),
        }

    def new_conversation(self) -> None:
        if self._assistant:
            self._assistant.new_conversation()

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

    def dashboard(self) -> dict[str, Any]:
        """What the Home page shows beside the conversation."""
        settings = load_settings()
        if settings.local:
            command, speech = (model.title for model in wanted_models(settings))
        else:
            command, speech = settings.llm_model, settings.transcribe_model
        return {
            "local": settings.local,
            "model": command,
            "speech": speech,
            "resources": self._meter.read(settings.data_dir),
            "recent": self.history()[:RECENT_SHOWN],
        }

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

    def load_settings_file(self) -> str:
        """Take over the settings of a file the user picks, and restart with them."""
        if self._phase in ("downloading", "loading") or not (paths := self.pick_paths(False)):
            return ""
        try:
            count = settings_file.load(Path(paths[0]))
        except settings_file.SettingsProblem as error:
            return str(error)
        self._prefs, self._levels = preferences.load(), permissions.load()
        self._restart({})
        self.open()
        return f"Loaded {count} settings."

    def install(self) -> None:
        if not any(self._fetching(m.id) for m in wanted_models(load_settings())):
            self._begin("downloading")

    def command(self, text: str) -> bool:
        """Take a typed command; False while the model is not ready for one."""
        if not self._assistant:
            return False
        text = str(text)
        if not self._switch_model(text):
            self._assistant.command(text)
        return True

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

    def _switch_model(self, text: str) -> bool:
        """Use the model chosen for this program or task. A local one needs a restart."""
        wanted = self._hub.model_for(text)
        settings = load_settings()
        if not settings.local:
            if self._llm:
                self._llm.override = wanted
            return False
        model = CATALOG.get(wanted)
        if not model or model.id == settings.local_model or model.missing(settings.data_dir):
            return False
        if not self._assistant.idle:
            return False
        self._pending_command = text  # sent by the tick once the model is loaded
        self.use(model.id)
        return True

    def record_reply(self, app: str) -> None:
        """Note in the audit log that a notification was answered; never the words."""
        audit = AuditLog(load_settings().data_dir / "logs" / "audit.log")
        audit.record("computer", "type_text", {"program": app}, "ok")

    def library(self) -> list[dict[str, str]]:
        """What the command panel suggests: the user's own commands, then the ready ones."""
        own = routines.sentences(load_settings().data_dir / "config" / "commands.json")
        mine = [
            {"group": "Mine", "icon": "i-star", "title": text, "english": text, "persian": text}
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

    def answer(self, request: str, approved: bool) -> None:
        if self._assistant:
            self._assistant.answer(str(request), approved is True)

    def quick(self, name: str) -> None:
        if self._assistant:
            self._assistant.quick(str(name))

    def stop(self) -> None:
        if self._assistant:
            self._assistant.stop()

    def resume(self) -> None:
        if self._assistant:
            self._assistant.resume()

    def listen(self, on: bool) -> None:
        self._listening = bool(on)
        if not self._microphone:
            return
        try:
            self._microphone.start() if on else self._microphone.stop()
        except Exception as error:  # PortAudio raises its own types
            log.exception("Microphone failed")
            self._listening = False
            self._emit("error", text=f"The microphone is not available: {error}")

    def save(self, values: dict[str, str]) -> None:
        """Store the settings screen and restart with them."""
        if self._phase in ("downloading", "loading"):
            return
        values = {key: str(value).strip() for key, value in values.items()}
        if not values.get("LLM_API_KEY"):
            values.pop("LLM_API_KEY", None)  # empty means "keep the saved keys"
        self._restart(values)
        self.open()

    def _restart(self, values: dict[str, str]) -> None:
        config.save(values)
        self.close()
        self._phase, self._error = "setup", ""
        self._prefs = preferences.load()
        self._sync_api()

    def open_commands_file(self) -> None:
        path = load_settings().data_dir / "config" / "commands.json"
        routines.create(path)
        webbrowser.open(path.as_uri())

    def close(self) -> None:
        self._timers.set()
        self._hub.close()
        if self._api:
            self._api.close()
            self._api = None
        if self._microphone:
            self._microphone.stop()
            self._microphone = None
        self._voice = None
        if self._assistant:
            self._assistant.close()
            self._assistant = None
        if self._engine:
            self._engine.stop()
            self._engine = None
        self._llm = None

    # Internal.

    def _api_token(self, new: bool = False) -> str:
        return read_token(load_settings().data_dir / "config" / "api_token", new)

    def _api_command(self, text: str) -> bool:
        if self._phase != "ready" or not self._assistant:
            return False
        self._assistant.command(text)
        return True

    def _sync_api(self) -> None:
        """Start or stop the local API as the setting says."""
        wanted = self._prefs["LOCAL_API"] == "on"
        if wanted and not self._api:
            try:
                self._api_token()
                self._api = LocalApi(self._api_token, self._api_command, lambda: self._phase)
            except OSError as error:
                log.warning("Could not start the local API", exc_info=True)
                self._emit("error", text=f"Could not start the local API: {error}")
        elif not wanted and self._api:
            self._api.close()
            self._api = None

    def _fetching(self, model_id: str) -> bool:
        return bool(self._fetch and self._fetch["id"] == model_id)

    def _custom_file(self) -> Path:
        return load_settings().data_dir / "config" / "custom_models.json"

    def _fetch_model(self, model: Model) -> None:
        data_dir = load_settings().data_dir
        folder = model.folder(data_dir)

        def progress(count: int) -> None:
            if self._cancel.is_set():
                raise Cancelled
            self._fetch["done"] += count

        try:
            missing_files = model.missing(data_dir)
            self._fetch["done"] = model.size - sum(size for _, size in missing_files)
            for name, _ in missing_files:
                download(model.url(name), folder / name, progress)
            self._emit("fetched", ok=True, text=f"{model.title} is downloaded.")
        except Cancelled:
            self._emit("fetched", ok=True, text="Download stopped. It continues where it stopped.")
        except (DownloadError, OSError) as error:
            self._emit("fetched", ok=False, text=str(error))
        finally:
            self._fetch = None

    def _bring_in(self, paths: list[Path]) -> None:
        data_dir = load_settings().data_dir
        try:
            found = importing.find(paths, data_dir)
            if not found:
                self._emit("imported", ok=False, text=importing.why_nothing(paths, data_dir))
                return
            total = sum(item.size for item in found)
            self._import = (0, total)

            def progress(count: int) -> None:
                self._import = (self._import[0] + count, total)

            for item in found:
                importing.install(item, data_dir, progress)
                if item.entry:
                    custom_models.remember(self._custom_file(), item.entry)
                    self._emit("models_changed")
            names = []
            for item in found:
                rest = sum(size for _, size in item.model.missing(data_dir))
                note = f" ({rest / 1e6:.0f} MB more will be downloaded)" if rest else ""
                names.append(item.model.title + note)
            self._emit("imported", ok=True, text=f"Imported: {', '.join(names)}.")
        except (importing.ImportProblem, OSError) as error:
            self._emit("imported", ok=False, text=str(error))
        finally:
            self._import = None

    def _ring(self, reminders: Reminders, stop: threading.Event) -> None:
        while not stop.wait(1):
            try:
                due = reminders.due()
            except (OSError, ValueError):
                log.warning("Could not read the reminders", exc_info=True)
                return
            for text in due:
                self._emit("reminder", text=text)
            self._tick()

    def _commands(self) -> CommandLog:
        return CommandLog(load_settings().data_dir / "logs" / "commands.log")

    def _tasks(self) -> Tasks:
        return Tasks(load_settings().data_dir / "data" / "tasks.json")

    def _schedules(self) -> Schedules:
        return Schedules(load_settings().data_dir / "data" / "schedules.json")

    def _tick(self) -> None:
        """Once a second while running: tasks that became due, and scheduled commands."""
        try:
            for title in self._tasks().to_remind(date.today()):
                self._emit("reminder", text=title)
            self._revive_engine()
            for command in self._schedules().due():
                self.command(command)
            self._hub.tick()
            self._hotkeys.set(self._hub.wanted_hotkeys())
            if self._pending_command and self._phase == "ready" and self._assistant:
                text, self._pending_command = self._pending_command, ""
                self._assistant.command(text)
        except (OSError, ValueError, KeyError, TypeError):
            log.warning("Could not read the tasks or schedules", exc_info=True)

    def _revive_engine(self) -> None:
        """Start the local model again if it stopped by itself, at most every five minutes."""
        running = self._engine
        if self._phase != "ready" or not running or not running.died:
            return
        if time.monotonic() - self._revived < 300:
            return
        self._revived = time.monotonic()
        running.launch()
        self._emit("error", text="The local model stopped and is being started again.")

    def _memory(self) -> Memory:
        return Memory(load_settings().data_dir / "data" / "memory.json")

    def _apply_preferences(self) -> None:
        prefs = self._prefs
        control.prefer(int(prefs["MONITOR"]))
        names = split_names(prefs["WAKE_NAME"]) if prefs["WAKE_WORD"] == "on" else []
        if self._assistant:
            self._assistant.set_names(names)
            self._assistant.follow_up = int(prefs["FOLLOW_UP"])
            self._assistant.confirm_seconds = int(prefs["CONFIRM_SECONDS"])
            self._assistant.plan_first = prefs["PLAN_FIRST"] == "on"
            self._assistant.voice_approves_critical = prefs["CRITICAL_CONFIRM"] == "voice"
        if self._transcriber:
            self._transcriber.hotwords = prefs["WAKE_NAME"] if names else None
            self._transcriber.beam_size = preferences.BEAM_SIZE[prefs["SPEECH_ACCURACY"]]
        if self._microphone:
            self._microphone.device = prefs["MIC_DEVICE"]
            self._microphone.live = prefs["LIVE_TEXT"] == "on"
            segmenter = self._microphone.segmenter
            segmenter.min_level = preferences.SENSITIVITY[prefs["MIC_SENSITIVITY"]]
            segmenter.silence = preferences.PAUSE_SECONDS[prefs["PAUSE"]]
        if self._voice:  # in a conversation every sentence counts, and turns are quick
            if self._assistant:
                self._assistant.set_names([])
            if self._microphone:
                self._microphone.segmenter.silence = min(
                    PAUSE, preferences.PAUSE_SECONDS[prefs["PAUSE"]])

    def voice_mode(self, conversation) -> None:
        """Start (or with None end) talking back and forth without the name."""
        self._voice = conversation
        if self._assistant:
            self._assistant.voice_filter = conversation.accept if conversation else None
            self._assistant.stream_to(
                conversation.heard_text if conversation else self._show_piece)
        if self._microphone:
            self._microphone.on_block = self._heard_block if conversation else None
            self._microphone.segmenter.boost = 1.0
        self._apply_preferences()

    def _heard_block(self, segmenter: Segmenter) -> None:
        if voice := self._voice:
            segmenter.boost = ECHO_BOOST if voice.speaker.playing else 1.0
            voice.voice_heard(segmenter.speech)

    def _allowed(self, tools: dict) -> dict:
        tools = control.hands_free(tools, self._prefs["AUTOPILOT"] == "on")
        # Before the permissions, so that "Ask every time" on the Access page still asks.
        tools = control.only_critical(tools, self._prefs["NO_ASK"] == "on")
        allowed = permissions.apply(tools, self._hub.tighten(self._levels))
        blocked = self._hub.blocked_tools()  # single abilities the user switched off
        return {name: tool for name, tool in allowed.items() if name not in blocked}

    def _show_piece(self, piece: str) -> None:
        # Straight to the window: nothing else wants every few letters.
        self._events.append({"kind": "delta", "text": piece})

    def _emit(self, kind: str, **data: Any) -> None:
        self._events.append({"kind": kind, **data})
        self._hub.observe(kind, data)
        if kind == "transcript" and self._hub.features["insights"].recording():
            try:
                self._commands().add(str(data.get("text", "")))
            except OSError:
                log.warning("Could not save the command", exc_info=True)
        if kind == "reminder" or (
            kind == "wake" and self._prefs["WAKE_SOUND"] == "on" and not self._hub.quiet()
        ):
            try:
                chime()
            except Exception:  # no speaker is not a reason to fail
                log.warning("Could not play the wake sound", exc_info=True)
        if kind in ("wake", "confirm", "reminder"):
            self.on_attention()
        # MeMo's own window would hide what it is about to look at.
        if kind == "action" and data.get("tool") in ("look_at_screen", "click", "click_text"):
            self.on_control()

    def _begin(self, phase: str) -> None:
        with self._lock:
            if self._phase in ("downloading", "loading", "ready"):
                return
            self._phase, self._error, self._done, self._total = phase, "", 0, 0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            settings = load_settings()
            if not settings.local and not settings.llm_api_key:
                raise engine.EngineError("Add a Gemini API key in Settings.")
            self._download(settings)
            self._phase = "loading"
            self._start(settings)
            self._phase = "ready"
        except (engine.EngineError, DownloadError) as error:
            self._phase, self._error = "error", str(error)
        except Exception as error:  # model loading raises many types
            log.exception("Could not start")
            self._phase, self._error = "error", f"Could not start: {error}"

    def _progress(self, count: int) -> None:
        self._done += count

    def _download(self, settings: Settings) -> None:
        needs = missing(settings)
        if not needs:
            return
        self._total = sum(item["size"] for item in needs)
        if settings.local:
            engine.ensure_engine(
                settings.data_dir, engine.use_gpu(settings.local_gpu), self._progress
            )
        for model in wanted_models(settings):
            folder: Path = model.folder(settings.data_dir)
            for name, _ in model.missing(settings.data_dir):
                download(model.url(name), folder / name, self._progress)

    def _start(self, settings: Settings) -> None:
        transcriber = None
        base_url, api_key = settings.llm_base_url, settings.llm_api_key
        if settings.local:
            gpu = engine.use_gpu(settings.local_gpu)
            llm_model, speech = wanted_models(settings)
            folder = llm_model.folder(settings.data_dir)
            weights, *vision = (folder / name for name, _ in llm_model.files)
            program = engine.installed(settings.data_dir, gpu)
            self._engine = engine.Engine(
                program,
                weights,
                vision[0] if vision else None,
                settings.data_dir / "logs" / "engine.log",
                gpu,
                sleep_after=int(self._prefs["IDLE_UNLOAD"]) * 60,
                used=settings.data_dir / "data" / "vision_used",
            )
            path = str(speech.folder(settings.data_dir))
            transcriber = LocalTranscriber(path, settings.stt_device)
            if self._listening:  # with the microphone off it is loaded at first use
                transcriber.load()  # while the engine loads its model
            self._engine.wait_until_ready()
            base_url, api_key = f"{self._engine.url}/v1/", self._engine.api_key
        llm = LLMClient(
            base_url,
            api_key,
            settings.llm_model,
            transcribe_model=settings.transcribe_model,
            thinking=settings.thinking,
            transcriber=transcriber,
            timeout=300 if settings.local else 60,
        )
        if self._engine:
            llm.before_images = self._engine.need_vision
        memory = Memory(settings.data_dir / "data" / "memory.json")
        tools = all_tools()
        data = settings.data_dir / "data"
        reminders = Reminders(data / "reminders.json")
        commands = settings.data_dir / "config" / "commands.json"
        routines.create(commands)
        extra = (screen_tool(llm), screenshot_tool(data / "screenshots"), *memory.tools())
        listed = (*reminders.tools(), *note_tools(data / "notes.txt"), *self._tasks().tools())
        listed += tuple(self._hub.tools())
        for tool in (*extra, *listed):
            tools[tool.name] = tool
        audit = AuditLog(settings.data_dir / "logs" / "audit.log")
        self._llm = llm
        self._tools = tools
        self._assistant = Assistant(
            llm,
            tools,
            audit,
            lambda kind, data: self._emit(kind, **data),
            memory,
            settings.language,
            allowed=self._allowed,
            routines=lambda text: self._hub.routine(text) or routines.steps(commands, text),
            context=self._hub.context,
        )
        self._assistant.stream_to(self._show_piece)  # the answer appears as it is written
        self._timers = threading.Event()
        threading.Thread(target=self._ring, args=(reminders, self._timers), daemon=True).start()
        # Live text only with local speech recognition: online it would spend the rate limit.
        partial = self._assistant.partial if llm.transcribes_locally else None
        self._microphone = Microphone(self._assistant.recording, Segmenter(), partial)
        self._transcriber = transcriber
        if settings.local:
            self._assistant.warm_up()
        self._apply_preferences()
        self.listen(self._listening)
