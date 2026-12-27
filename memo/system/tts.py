"""Speech from text with the voices of the system: SAPI on Windows, eSpeak or Piper on Linux."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NO_VOICE = "No system voice was found. On Linux, install espeak-ng."


def _espeak() -> str:
    return shutil.which("espeak-ng") or shutil.which("espeak") or ""


def available() -> bool:
    return sys.platform == "win32" or bool(_espeak())


def voices() -> list[str]:
    try:
        if sys.platform == "win32":
            script = ("Add-Type -AssemblyName System.Speech;(New-Object System.Speech."
                      "Synthesis.SpeechSynthesizer).GetInstalledVoices()|%{$_.VoiceInfo.Name}")
            return _powershell(script).split("\n")
        if program := _espeak():
            out = subprocess.run([program, "--voices"], capture_output=True, text=True,
                                 timeout=10).stdout
            return [line.split()[1] for line in out.splitlines()[1:] if len(line.split()) > 3]
    except (OSError, subprocess.SubprocessError):
        pass
    return []


def _powershell(script: str, text: str = "", env: dict | None = None) -> str:
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], input=text,
        capture_output=True, text=True, encoding="utf-8", timeout=120,
        env={**os.environ, **(env or {})},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return done.stdout.strip().replace("\r", "")


def command(path: Path, voice: str = "", speed: int = 0, persian: bool = False):
    """(argv, environment) that writes the speech for standard input to a WAV file.

    speed runs from -5 to 5. Text is never part of the command.
    """
    speed = max(-5, min(5, int(speed)))
    if sys.platform == "win32":
        script = (
            "[Console]::InputEncoding=[Text.Encoding]::UTF8;"
            "Add-Type -AssemblyName System.Speech;"
            "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            "if($env:MEMO_VOICE){$s.SelectVoice($env:MEMO_VOICE)};"
            "$s.Rate=[int]$env:MEMO_RATE;$s.SetOutputToWaveFile($env:MEMO_WAV);"
            "$s.Speak([Console]::In.ReadToEnd());$s.Dispose()")
        env = {"MEMO_VOICE": voice, "MEMO_RATE": str(speed * 2), "MEMO_WAV": str(path)}
        return ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env
    program = _espeak()
    if not program:
        raise OSError(NO_VOICE)
    argv = [program, "-s", str(170 + speed * 20), "-w", str(path), "--stdin"]
    if voice or persian:
        argv[1:1] = ["-v", voice or "fa"]
    return argv, {}


def to_wav(text: str, path: Path, voice: str = "", speed: int = 0) -> Path:
    persian = any("\u0600" <= c <= "\u06ff" for c in text)
    argv, env = command(path, voice, speed, persian)
    done = subprocess.run(argv, input=text[:5000], capture_output=True, text=True,
                          encoding="utf-8", timeout=180, env={**os.environ, **env},
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if done.returncode or not path.is_file():
        raise OSError(done.stderr.strip()[:200] or NO_VOICE)
    return path


class Speaker:
    """Plays one utterance at a time; stop() silences it at once."""

    def __init__(self) -> None:
        self.playing = False
        self._stop = False

    def say(self, text: str, voice: str = "", speed: int = 0, cancelled=None) -> None:
        self._stop = False  # a stop() while the speech is being made still counts
        import wave

        import numpy as np
        import sounddevice

        with tempfile.TemporaryDirectory() as folder:
            path = to_wav(text, Path(folder) / "say.wav", voice, speed)
            with wave.open(str(path), "rb") as file:
                rate, channels = file.getframerate(), file.getnchannels()
                data = np.frombuffer(file.readframes(file.getnframes()), dtype=np.int16)
        if cancelled and cancelled():
            return
        self.playing = True
        try:
            with sounddevice.OutputStream(samplerate=rate, channels=channels,
                                          dtype="int16") as stream:
                for start in range(0, len(data), rate // 10 * channels):
                    if self._stop:
                        break
                    stream.write(data[start:start + rate // 10 * channels].reshape(-1, channels))
        finally:
            self.playing = False

    def stop(self) -> None:
        self._stop = True
