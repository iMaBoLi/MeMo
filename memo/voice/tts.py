"""Speak Persian replies with Piper. The program and the voice are downloaded on request."""

import logging
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import wave
import zipfile
from pathlib import Path

from memo.ai.download import DownloadError, download
from memo.ai.models import HUB

log = logging.getLogger(__name__)

RELEASE = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2"
PROGRAMS = {  # name, bytes
    "win32": ("piper_windows_amd64.zip", 22_477_236),
    "linux": ("piper_linux_x86_64.tar.gz", 26_460_462),
}
VOICE_REPO = "rhasspy/piper-voices"
VOICE_REVISION = "6992629d6fdfcf57cbf19cae34e747a532a390f6"
VOICE_FOLDER = "fa/fa_IR/amir/medium"
VOICE = "fa_IR-amir-medium.onnx"
VOICE_FILES = ((VOICE, 63_221_984), (VOICE + ".json", 6067))
MAX_TEXT = 600
_PERSIAN = re.compile("[\u0600-\u06ff]")
_speaking = threading.Lock()


def _program(data_dir: Path) -> Path:
    name = "piper.exe" if sys.platform == "win32" else "piper"
    return data_dir / "engine" / "piper" / name


def _voice_folder(data_dir: Path) -> Path:
    return data_dir / "models" / "piper-voice"


def installed(data_dir: Path) -> bool:
    folder = _voice_folder(data_dir)
    return _program(data_dir).is_file() and all((folder / n).is_file() for n, _ in VOICE_FILES)


def install(data_dir: Path, progress=lambda count: None) -> None:
    """Download what is missing. Raises DownloadError."""
    if not _program(data_dir).is_file():
        name, _ = PROGRAMS["win32" if sys.platform == "win32" else "linux"]
        archive = data_dir / "engine" / name
        download(f"{RELEASE}/{name}", archive, progress)
        try:
            if name.endswith(".zip"):
                with zipfile.ZipFile(archive) as packed:
                    packed.extractall(archive.parent)
            else:
                with tarfile.open(archive) as packed:
                    packed.extractall(archive.parent, filter="data")
        except (OSError, zipfile.BadZipFile, tarfile.TarError) as error:
            shutil.rmtree(_program(data_dir).parent, ignore_errors=True)
            raise DownloadError("The voice program could not be unpacked. Try again.") from error
        finally:
            archive.unlink(missing_ok=True)
    folder = _voice_folder(data_dir)
    for name, _ in VOICE_FILES:
        if not (folder / name).is_file():
            url = f"{HUB}/{VOICE_REPO}/resolve/{VOICE_REVISION}/{VOICE_FOLDER}/{name}"
            download(url, folder / name, progress)


def say(data_dir: Path, text: str) -> None:
    """Speak Persian text and return when done; other languages are left unread."""
    text = " ".join(text.split())[:MAX_TEXT]
    if not _PERSIAN.search(text) or not installed(data_dir):
        return
    import numpy as np
    import sounddevice

    with _speaking, tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary) / "speech.wav"
        subprocess.run(
            [str(_program(data_dir)), "--model", str(_voice_folder(data_dir) / VOICE),
             "--output_file", str(target)],
            input=text.encode("utf-8"), capture_output=True, check=True, timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        with wave.open(str(target), "rb") as file:
            rate = file.getframerate()
            samples = np.frombuffer(file.readframes(file.getnframes()), dtype="<i2")
        sounddevice.play(samples, rate)
        sounddevice.wait()


def stop() -> None:
    try:
        import sounddevice

        sounddevice.stop()
    except Exception:  # nothing can be playing without a sound system
        log.debug("Could not stop speaking", exc_info=True)
