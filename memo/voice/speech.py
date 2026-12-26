"""Speech to text on this computer with faster-whisper."""

import asyncio
import base64
import io
import logging
import os
import threading

from memo.ai.client import LLMError
from memo.voice.languages import CODES

log = logging.getLogger(__name__)

# Worker threads sleep between sentences instead of spinning on the processor.
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")


class LocalTranscriber:
    """One faster-whisper model, given as a folder on this computer."""

    def __init__(self, model: str, device: str = "cpu", hotwords: str | None = None) -> None:
        self._folder = model
        self._device = device
        self.hotwords = hotwords  # words to expect, such as the assistant's name
        self.beam_size = 1  # more is more accurate and slower
        self._model = None
        self._lock = threading.Lock()

    def load(self):
        """Return the model, loading it the first time."""
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                compute = "int8" if self._device == "cpu" else "int8_float16"
                # The library uses 4 threads; one per physical core is faster on big processors.
                threads = max(4, (os.cpu_count() or 8) // 2)
                self._model = WhisperModel(
                    self._folder, device=self._device, compute_type=compute, cpu_threads=threads
                )
            return self._model

    def _run(self, wav: bytes, language: str) -> str:
        segments, _ = self.load().transcribe(
            io.BytesIO(wav),
            language=CODES.get(language),  # None: detect it
            beam_size=self.beam_size,
            vad_filter=True,
            condition_on_previous_text=False,
            hotwords=self.hotwords,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    async def transcribe(self, wav_base64: str, language: str) -> str:
        try:
            return await asyncio.to_thread(self._run, base64.b64decode(wav_base64), language)
        except Exception as error:  # the model libraries raise many types
            log.exception("Speech recognition failed")
            raise LLMError("Speech recognition failed. Check the server window.") from error
