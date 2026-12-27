"""The microphone."""

import logging
import sys
import threading

from memo.ai.download import DownloadError
from memo.settings.config import load_settings
from memo.system.hotkeys import parse
from memo.voice import tts

log = logging.getLogger(__name__)


class VoiceMixin:
    def listen(self, on: bool) -> None:
        self._listening = bool(on)
        if not self._microphone:
            return
        try:
            self._microphone.start() if on else self._microphone.stop()
        except Exception as error:  # PortAudio raises its own types
            log.exception("Microphone failed")
            self._listening = False
            self._emit("error", text="The microphone is not available. Check that it is connected and pick it in "
                             f"Settings. ({error})")

    def _set_hotkeys(self) -> None:
        wanted = {}
        if combo := parse(self._prefs["PUSH_TO_TALK"]):
            wanted[combo] = (self._talk_start, self._talk_end)
        if combo := parse(self._prefs["MINI_KEY"]):
            wanted[combo] = (self._toggle_mini, None)
        self._hotkeys.set(wanted)

    def _talk_start(self) -> None:
        if not (self._microphone and self._assistant):
            return
        tts.stop()
        try:
            self._microphone.press()
        except Exception as error:  # PortAudio raises its own types
            log.warning("Could not open the microphone", exc_info=True)
            self._emit("error", text="The microphone is not available. Check that it is connected and pick it in "
                             f"Settings. ({error})")
            return
        self._emit("listening")

    def _talk_end(self) -> None:
        if not (self._microphone and self._assistant):
            return
        if wav := self._microphone.release():
            self._assistant.recording(wav, direct=True)
        else:
            self._emit("idle")

    def _toggle_mini(self) -> None:
        self.on_mini()

    def _get_voice(self) -> None:
        """Download the voice in the background when it is not here yet."""
        data_dir = load_settings().data_dir
        if tts.installed(data_dir) or not self._voice_lock.acquire(blocking=False):
            return

        total = sum(size for _, size in tts.VOICE_FILES) + tts.PROGRAMS[
            "win32" if sys.platform == "win32" else "linux"][1]
        self._voice = (0, total)

        def progress(count: int) -> None:
            self._voice = (self._voice[0] + count, total)

        def work() -> None:
            try:
                tts.install(data_dir, progress)
                self._emit("fetched", ok=True, text="The voice is ready.")
            except (DownloadError, OSError) as error:
                self._emit("fetched", ok=False, text=str(error))
            finally:
                self._voice = None
                self._voice_lock.release()

        threading.Thread(target=work, daemon=True).start()

    def _speak(self, text: str) -> None:
        segmenter = self._microphone.segmenter if self._microphone else None
        try:
            if segmenter:
                segmenter.boost = 3.0  # so that MeMo does not answer itself
            tts.say(load_settings().data_dir, text)
        except Exception:  # piper and PortAudio raise many types
            log.warning("Could not speak", exc_info=True)
        finally:
            if segmenter:
                segmenter.boost = 1.0
