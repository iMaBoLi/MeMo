"""Speech to text on this computer with faster-whisper."""

import asyncio
import base64
import io
import logging
import os
import threading

from memo.llm.client import LLMError

log = logging.getLogger(__name__)

# Worker threads sleep between sentences instead of spinning on the processor.
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")


class LocalTranscriber:
    """Persian uses a model fine-tuned for it; other languages use a small general one."""

    """Both models are given as folders on this computer."""

    def __init__(
        self, persian_model: str, other_model: str, device: str = "cpu", hotwords: str | None = None
    ) -> None:
        self._names = {"Persian": persian_model}
        self._other = other_model
        self._device = device
        self.hotwords = hotwords  # words to expect, such as the assistant's name
        self._models: dict = {}
        self._lock = threading.Lock()

    def load(self, language: str = "Persian"):
        """Return the model for a language, loading it the first time."""
        name = self._names.get(language, self._other)
        with self._lock:
            if name not in self._models:
                from faster_whisper import WhisperModel

                compute = "int8" if self._device == "cpu" else "int8_float16"
                # The library uses 4 threads; one per physical core is faster on big processors.
                threads = max(4, (os.cpu_count() or 8) // 2)
                self._models[name] = WhisperModel(
                    name, device=self._device, compute_type=compute, cpu_threads=threads
                )
            return self._models[name]

    def _run(self, wav: bytes, language: str) -> str:
        segments, _ = self.load(language).transcribe(
            io.BytesIO(wav),
            language="fa" if language == "Persian" else "en",
            beam_size=1,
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
