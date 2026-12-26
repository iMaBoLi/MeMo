"""Start MeMo, hidden in the tray, when the user signs in to Windows."""

import sys
from pathlib import Path

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "MeMo"
AVAILABLE = sys.platform == "win32"


def command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    windowless = Path(sys.executable).with_name("pythonw.exe")
    return f'"{windowless}" -m memo --background'


def set_enabled(on: bool) -> None:
    if not AVAILABLE:
        return
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
            return
        try:
            winreg.DeleteValue(key, NAME)
        except FileNotFoundError:
            pass
