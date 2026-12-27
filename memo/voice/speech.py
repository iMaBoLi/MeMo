"""Speech to text on this computer with faster-whisper."""

import asyncio
import base64
import io
import logging
import os
import sys
import threading
import time

from memo.ai.client import LLMError
from memo.voice.languages import CODES

log = logging.getLogger(__name__)

# Worker threads sleep between sentences instead of spinning on the processor.
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

PERSIAN_PROMPT = (
    "مرورگر کروم را باز کن. روی دکمهٔ ذخیره کلیک کن. تلگرام را ببند و صدا را کم کن. "
    "در گوگل جستجو کن. لطفاً فایل گزارش را برایم پیدا کن و بفرست."
)
# NVIDIA libraries the graphics card needs; without them the library can end the program.
CUDA_LIBRARIES = ("cublas64_12.dll", "cudnn_ops64_9.dll")
_ARABIC_LETTERS = str.maketrans("يكىة", "یکیه")


def tidy(text: str) -> str:
    """Persian text with the Persian forms of letters the model sometimes writes in Arabic."""
    if any(letter in text for letter in "پچژگی"):  # Persian, not Arabic
        return text.translate(_ARABIC_LETTERS)
    return text


def best_device() -> str:
    """The graphics card when everything it needs is there; otherwise the processor."""
    try:
        import ctypes

        import ctranslate2

        if not ctranslate2.get_cuda_device_count():
            return "cpu"
        if sys.platform == "win32":
            for library in CUDA_LIBRARIES:
                ctypes.WinDLL(library)
    except (ImportError, OSError, RuntimeError):
        return "cpu"
    return "cuda"


def normalize_volume(samples):
    """Bring a quiet recording up to a level the model hears well."""
    import numpy as np

    peak = float(np.max(np.abs(samples))) if len(samples) else 0.0
    if not 0.005 < peak < 0.7:  # silence stays silence; loud enough is left alone
        return samples
    return samples * min(0.8 / peak, 20.0)


class LocalTranscriber:
    """One faster-whisper model, given as a folder on this computer."""

    def __init__(self, model: str, device: str = "auto", hotwords: str | None = None) -> None:
        self._folder = model
        self._device = device
        self.hotwords = hotwords  # words to expect, such as the assistant's name
        self.beam_size = 1  # more is more accurate and slower
        self._model = None
        self._lock = threading.Lock()
        self.seconds = 0.0  # how long the last sentence took

    def load(self):
        """Return the model, loading it the first time."""
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                if self._device == "auto":
                    self._device = best_device()

                compute = "int8" if self._device == "cpu" else "int8_float16"
                # The library uses 4 threads; one per physical core is faster on big processors.
                cores = os.cpu_count() or 8
                threads = min(cores, max(4, cores // 2))
                try:
                    self._model = WhisperModel(
                        self._folder, device=self._device, compute_type=compute,
                        cpu_threads=threads,
                    )
                except (RuntimeError, ValueError):
                    if self._device == "cpu":
                        raise
                    log.warning("The GPU could not be used for speech", exc_info=True)
                    self._device = "cpu"
                    self._model = WhisperModel(
                        self._folder, device="cpu", compute_type="int8", cpu_threads=threads
                    )
            return self._model

    def _run(self, wav: bytes, language: str) -> str:
        from faster_whisper.audio import decode_audio

        started = time.monotonic()
        audio = normalize_volume(decode_audio(io.BytesIO(wav)))
        try:
            text = self._recognize(audio, language)
        except RuntimeError:
            if self._device == "cpu":
                raise
            # The card can load a model and still fail when it is used.
            log.warning("The GPU failed; speech moves to the processor", exc_info=True)
            with self._lock:
                self._device, self._model = "cpu", None
            text = self._recognize(audio, language)
        self.seconds = time.monotonic() - started
        return text

    def _recognize(self, audio, language: str) -> str:
        segments, _ = self.load().transcribe(
            audio,
            language=CODES.get(language),  # None: detect it
            beam_size=self.beam_size,
            vad_filter=True,
            # A short command needs no timestamps, and retrying six times is very slow.
            without_timestamps=True,
            temperature=[0.0, 0.4],
            condition_on_previous_text=False,
            hotwords=self.hotwords,
            # An example of everyday Persian helps with spelling and with names of programs.
            initial_prompt=PERSIAN_PROMPT if language == "Persian" else None,
        )
        return tidy(" ".join(segment.text.strip() for segment in segments).strip())

    async def transcribe(self, wav_base64: str, language: str) -> str:
        try:
            return await asyncio.to_thread(self._run, base64.b64decode(wav_base64), language)
        except Exception as error:  # the model libraries raise many types
            log.exception("Speech recognition failed")
            raise LLMError(
                "I could not turn the voice into text. Say it again, or pick another speech model."
            ) from error
