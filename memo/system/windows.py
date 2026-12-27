"""The open windows and monitors. Windows: the Win32 API; Linux (X11): wmctrl.

Closing a window only asks it to close, so a program can still ask to save.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def available() -> bool:
    return sys.platform == "win32" or bool(shutil.which("wmctrl"))


def parse_wmctrl(output: str) -> list[dict]:
    found = []
    for line in output.splitlines():
        parts = line.split(None, 9)
        if len(parts) < 9 or parts[1] == "-1":  # -1: panels and the desktop itself
            continue
        number, _, pid, x, y, width, height, kind, _host = parts[:9]
        found.append(
            {
                "id": number,
                "pid": int(pid),
                "x": int(x),
                "y": int(y),
                "width": int(width),
                "height": int(height),
                "program": kind.rsplit(".", 1)[-1],
                "title": parts[9] if len(parts) > 9 else "",
            }
        )
    return found


def _linux_path(pid: int) -> str:
    try:
        return os.readlink(f"/proc/{pid}/exe")
    except OSError:
        return ""


def _win32_windows() -> list[dict]:
    import ctypes
    from ctypes import wintypes

    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    found: list[dict] = []

    def visit(handle, _):
        length = user.GetWindowTextLengthW(handle)
        if not user.IsWindowVisible(handle) or not length or user.GetWindow(handle, 4):
            return True
        title = ctypes.create_unicode_buffer(length + 1)
        user.GetWindowTextW(handle, title, length + 1)
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(handle, ctypes.byref(pid))
        path = ""
        process = kernel.OpenProcess(0x1000, False, pid.value)
        if process:
            buffer, size = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
            if kernel.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
                path = buffer.value
            kernel.CloseHandle(process)
        box = wintypes.RECT()
        user.GetWindowRect(handle, ctypes.byref(box))
        if box.right - box.left > 50:
            found.append(
                {
                    "id": handle,
                    "pid": pid.value,
                    "x": box.left,
                    "y": box.top,
                    "width": box.right - box.left,
                    "height": box.bottom - box.top,
                    "program": Path(path).stem,
                    "path": path,
                    "title": title.value,
                }
            )
        return True

    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(visit)
    user.EnumWindows(callback, 0)
    return found


def listed() -> list[dict]:
    """The open windows of programs; empty where they cannot be listed."""
    if sys.platform == "win32":
        return _win32_windows()
    if not shutil.which("wmctrl"):
        return []
    try:
        output = subprocess.run(
            ["wmctrl", "-lpGx"], capture_output=True, text=True, timeout=5, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [{**one, "path": _linux_path(one["pid"])} for one in parse_wmctrl(output)]


def move(window_id, x: int, y: int, width: int, height: int) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.ShowWindow(window_id, 9)  # restore if minimized
        ctypes.windll.user32.SetWindowPos(window_id, 0, x, y, width, height, 0x0014)
        return
    subprocess.run(
        ["wmctrl", "-i", "-r", str(window_id), "-e", f"0,{x},{y},{width},{height}"],
        timeout=5,
        check=False,
    )


def monitors() -> list[dict[str, int]]:
    try:
        import mss

        with mss.mss() as screen:
            return [
                {key: one[key] for key in ("left", "top", "width", "height")}
                for one in screen.monitors[1:]
            ]
    except Exception:  # no display is not a reason to fail
        return []


def fit(window: dict, screens: list[dict[str, int]]) -> tuple[int, int, int, int]:
    """A saved position, brought back inside the screens there are now."""
    x, y, width, height = (window[key] for key in ("x", "y", "width", "height"))
    if not screens:
        return x, y, width, height
    inside = any(
        s["left"] <= x < s["left"] + s["width"] and s["top"] <= y < s["top"] + s["height"]
        for s in screens
    )
    first = screens[0]
    width, height = min(width, first["width"]), min(height, first["height"])
    if not inside:
        x, y = first["left"], first["top"]
    return x, y, width, height


def start(path: str) -> None:
    """Start a program from its own file, detached from MeMo."""
    if not Path(path).is_file():
        raise OSError(f"{path} is not there any more")
    subprocess.Popen(
        [path],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def open_path(path: str) -> None:
    """Open a document or folder with the program the system uses for it."""
    if not Path(path).exists():
        raise OSError(f"{path} is not there any more")
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
        return
    subprocess.Popen(
        ["open" if sys.platform == "darwin" else "xdg-open", path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def activate(window_id) -> None:
    """Bring a window to the front."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.ShowWindow(int(window_id), 9)  # restore
        ctypes.windll.user32.SetForegroundWindow(int(window_id))
    else:
        subprocess.run(["wmctrl", "-i", "-a", str(window_id)], capture_output=True, timeout=5)


def change(window_id, action: str) -> None:
    """Focus, minimize, maximize, restore or close one window."""
    if action == "focus":
        activate(window_id)
        return
    if sys.platform == "win32":
        import ctypes

        user = ctypes.windll.user32
        if action == "close":
            user.PostMessageW(int(window_id), 0x0010, 0, 0)  # WM_CLOSE
        else:
            user.ShowWindow(int(window_id), {"minimize": 6, "maximize": 3, "restore": 9}[action])
        return
    state = ["wmctrl", "-i", "-r", str(window_id), "-b"]
    maximized = "maximized_vert,maximized_horz"
    command = {
        "close": ["wmctrl", "-i", "-c", str(window_id)],
        "minimize": [*state, "add,hidden"],
        "maximize": [*state, f"add,{maximized}"],
        "restore": [*state, f"remove,{maximized}"],
    }[action]
    subprocess.run(command, capture_output=True, timeout=5, check=False)


def fullscreen_active() -> bool:
    """Whether the window in front covers a whole screen, as games and videos do."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            user = ctypes.windll.user32
            handle = user.GetForegroundWindow()
            name = ctypes.create_unicode_buffer(64)
            user.GetClassNameW(handle, name, 64)
            if not handle or name.value in ("Progman", "WorkerW"):  # the desktop itself
                return False
            box = wintypes.RECT()
            user.GetWindowRect(handle, ctypes.byref(box))
            return any(
                box.left <= s["left"] and box.top <= s["top"]
                and box.right >= s["left"] + s["width"] and box.bottom >= s["top"] + s["height"]
                for s in monitors()
            )
        if not shutil.which("xprop"):
            return False

        def ask(*args: str) -> str:
            return subprocess.run(
                ["xprop", *args], capture_output=True, text=True, timeout=2
            ).stdout

        front = ask("-root", "_NET_ACTIVE_WINDOW").rsplit(" ", 1)[-1].strip()
        if not front.startswith("0x") or int(front, 16) == 0:
            return False
        return "_NET_WM_STATE_FULLSCREEN" in ask("-id", front, "_NET_WM_STATE")
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
