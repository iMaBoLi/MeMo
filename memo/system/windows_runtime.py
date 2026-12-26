"""The two Microsoft components a fresh Windows may lack, so the user installs nothing.

The Visual C++ runtime travels inside MeMo. The WebView2 runtime, which draws the
window, is part of Windows 11 and most Windows 10; MeMo installs it when it is missing.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from memo.ai.download import download

# What llama.cpp links to and does not ship.
CPP_RUNTIME = ("msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll")
WEBVIEW2_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"  # Microsoft's installer
_CLIENT = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def runtime_folders() -> list[Path]:
    """Where MeMo's own copy of the runtime is: in the built program, or in the venv."""
    bundled = getattr(sys, "_MEIPASS", None)
    found = [Path(bundled)] if bundled else []
    return [*found, Path(sys.prefix), Path(sys.base_prefix)]


def copy_cpp_runtime(target: Path, sources: list[Path] | None = None) -> None:
    """Put the runtime next to a program that is started on its own."""
    sources = runtime_folders() if sources is None else sources
    for name in CPP_RUNTIME:
        if (target / name).exists():
            continue
        for folder in sources:
            if (folder / name).is_file():
                shutil.copy2(folder / name, target / name)
                break


def has_webview2() -> bool:
    import winreg

    places = (
        (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\{_CLIENT}"),
        (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\{_CLIENT}"),
        (winreg.HKEY_CURRENT_USER, rf"Software\{_CLIENT}"),
    )
    for root, path in places:
        try:
            with winreg.OpenKey(root, path) as key:
                if winreg.QueryValueEx(key, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            continue
    return False


def install_webview2(folder: Path) -> None:
    """Download Microsoft's installer and run it quietly, for this user only."""
    installer = folder / "MicrosoftEdgeWebview2Setup.exe"
    download(WEBVIEW2_URL, installer, lambda count: None)
    try:
        subprocess.run([str(installer), "/silent", "/install"], check=True, timeout=600)
    finally:
        installer.unlink(missing_ok=True)
