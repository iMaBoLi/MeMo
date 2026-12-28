"""Speech to text with TinyASR, through its native library (memo/voice/bin)."""

import ctypes as C
import gzip
import json
import os
import platform
import sys
from pathlib import Path

from memo.voice.speech import LocalTranscriber

LIBRARY = Path(__file__).parent / "bin" / ("tinyasr.dll" if sys.platform == "win32" else "libtinyasr.so")


def _library() -> C.CDLL:
    if platform.machine().lower() not in ("amd64", "x86_64"):
        raise OSError("TinyASR is included for 64-bit Intel and AMD computers only")
    library = C.CDLL(str(LIBRARY))
    pointer, text, size, number = C.c_void_p, C.c_char_p, C.c_size_t, C.c_uint32
    for name, result, arguments in (
        ("load", pointer, (text, size, text, size, text, size)),
        ("free", None, (pointer,)),
        ("set_threads", None, (pointer, number)),
        ("file_new", pointer, (pointer, text, number, text, size)),
        ("file_set_context", None, (pointer, text, text, text, C.c_float)),
        ("file_push", None, (pointer, pointer, size)),
        ("file_finish", None, (pointer,)),
        ("file_next", text, (pointer,)),
        ("file_free", None, (pointer,)),
    ):
        function = getattr(library, f"tinyasr_{name}")
        function.restype, function.argtypes = result, arguments
    return library


class _Model:
    """One loaded language group, kept quantized in memory."""

    def __init__(self, folder: Path, pack: str) -> None:
        self.library = _library()
        asr = gzip.decompress((folder / "models" / f"{pack}.tzf.gz").read_bytes())
        vad = gzip.decompress((folder / "models" / "silero_vad.onnx.gz").read_bytes())
        error = C.create_string_buffer(512)
        self.handle = self.library.tinyasr_load(asr, len(asr), vad, len(vad), error, len(error))
        if not self.handle:
            raise ValueError(error.value.decode(errors="replace"))
        # The library's advice: the fast cores only; more than four hardly helps.
        self.library.tinyasr_set_threads(self.handle, min(4, max(1, (os.cpu_count() or 2) // 2)))

    def __del__(self) -> None:
        if getattr(self, "handle", None):
            self.library.tinyasr_free(self.handle)

    def recognize(self, audio, language: str, beam: int, context: str | None) -> str:
        library = self.library
        error = C.create_string_buffer(512)
        file = library.tinyasr_file_new(self.handle, language.encode(), beam, error, len(error))
        if not file:
            raise ValueError(error.value.decode(errors="replace"))
        try:
            if context:  # the assistant's name and the user's words
                library.tinyasr_file_set_context(file, context.encode(), None, None, 0.0)
            library.tinyasr_file_push(file, audio.ctypes.data, len(audio))
            library.tinyasr_file_finish(file)
            text = ""
            while (pieces := library.tinyasr_file_next(file)) is not None:
                for word in json.loads(pieces):
                    text += ("" if word.get("join") else " ") + word["text"]
            return " ".join(text.split())  # also drops paragraph breaks
        finally:
            library.tinyasr_file_free(file)


class TinyAsrTranscriber(LocalTranscriber):
    """One TinyASR model; it runs on the processor."""

    def __init__(self, folder: str, pack: str, language: str) -> None:
        super().__init__(folder, "cpu", language=language)
        self._pack = pack

    def load(self):
        with self._lock:
            if self._model is None:
                self._model = _Model(Path(self._folder), self._pack)
            return self._model

    def _recognize(self, audio) -> str:
        import numpy as np

        audio = np.ascontiguousarray(audio, dtype=np.float32)
        text = self.load().recognize(audio, self.language, self.beam_size, self.hotwords)
        return self._spelled(text)
