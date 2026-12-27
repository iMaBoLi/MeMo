"""The microphone."""

import logging

from memo.settings.config import load_settings

log = logging.getLogger(__name__)


class VoiceMixin:
    def poll_language(self) -> str:
        """The language the user speaks."""
        return load_settings().language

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
