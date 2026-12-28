"""Everything the window can ask for: download, start, listen, and run commands."""

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from memo import __version__
from memo.ai import engine
from memo.ai.client import LLMClient, split_keys
from memo.ai.models import CATALOG
from memo.ai.download import DownloadError
from memo.assistant import Assistant
from memo.commands import routines
from memo.controller.data import DataMixin
from memo.controller.models import ModelsMixin, missing, wanted_models
from memo.controller.startup import Startup
from memo.controller.voice import VoiceMixin
from memo.core.audit import AuditLog
from memo.core.chats import Chats
from memo.settings import config, permissions, preferences, settings_file, words
from memo.settings.config import Settings, load_settings
from memo.system import autostart, usage
from memo.system.hotkeys import Hotkeys
from memo.system.status import Status
from memo.tools import all_tools, control
from memo.tools.memory import Memory
from memo.tools.notes import note_tools
from memo.tools.reminders import Reminders
from memo.tools.screen import screenshot_tool
from memo.voice import tts
from memo.voice.audio import Microphone, Segmenter, chime, input_devices
from memo.voice.speech import LocalTranscriber
from memo.voice.tinyasr import TinyAsrTranscriber
from memo.voice.wake import might_call, split_names

__all__ = ["Controller", "missing", "wanted_models"]

log = logging.getLogger(__name__)



def _model_name(settings: Settings) -> str:
    """The command model that answers, as shown at the top of the window."""
    if not settings.local:
        return settings.llm_model
    model = CATALOG.get(settings.local_model)
    return model.title if model else settings.local_model


class Controller(ModelsMixin, VoiceMixin, DataMixin):
    """Public methods are called by the window, from its own threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: deque[dict[str, Any]] = deque(maxlen=200)
        self._phase = "setup"  # setup, downloading, loading, ready, error
        self._error = ""
        self._done = 0
        self._total = 0
        self._assistant: Assistant | None = None
        self._chats = Chats(config.data_folder() / "data" / "chats.json")
        self._llm: LLMClient | None = None
        self._tools: dict = {}
        self.startup = Startup()
        self._voice: tuple[int, int] | None = None  # (bytes done, bytes to do)
        self.status = Status(self)
        self._engine: engine.Engine | None = None
        self._revived = float("-inf")  # when the local model was last started again
        self._microphone: Microphone | None = None
        self._listening = True
        self._timers = threading.Event()  # set to end the reminder thread
        self.visible = True  # whether the window is on screen; it updates less when not
        self.on_attention = lambda: None  # set by the window, to come to the front
        self.on_control = lambda: None  # set by the window, to get out of the way
        # Set by the window: hide the panel after counting down (seconds, "record" or "replay", key).
        self.countdown: Callable[[int, str, str], None] = lambda seconds, purpose, key: None
        self.end_quiet = lambda: None
        self._quiet = ""  # "record" or "replay" while all of MeMo stays out of sight
        self.on_mini = lambda: None  # set by the window, to open or close the small one
        self.has_panel = lambda: False  # set by the window: the floating panel is in use
        self.dismiss_panel = lambda: None  # set by the window: the panel's close button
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
        control.prefer(int(self._prefs["MONITOR"]))
        self._hotkeys = Hotkeys()
        self._demo = None  # the recording of what the user is showing
        self._shown_demo = None  # ... once stopped, until saved or thrown away
        self._gate: LocalTranscriber | None = None  # listens for the name only
        self._voice_lock = threading.Lock()  # one download of the voice at a time

    @property
    def listening(self) -> bool:
        return self._listening

    def open(self) -> None:
        """Start right away when nothing is missing."""
        settings = load_settings()
        if not missing(settings) and (settings.local or settings.llm_api_key):
            self._begin("loading")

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
            "voice": self._voice,
            "startup": self.startup.view(),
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
                "keys": 0 if settings.local else len(split_keys(settings.llm_api_key)),
            },
            "prefs": self._prefs,
            "events": events,
            "demo": len(self._demo.steps) if self._demo else None,
            "chat": self._chats.current,
            "usage": usage.read(),
            "model_name": _model_name(settings),
            "visible": self.visible,
        }

    def set_preference(self, name: str, value: str) -> None:
        """Save one choice from the settings screen and apply it at once."""
        if not preferences.valid(name, value):
            return
        config.write({**config.read_saved(), name: value})
        self._prefs = preferences.load()
        if name == "AUTOSTART":
            try:
                autostart.set_enabled(value == "on")
            except OSError as error:
                self._emit("error", text=f"Could not change the start-up setting: {error}")
        self._apply_preferences()
        if name == "SPEAK" and value == "on":
            self._get_voice()
        if name == "MIC_DEVICE" and self._microphone:
            self._microphone.stop()
            self.listen(self._listening)

    def reset_settings(self) -> str:
        """Put every preference and permission back; the model and API keys stay."""
        if self._quiet or self._demo:
            return "Wait until the recording or replay is finished."
        dropped = {*preferences.PREFERENCES, "NO_ASK", "AUTOPILOT",
                   *(permissions.key(group) for group in self._levels)}
        saved = config.read_saved()
        config.write({name: value for name, value in saved.items() if name not in dropped})
        before = self._prefs
        self._prefs, self._levels = preferences.load(), permissions.load()
        if before["AUTOSTART"] == "on":
            try:
                autostart.set_enabled(False)
            except OSError:
                log.warning("Could not change the start-up setting", exc_info=True)
        self._apply_preferences()
        if before["MIC_DEVICE"] and self._microphone:
            self._microphone.stop()
            self.listen(self._listening)
        return "Settings are back to their defaults."

    def permissions(self) -> list[dict[str, Any]]:
        return [
            {
                "id": group.id,
                "title": group.title,
                "description": group.description,
                "level": self._levels[group.id],
            }
            for group in permissions.GROUPS
        ]

    def set_permission(self, group: str, level: str) -> None:
        if group not in self._levels or level not in permissions.LEVELS:
            return
        config.write({**config.read_saved(), permissions.key(group): level})
        self._levels = permissions.load()

    def set_access_mode(self, mode: str) -> None:
        """One choice for how much to ask; groups that are switched off stay off."""
        if mode != "never" and not preferences.valid("ASK", mode):
            return
        level = "always" if mode == "never" else "normal"
        saved = config.read_saved()
        for group, current in self._levels.items():
            if current != "off":
                saved[permissions.key(group)] = level
        if mode != "never":
            saved["ASK"] = mode
        config.write(saved)
        self._prefs, self._levels = preferences.load(), permissions.load()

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

    def command(self, text: str) -> bool:
        """Take a typed command; False while the model is not ready for one."""
        if not self._assistant:
            return False
        self._assistant.command(str(text))
        return True

    def answer(self, request: str, approved: bool) -> None:
        if self._assistant:
            self._assistant.answer(str(request), approved is True)

    def stop(self) -> None:
        tts.stop()
        if self._assistant:
            self._assistant.stop()

    def resume(self) -> None:
        if self._assistant:
            self._assistant.resume()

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
        self.startup.reset()
        self._phase, self._error = "setup", ""
        self._prefs = preferences.load()

    def close(self) -> None:
        self._timers.set()
        self._hotkeys.stop()
        if self._demo:
            self._demo.stop()
            self._demo = None
        tts.stop()
        self._gate = None
        if self._microphone:
            self._microphone.stop()
            self._microphone = None
        if self._assistant:
            self._assistant.close()
            self._assistant = None
        if self._engine:
            self._engine.stop()
            self._engine = None
        self._llm = None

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

    def _tick(self) -> None:
        """Once a second while running: tasks that became due, and scheduled commands."""
        try:
            for title in self._tasks().to_remind(date.today()):
                self._emit("reminder", text=title)
            self._revive_engine()
            for command in self._schedules().due():
                self.command(command)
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

    def _apply_preferences(self) -> None:
        prefs = self._prefs
        control.prefer(int(prefs["MONITOR"]))
        names = split_names(prefs["WAKE_NAME"]) if prefs["WAKE_WORD"] == "on" else []
        if self._assistant:
            self._assistant.set_names(names)
            self._assistant.follow_up = int(prefs["FOLLOW_UP"])
            # Only a local model rewrites requests; an online one would cost a second call.
            local = load_settings().local
            self._assistant.plan_first = local and prefs["PLAN_FIRST"] == "on"
            self._assistant.set_planning(prefs["PLAN_LEVEL"] == "brief", int(prefs["PLAN_WORDS"]))
            self._assistant.min_words = int(prefs["ALWAYS_WORDS"])
            self._assistant.voice_approves_critical = prefs["CRITICAL_CONFIRM"] == "voice"
            self._assistant.confirm_seconds = int(prefs["APPROVAL_SECONDS"])
            self._assistant.set_limits(int(prefs["MAX_STEPS"]), float(prefs["REPLAY_SPEED"]))
            self._assistant.set_replay_check(prefs["REPLAY_CHECK"], float(prefs["REPLAY_PATIENCE"]))
        if self._transcriber:
            expected = [prefs["WAKE_NAME"] if names else "", prefs["STT_WORDS"].strip()]
            self._transcriber.hotwords = ", ".join(word for word in expected if word) or None
            self._transcriber.beam_size = preferences.BEAMS[prefs["STT_MODE"]]
        if self._microphone:
            self._microphone.device = prefs["MIC_DEVICE"]
            segmenter = self._microphone.segmenter
            segmenter.min_level = preferences.SENSITIVITY[prefs["MIC_SENSITIVITY"]]
            segmenter.silence = float(prefs["SPEECH_PAUSE"])
            # Live text takes the model's time from the answer.
            self._microphone.live = prefs["STT_MODE"] != "fast"
        if self._gate:
            self._gate.hotwords = prefs["WAKE_NAME"]
        if self._assistant:
            self._set_hotkeys()

    def _allowed(self, tools: dict) -> dict:
        # Before the permissions, so that a group set to "ask" still asks.
        tools = control.ask_before(tools, self._prefs["ASK"])
        return permissions.apply(tools, self._levels)

    def _show_piece(self, piece: str) -> None:
        # Straight to the window: nothing else wants every few letters.
        self._events.append({"kind": "delta", "text": piece})

    def _emit(self, kind: str, **data: Any) -> None:
        if kind == "recorded":
            try:  # the window only needs to know which one to offer again
                data = {"id": self._recordings().add(data["title"], data["steps"])}
            except (OSError, TypeError, ValueError):
                log.warning("Could not record the task", exc_info=True)
                return
        self._events.append({"kind": kind, **data})
        self.status.observe(kind, data)
        try:
            self._chats.observe(kind, data)
            if kind in ("reply", "stopped", "error") and self._assistant:
                self._chats.keep_turns(self._assistant.turns)
        except (OSError, TypeError, ValueError):
            log.warning("Could not save the chat", exc_info=True)
        if kind == "transcript":
            try:
                self._commands().add(str(data.get("text", "")))
            except OSError:
                log.warning("Could not save the command", exc_info=True)
        if kind == "reminder" or (kind == "wake" and self._prefs["WAKE_SOUND"] == "on"):
            try:
                chime()
            except Exception:  # no speaker is not a reason to fail
                log.warning("Could not play the wake sound", exc_info=True)
        if kind in ("reply", "reminder") and self._prefs["SPEAK"] == "on":
            text = str(data.get("text", ""))
            threading.Thread(target=self._speak, args=(text,), daemon=True).start()
        # With the floating panel, MeMo's window stays where the user left it.
        if (kind in ("wake", "confirm", "reminder") and not self.has_panel()
                and (not self._quiet or kind == "confirm")):
            self.on_attention()
        if self._quiet == "replay":
            if kind == "confirm_closed":  # answered: out of the way again
                self.on_control()
            elif kind in ("reply", "error", "stopped"):
                self._leave_quiet()
        # MeMo's own window would hide what it is about to look at.
        if kind == "action" and data.get("tool") in ("look_at_screen", "click", "click_text"):
            self.on_control()

    def _begin(self, phase: str) -> None:
        with self._lock:
            if self._phase in ("downloading", "loading", "ready"):
                return
            self._phase, self._error, self._done, self._total = phase, "", 0, 0
            self.startup.begin(["check"])
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            settings = load_settings()
            if not settings.local and not settings.llm_api_key:
                raise engine.EngineError("Add a Gemini API key in Settings.")
            needed = missing(settings)
            stages = ["check", "tools"]
            if needed:
                stages.append("download")
            if settings.local:
                stages += ["engine", "model"]
            if self._listening:
                stages += ["speech", "microphone"] if settings.local else ["microphone"]
            self.startup.begin(stages)
            self.startup.enter("check")
            if needed:
                names = ", ".join(item["name"] for item in needed)
                self.startup.enter("download", names, counter=lambda: (self._done, self._total))
                self._download(settings)
            self._phase = "loading"
            self._start(settings)
            self.startup.finish()
            self._phase = "ready"
        except (engine.EngineError, DownloadError) as error:
            self.startup.fail()
            self._phase, self._error = "error", str(error)
        except Exception as error:  # model loading raises many types
            log.exception("Could not start")
            self.startup.fail()
            self._phase, self._error = "error", f"Could not start: {error}"

    def _start(self, settings: Settings) -> None:
        transcriber = None
        base_url, api_key = settings.llm_base_url, settings.llm_api_key
        if settings.local:
            gpu = engine.use_gpu(settings.local_gpu)
            llm_model, speech = wanted_models(settings)
            folder = llm_model.folder(settings.data_dir)
            paths = [folder / name for name, _ in llm_model.files]
            weights = paths[0]  # the first part, when the model is split
            vision = [path for path in paths if "mmproj" in path.name.lower()]
            program = engine.installed(settings.data_dir, gpu)
            self.startup.enter("engine", "Graphics card" if gpu else "Processor", expected=3)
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
            if speech.pack:
                transcriber = TinyAsrTranscriber(path, speech.pack, speech.language)
            else:
                transcriber = LocalTranscriber(path, settings.stt_device, language=speech.language)
            if self._listening:  # with the microphone off it is loaded at first use
                self.startup.enter("speech", speech.title, expected=8)
                transcriber.load()  # while the engine loads its model
            # How long it took last time is the best guess for this time.
            timing = settings.data_dir / "data" / "load_seconds"
            try:
                usual = float(timing.read_text(encoding="ascii"))
            except (OSError, ValueError):
                usual = 8 + llm_model.size / 150_000_000
            self.startup.enter("model", llm_model.title, expected=usual)
            began = time.monotonic()
            self._engine.wait_until_ready()
            try:
                timing.parent.mkdir(parents=True, exist_ok=True)
                timing.write_text(f"{time.monotonic() - began:.1f}", encoding="ascii")
            except OSError:
                log.debug("Could not keep the loading time", exc_info=True)
            base_url, api_key = f"{self._engine.url}/v1/", self._engine.api_key
        self.startup.enter("tools")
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
        words.create()
        extra = (screenshot_tool(data / "screenshots"), *memory.tools())
        listed = (*reminders.tools(), *note_tools(data / "notes.txt"), *self._tasks().tools())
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
            allowed=self._allowed,
            routines=lambda text: routines.steps(commands, text),
        )
        self._assistant.load_conversation(self._chats.turns())
        self._assistant.voice_filter = words.correct
        self._assistant.name_gate = self._name_gate(settings)
        self._assistant.stream_to(self._show_piece)  # the answer appears as it is written
        self._timers = threading.Event()
        threading.Thread(target=self._ring, args=(reminders, self._timers), daemon=True).start()
        # Live text only with local speech recognition: online it would spend the rate limit.
        partial = self._assistant.partial if llm.transcribes_locally else None
        self._microphone = Microphone(self._assistant.recording, Segmenter(), partial)
        self._transcriber = transcriber
        if transcriber:
            self._microphone.on_draft = self._recognize_early
        if settings.local:
            self._assistant.warm_up()
        self.startup.enter("microphone", self._prefs["MIC_DEVICE"] or "System default")
        self._apply_preferences()
        self.listen(self._listening)

    def _recognize_early(self, wav: str) -> None:
        """Called at the start of a pause, with the model that will hear the sentence first."""
        assistant, gate = self._assistant, self._gate
        model = self._transcriber if (not gate or (assistant and assistant.awake)) else gate
        if model:
            model.prefetch(wav)

    def _name_gate(self, settings: Settings) -> Callable[[str], Any] | None:
        """With Whisper tiny downloaded, it alone listens until the name is heard."""
        self._gate = None
        tiny = CATALOG["whisper-tiny"]
        # It only hears English, so it cannot listen first for another language.
        chosen = CATALOG[settings.stt_model]
        english = chosen.language == "en" and not chosen.pack  # TinyASR is quick enough alone
        if not (settings.local and english) or settings.stt_model == tiny.id or tiny.missing(settings.data_dir):
            return None
        self._gate = LocalTranscriber(str(tiny.folder(settings.data_dir)), "cpu")
        self._gate.warm_up()

        async def might_be_called(wav: str) -> bool:
            names = split_names(self._prefs["WAKE_NAME"])
            try:
                heard = await self._gate.transcribe(wav)
            except Exception:  # the full model decides instead
                return True
            return might_call(heard, names)

        return might_be_called
