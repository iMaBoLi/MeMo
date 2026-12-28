"""Speech to text on this computer with faster-whisper."""

import asyncio
import base64
import io
import logging
import os
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor

from memo.ai.client import LLMError

log = logging.getLogger(__name__)

# Worker threads sleep between sentences instead of spinning on the processor.
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

# NVIDIA libraries the graphics card needs; without them the library can end the program.
CUDA_LIBRARIES = ("cublas64_12.dll", "cudnn_ops64_9.dll")
_PERSIAN_LETTERS = str.maketrans("يك", "یک")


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

    def __init__(
        self, model: str, device: str = "auto", hotwords: str | None = None, language: str = "en"
    ) -> None:
        self.language = language
        self._folder = model
        self._device = device
        self.hotwords = hotwords  # words to expect, such as the assistant's name
        self.beam_size = 1  # more is more accurate and slower
        # One sentence at a time; a draft started early waits here for its final sentence.
        self._pool = ThreadPoolExecutor(1, thread_name_prefix="speech")
        self._ahead: tuple[str, Future] | None = None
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
                self._first_run(self._model)
            return self._model

    def _first_run(self, model) -> None:
        """The first decoding is the slowest: spend it on silence, not on the user."""
        try:
            import numpy as np

            segments, _ = model.transcribe(
                np.zeros(16000, dtype="float32"), language=self.language, beam_size=1,
                without_timestamps=True, temperature=0.0,
            )
            list(segments)
        except Exception:  # a real sentence will report what is wrong
            log.debug("Could not warm up speech recognition", exc_info=True)

    def warm_up(self) -> None:
        """Load the model in the background."""
        self._pool.submit(self.load)

    def prefetch(self, wav_base64: str) -> None:
        """Start on a sentence that seems to have ended, before the pause is over."""
        if self._ahead:
            self._ahead[1].cancel()  # an older draft that has not started
        self._ahead = (wav_base64, self._pool.submit(self._run, base64.b64decode(wav_base64)))

    def _run(self, wav: bytes) -> str:
        from faster_whisper.audio import decode_audio

        started = time.monotonic()
        audio = normalize_volume(decode_audio(io.BytesIO(wav)))
        try:
            text = self._recognize(audio)
        except RuntimeError:
            if self._device == "cpu":
                raise
            # The card can load a model and still fail when it is used.
            log.warning("The GPU failed; speech moves to the processor", exc_info=True)
            with self._lock:
                self._device, self._model = "cpu", None
            text = self._recognize(audio)
        self.seconds = time.monotonic() - started
        return text

    def _recognize(self, audio) -> str:
        segments, _ = self.load().transcribe(
            audio,
            language=self.language,
            beam_size=self.beam_size,
            vad_filter=True,
            # A short command needs no timestamps, and retrying six times is very slow.
            without_timestamps=True,
            temperature=[0.0, 0.4] if self.beam_size > 1 else [0.0, 0.6],
            condition_on_previous_text=False,
            hotwords=self.hotwords,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        return self._spelled(text)

    def _spelled(self, text: str) -> str:
        # Persian models sometimes write the Arabic forms of two letters.
        return text.translate(_PERSIAN_LETTERS) if self.language == "fa" else text

    async def transcribe(self, wav_base64: str) -> str:
        try:
            ahead = self._ahead
            if ahead and ahead[0] == wav_base64 and not ahead[1].cancelled():
                work, self._ahead = ahead[1], None  # already started, maybe already done
            else:
                work = self._pool.submit(self._run, base64.b64decode(wav_base64))
            return await asyncio.wrap_future(work)
        except Exception as error:  # the model libraries raise many types
            log.exception("Speech recognition failed")
            raise LLMError(
                "I could not turn the voice into text. Say it again, or pick another speech model."
            ) from error
