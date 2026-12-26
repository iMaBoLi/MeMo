"""Run the command model on this computer with llama.cpp, with nothing to install.

The first run downloads the llama.cpp server (a few tens of MB, checked against a
pinned SHA-256) and the model into MeMo's data folder. MeMo starts the server as
its own child process, reachable only from this computer, and stops it on exit.
"""

import atexit
import hashlib
import os
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import tarfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import httpx

ASSISTANT_MODEL = "memo-assistant"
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


@dataclass(frozen=True)
class Model:
    repo: str
    revision: str
    weights: str
    vision: str = "mmproj-F16.gguf"  # lets the model read screenshots


MODELS = {
    "qwen3.5-4b": Model(
        "unsloth/Qwen3.5-4B-GGUF",
        "e87f176479d0855a907a41277aca2f8ee7a09523",
        "Qwen3.5-4B-Q4_K_M.gguf",
    ),
    "qwen3.5-2b": Model(
        "unsloth/Qwen3.5-2B-GGUF",
        "f6d5376be1edb4d416d56da11e5397a961aca8ae",
        "Qwen3.5-2B-Q4_K_M.gguf",
    ),
}


class EngineError(Exception):
    """A setup problem whose message is safe to show to the user."""


def find_model(name: str) -> Model:
    key = name.lower().replace(":", "-")
    if key not in MODELS:
        raise EngineError(f"Unknown LOCAL_MODEL {name!r}. Choose one of: {', '.join(MODELS)}.")
    return MODELS[key]


def use_gpu(setting: str) -> bool:
    """Follow "on" or "off"; otherwise use the GPU only when an NVIDIA one is present."""
    if setting.lower() in ("on", "off"):
        return setting.lower() == "on"
    return shutil.which("nvidia-smi") is not None


def package(gpu: bool) -> tuple[str, str]:
    system = sys.platform
    machine = platform.machine().lower()
    machine = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(machine, machine)
    found = PACKAGES.get((system, machine, gpu)) or PACKAGES.get((system, machine, False))
    if not found:
        raise EngineError(
            f"The local model does not support this computer ({system} {machine}). "
            "Set MEMO_AI=gemini in .env to use the online model."
        )
    return found


def _download(url: str, target: Path, sha256: str) -> None:
    digest = hashlib.sha256()
    with httpx.stream("GET", url, follow_redirects=True, timeout=60) as response:
        response.raise_for_status()
        total, done = int(response.headers.get("content-length", 0)), 0
        with target.open("wb") as file:
            for chunk in response.iter_bytes(1 << 20):
                file.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {done * 100 // total}%", end="", flush=True)
    print()
    if digest.hexdigest() != sha256:
        raise EngineError("The downloaded engine is damaged. Start MeMo again.")


def _find_server(folder: Path) -> Path | None:
    name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    return next(folder.rglob(name), None)


def ensure_engine(data_dir: Path, gpu: bool) -> Path:
    """Return the llama.cpp server program, downloading it the first time."""
    file, sha256 = package(gpu)
    folder = data_dir / "engine" / file.split(".")[0]
    if program := _find_server(folder):
        return program
    print("Downloading the AI engine (only the first time).")
    partial = folder.with_name(folder.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    shutil.rmtree(folder, ignore_errors=True)
    partial.mkdir(parents=True)
    archive = partial / file
    try:
        _download(f"{RELEASES}/{file}", archive, sha256)
    except httpx.HTTPError as error:
        raise EngineError(
            "Could not download the AI engine. Check your internet or VPN."
        ) from error
    if file.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(partial)
    else:
        with tarfile.open(archive) as bundle:
            bundle.extractall(partial, filter="data")
    archive.unlink()
    partial.rename(folder)
    if program := _find_server(folder):
        return program
    raise EngineError("The AI engine package does not contain the server program.")


def ensure_model(data_dir: Path, name: str) -> tuple[Path, Path]:
    """Return the model files, downloading them the first time (resumable)."""
    from huggingface_hub import hf_hub_download

    model = find_model(name)
    folder = data_dir / "models" / model.repo.split("/")[1]
    paths = []
    for file in (model.weights, model.vision):
        target = folder / file
        if not target.is_file():
            print(f"Downloading {file} (only the first time).")
            try:
                hf_hub_download(model.repo, file, revision=model.revision, local_dir=folder)
            except Exception as error:  # the library raises many types
                raise EngineError(
                    "Could not download the model. Check your internet or VPN."
                ) from error
        paths.append(target)
    return paths[0], paths[1]


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Engine:
    """The running llama.cpp server."""

    def __init__(self, program: Path, weights: Path, vision: Path, log: Path, gpu: bool):
        port = _free_port()
        self.url = f"http://127.0.0.1:{port}"
        self.api_key = secrets.token_urlsafe(24)  # keeps other local programs out
        self.log = log
        command = [str(program), "-m", str(weights), "--mmproj", str(vision)]
        command += ["--host", "127.0.0.1", "--port", str(port), "--alias", ASSISTANT_MODEL]
        command += ["--ctx-size", "8192", "--parallel", "1", "--temp", "0.2", "--jinja"]
        command += ["--reasoning", "off"]  # thinking first would slow every command
        if not gpu and sys.platform != "darwin":
            command += ["--gpu-layers", "0"]
        environment = {**os.environ, "LLAMA_API_KEY": self.api_key}
        with log.open("wb") as output:
            self.process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                env=environment,
            )
        atexit.register(self.stop)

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
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()


def prepare(data_dir: Path, model: str, gpu_setting: str) -> tuple[Path, Path, Path]:
    """Download anything missing: the engine and the model files."""
    program = ensure_engine(data_dir, use_gpu(gpu_setting))
    return (program, *ensure_model(data_dir, model))


def start(data_dir: Path, model: str, gpu_setting: str) -> Engine:
    files = prepare(data_dir, model, gpu_setting)
    engine = Engine(*files, data_dir / "engine.log", use_gpu(gpu_setting))
    print("  Loading the command model...")
    engine.wait_until_ready()
    return engine
