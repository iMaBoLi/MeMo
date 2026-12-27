"""Run the command model on this computer with llama.cpp, with nothing to install.

MeMo downloads the llama.cpp server (checked against a pinned SHA-256) into its
data folder, starts it as its own child process, reachable only from this
computer, and stops it on exit.
"""

import atexit
import contextlib
import os
import platform
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import threading
import time
import zipfile
from pathlib import Path

import httpx

from memo.ai import hardware
from memo.ai.download import Progress, download
from memo.system.windows_runtime import copy_cpp_runtime

ASSISTANT_MODEL = "memo-assistant"
# The part that reads pictures is loaded at the start only if it was needed this recently.
VISION_KEPT_DAYS = 14
BUILD = "b13722"
RELEASES = f"https://github.com/ggml-org/llama.cpp/releases/download/{BUILD}"
# (system, processor, uses the GPU) -> (file, SHA-256)
PACKAGES = {
    ("win32", "x64", False): (
        f"llama-{BUILD}-bin-win-cpu-x64.zip",
        "e0b025142983502f30f3622ba1af6ec7a1488af29b695a440662b4df37d74677",
    ),
    ("win32", "x64", True): (
        f"llama-{BUILD}-bin-win-vulkan-x64.zip",
        "03eadf1a6bc1f74342bed0d1d02b91332917dd6b9ce863d899d167d8ce8aa264",
    ),
    ("win32", "arm64", False): (
        f"llama-{BUILD}-bin-win-cpu-arm64.zip",
        "4836a8c7dc638dd1b53d14e32a728d7259a9a1543bb1be2f82288c4247b632c1",
    ),
    ("darwin", "arm64", False): (
        f"llama-{BUILD}-bin-macos-arm64.tar.gz",
        "40ba871e5613e1df7121c0504a08c8e582508b2f368bdb7fa99dc828b25f01c7",
    ),
    ("linux", "x64", False): (
        f"llama-{BUILD}-bin-ubuntu-x64.tar.gz",
        "2ef0698769f3c2d37a9c07fabeb6bfef1303b4e31dcfb002bf17de97834dbcbd",
    ),
    ("linux", "x64", True): (
        f"llama-{BUILD}-bin-ubuntu-vulkan-x64.tar.gz",
        "40fa057faaa6157a8515db5b55be4a599ff7b947e8c476ea416565b275cdfe98",
    ),
    ("linux", "arm64", False): (
        f"llama-{BUILD}-bin-ubuntu-arm64.tar.gz",
        "5e43225964e96dfa9c4c51bb0978b7e9647479718b9dc8003581c23398120b92",
    ),
}


class EngineError(Exception):
    """A setup problem whose message is safe to show to the user."""


def use_gpu(setting: str) -> bool:
    """Follow "on" or "off"; otherwise use a graphics card when a capable one is present."""
    if setting.lower() in ("on", "off"):
        return setting.lower() == "on"
    return bool(hardware.detect().gpu)


def package(gpu: bool) -> tuple[str, str]:
    system = sys.platform
    machine = platform.machine().lower()
    machine = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(machine, machine)
    found = PACKAGES.get((system, machine, gpu)) or PACKAGES.get((system, machine, False))
    if not found:
        raise EngineError(
            f"The local model does not support this computer ({system} {machine}). "
            "Choose Gemini in Settings to use the online model."
        )
    return found


def _find_server(folder: Path) -> Path | None:
    name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    return next(folder.rglob(name), None)


def engine_folder(data_dir: Path, gpu: bool) -> Path:
    return data_dir / "engine" / package(gpu)[0].split(".")[0]


def installed(data_dir: Path, gpu: bool) -> Path | None:
    return _find_server(engine_folder(data_dir, gpu))


def ensure_engine(data_dir: Path, gpu: bool, progress: Progress) -> Path:
    """Return the llama.cpp server program, downloading it the first time."""
    if program := installed(data_dir, gpu):
        return program
    file, sha256 = package(gpu)
    folder = engine_folder(data_dir, gpu)
    archive = data_dir / "engine" / file
    download(f"{RELEASES}/{file}", archive, progress, sha256)
    partial = folder.with_name(folder.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    shutil.rmtree(folder, ignore_errors=True)
    if file.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(partial)
    else:
        with tarfile.open(archive) as bundle:
            bundle.extractall(partial, filter="data")
    archive.unlink()
    partial.rename(folder)
    if program := _find_server(folder):
        if sys.platform == "win32":
            copy_cpp_runtime(program.parent)
        return program
    raise EngineError("The AI engine package does not contain the server program.")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _program_of(pid: int) -> str:
    """The file a running process was started from; "" when it cannot be told."""
    try:
        if sys.platform == "linux":
            return os.readlink(f"/proc/{pid}/exe")
        if sys.platform == "win32":
            import ctypes

            kernel = ctypes.windll.kernel32
            handle = kernel.OpenProcess(0x1000, False, pid)  # limited information
            if not handle:
                return ""
            try:
                name, size = ctypes.create_unicode_buffer(32768), ctypes.c_ulong(32768)
                found = kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
                return name.value if found else ""
            finally:
                kernel.CloseHandle(handle)
    except OSError:
        pass
    return ""


def stop_left_over(pid_file: Path, program: Path) -> None:
    """End the server an earlier MeMo left running (it crashed or was killed)."""
    try:
        pid = int(pid_file.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return
    running = _program_of(pid)
    # The number may belong to another program by now: only our own file is stopped.
    if running and os.path.normcase(running) == os.path.normcase(str(program.resolve())):
        with contextlib.suppress(OSError):
            os.kill(pid, signal.SIGTERM)
    pid_file.unlink(missing_ok=True)


def _recent(marker: Path) -> bool:
    try:
        return time.time() - marker.stat().st_mtime < VISION_KEPT_DAYS * 86400
    except OSError:
        return False


class Engine:
    """The running llama.cpp server."""

    def __init__(
        self,
        program: Path,
        weights: Path,
        vision: Path | None,  # lets the model look at pictures
        log: Path,
        gpu: bool,
        sleep_after: int = 0,  # idle seconds before the model leaves memory; 0: never
        used: Path | None = None,  # touched when pictures are needed; None: always load vision
    ):
        self.stopped = False
        self._vision_used = used
        self._vision_lock = threading.Lock()
        wanted = vision and (used is None or _recent(used))
        self._vision = None if wanted else vision  # still to be loaded, when first needed
        port = _free_port()
        self.url = f"http://127.0.0.1:{port}"
        self.api_key = secrets.token_urlsafe(24)  # keeps other local programs out
        self.log = log
        if sys.platform == "win32":
            copy_cpp_runtime(program.parent)
        command = [str(program), "-m", str(weights)]
        if wanted:
            command += ["--mmproj", str(vision)]
        command += ["--host", "127.0.0.1", "--port", str(port), "--alias", ASSISTANT_MODEL]
        command += ["--ctx-size", "16384", "--parallel", "1", "--temp", "0.2", "--jinja"]
        command += ["--reasoning", "off"]  # thinking first would slow every command
        # The default keeps up to 8 GB of old prompts; a few are enough here.
        command += ["--cache-ram", "256", "--no-ui"]
        # Load sooner and hold less memory: no trial run, and a smaller key cache.
        command += ["--no-warmup", "--cache-type-k", "q8_0"]
        if sleep_after:
            command += ["--sleep-idle-seconds", str(sleep_after)]
        if not gpu and sys.platform != "darwin":
            command += ["--gpu-layers", "0"]
        self._command = command
        self._pid_file = log.with_name("engine.pid")
        log.parent.mkdir(parents=True, exist_ok=True)
        stop_left_over(self._pid_file, program)
        self.launch()
        atexit.register(self.stop)

    def launch(self) -> None:
        """Start the server, or start it again after it stopped by itself."""
        environment = {**os.environ, "LLAMA_API_KEY": self.api_key}
        with self.log.open("wb") as output:
            self.process = subprocess.Popen(
                self._command,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                env=environment,
                # Below normal: the model never makes the programs in use stutter.
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
            )
        self._pid_file.write_text(str(self.process.pid), encoding="ascii")

    def need_vision(self) -> None:
        """Called before a picture is sent: restart with the vision part if it is not loaded."""
        with self._vision_lock:
            if self._vision_used:
                with contextlib.suppress(OSError):
                    self._vision_used.parent.mkdir(parents=True, exist_ok=True)
                    self._vision_used.touch()
            if not self._vision or self.stopped:
                return
            self._command += ["--mmproj", str(self._vision)]
            self._vision = None
            self.stopped = True  # this stop is wanted: nothing else should start it again
            self._end()
            self.launch()
            self.stopped = False
            self.wait_until_ready()

    @property
    def died(self) -> bool:
        return not self.stopped and self.process.poll() is not None

    def wait_until_ready(self, timeout: float = 600) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise EngineError(
                    f"The model could not start (too little memory?). Details: {self.log}"
                )
            try:
                if httpx.get(f"{self.url}/health", timeout=2, trust_env=False).is_success:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(1)
        raise EngineError(f"The model took too long to load. Details: {self.log}")

    def stop(self) -> None:
        self.stopped = True
        self._pid_file.unlink(missing_ok=True)
        self._end()

    def _end(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
