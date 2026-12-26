"""Read and write the text clipboard, and on Linux the selected text."""

import shutil
import subprocess
import sys

MAX_TEXT = 100_000


class ClipboardError(Exception):
    pass


def _linux(write: bool, selection: bool) -> list[str]:
    which = "primary" if selection else "clipboard"
    if shutil.which("wl-copy"):
        program = ["wl-copy"] if write else ["wl-paste", "--no-newline"]
        return [*program, "--primary"] if selection else program
    if shutil.which("xclip"):
        return ["xclip", "-selection", which, "-i" if write else "-o"]
    if shutil.which("xsel"):
        return ["xsel", f"--{which}", "--input" if write else "--output"]
    raise ClipboardError("Install xclip to use the clipboard.")


def _run(argv: list[str], text: str | None = None) -> str:
    try:
        done = subprocess.run(
            argv,
            input=None if text is None else text.encode(),
            # A clipboard owner stays running, so its output must not be piped.
            stdout=subprocess.PIPE if text is None else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ClipboardError("The clipboard is not available.") from error
    return (done.stdout or b"").decode("utf-8", "replace")[:MAX_TEXT]


def read(selection: bool = False) -> str:
    """"" when there is no text. selection: what is highlighted (Linux only)."""
    if sys.platform == "win32":
        script = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"
        return _run(["powershell", "-NoProfile", "-Command", script]).rstrip("\r\n")
    if sys.platform == "darwin":
        return _run(["pbpaste"])
    return _run(_linux(False, selection))


def write(text: str) -> None:
    if sys.platform == "win32":
        script = (
            "[Console]::InputEncoding=[Text.Encoding]::UTF8; "
            "Set-Clipboard -Value ([Console]::In.ReadToEnd())"
        )
        _run(["powershell", "-NoProfile", "-Command", script], text)
    else:
        _run(["pbcopy"] if sys.platform == "darwin" else _linux(True, False), text)
