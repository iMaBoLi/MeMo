"""Build MeMo with PyInstaller. Used by the build scripts of every system.

The result is dist/MeMo/: the program, and next to it what it downloads and
creates. Building again replaces the program and keeps those folders.
"""

import os
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # the project folder
CPP_RUNTIME = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")
STAGE = HERE / "build" / "stage"
TARGET = HERE / "dist" / "MeMo"
PROGRAM = "MeMo.exe"  # on Linux too, where it is a Linux program with that name
# A folder rather than one file: a one-file program unpacks itself into the temp
# folder on every start, which is slower and leaves files elsewhere.
OPTIONS = [
    # No "--clean": PyInstaller's cache makes the next builds much faster.
    "--noconfirm",
    "--noupx",
    "--onedir",
    "--windowed",
    "--name=MeMo",
    f"--add-data=memo/ui{os.pathsep}memo/ui",
    # Only what is loaded by path: collecting everything also analyses parts never used.
    "--collect-data=faster_whisper",
    "--collect-binaries=ctranslate2",
    "--collect-binaries=onnxruntime",
]
# Parts that are never used, left out to make the program smaller.
UNUSED = (
    "tkinter", "unittest", "pydoc", "doctest",
    "PyQt6.Qt3DCore", "PyQt6.QtBluetooth", "PyQt6.QtCharts", "PyQt6.QtDataVisualization",
    "PyQt6.QtDesigner", "PyQt6.QtHelp", "PyQt6.QtMultimedia", "PyQt6.QtNfc", "PyQt6.QtSql",
    "PyQt6.QtTest",
)
# Qt's own translations that are kept; MeMo's window speaks English.
QT_LOCALES = ("en-US.pak",)


def cpp_runtime() -> list[Path]:
    """The Visual C++ DLLs to ship, so the user's Windows does not need them installed."""
    found = {}
    for file in metadata.files("msvc-runtime") or []:
        if file.name.lower().endswith(".dll"):
            found.setdefault(file.name.lower(), Path(file.locate()).resolve())
    if missing := [name for name in CPP_RUNTIME if name not in found]:
        raise SystemExit(f"The Visual C++ runtime is incomplete: {', '.join(missing)}")
    return list(found.values())


def options() -> list[str]:
    extra = []
    if sys.platform == "win32":
        extra = ["--collect-all=_sounddevice_data", "--hidden-import=pystray._win32"]
        extra.append(f"--icon={HERE / 'memo' / 'ui' / 'icon.ico'}")
        extra += [f"--add-binary={dll}{os.pathsep}." for dll in cpp_runtime()]
    library = "tinyasr.dll" if sys.platform == "win32" else "libtinyasr.so"
    extra += [f"--add-binary={HERE / 'memo' / 'voice' / 'bin' / library}{os.pathsep}memo/voice/bin"]
    extra += [f"--add-data=memo/voice/bin/LICENSE.tinyasr{os.pathsep}memo/voice/bin"]
    extra += [f"--exclude-module={name}" for name in UNUSED]
    return [*OPTIONS, *extra, f"--distpath={STAGE}", f"--paths={HERE}", "scripts/memo_app.py"]


def build() -> Path:
    shutil.rmtree(STAGE, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", *options()], cwd=HERE, check=True)
    folder = STAGE / "MeMo"
    if not (folder / PROGRAM).exists():  # only Windows adds the ".exe" by itself
        (folder / "MeMo").rename(folder / PROGRAM)
    prune(folder)
    return folder


def prune(folder: Path) -> None:
    """Delete the translations of Qt that nobody will see."""
    for path in folder.rglob("*"):
        parts = path.relative_to(folder).parts
        unused = path.suffix == ".qm" or (path.suffix == ".pak" and "qtwebengine_locales" in parts)
        if unused and path.name not in QT_LOCALES:
            path.unlink()


def install(folder: Path, target: Path = TARGET) -> None:
    """Move the program into place without touching models or settings."""
    target.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(target / "_internal", ignore_errors=True)
    shutil.move(folder / "_internal", target / "_internal")  # a rename, not a copy
    shutil.copy2(folder / PROGRAM, target / PROGRAM)
    (target / "MeMo").unlink(missing_ok=True)  # the Linux program of an earlier build


if __name__ == "__main__":
    install(build())
    print(f"Done: {TARGET / PROGRAM}")
