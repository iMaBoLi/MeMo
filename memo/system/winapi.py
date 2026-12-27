"""The few Windows window functions MeMo needs. Call them only on Windows."""

import ctypes
import os
import sys

if sys.platform == "win32":
    from ctypes import wintypes

    user = ctypes.WinDLL("user32", use_last_error=True)
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    _ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [_ENUM, wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.GetForegroundWindow.restype = wintypes.HWND
    user.SetForegroundWindow.argtypes = [wintypes.HWND]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.IsIconic.argtypes = [wintypes.HWND]
    user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
    user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    gdi.CreateRoundRectRgn.restype = wintypes.HRGN
    user.WindowFromPoint.argtypes = [wintypes.POINT]
    user.WindowFromPoint.restype = wintypes.HWND


def _process_of(hwnd: int) -> int:
    process = wintypes.DWORD()
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(process))
    return process.value


def find(title: str) -> int:
    """A window of this program with that title; 0 when there is none."""
    found = []

    def look(hwnd, _) -> bool:
        if _process_of(hwnd) == os.getpid():
            text = ctypes.create_unicode_buffer(64)
            user.GetWindowTextW(hwnd, text, 64)
            if text.value == title:
                found.append(hwnd)
                return False
        return True

    user.EnumWindows(_ENUM(look), 0)
    return found[0] if found else 0


def foreground() -> int:
    return user.GetForegroundWindow() or 0


def focus(hwnd: int) -> None:
    user.SetForegroundWindow(hwnd)


def owned(hwnd: int) -> bool:
    return bool(hwnd) and _process_of(hwnd) == os.getpid()


def own_at(x: int, y: int) -> bool:
    """Whether a window of this program is under a point of the screen."""
    return owned(user.WindowFromPoint(wintypes.POINT(x, y)) or 0)


def visible(hwnd: int) -> bool:
    return bool(user.IsWindowVisible(hwnd)) and not user.IsIconic(hwnd)


def dpi_aware() -> None:
    """Work in the screen's real pixels, on every monitor, whatever its scaling."""
    try:
        context = user.SetProcessDpiAwarenessContext
        context.argtypes = [ctypes.c_void_p]
        if context(ctypes.c_void_p(-4)):  # per monitor, version 2
            return
    except AttributeError:  # before Windows 10 1703
        pass
    user.SetProcessDPIAware()


def monitor_scale(x: int, y: int) -> float:
    """The scaling set in Windows for the monitor at a point: 1.5 is 150%."""
    try:
        find_monitor = user.MonitorFromPoint
        find_monitor.argtypes = [wintypes.POINT, wintypes.DWORD]
        find_monitor.restype = ctypes.c_void_p
        across, down = wintypes.UINT(), wintypes.UINT()
        ask = ctypes.windll.shcore.GetDpiForMonitor
        ask.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(wintypes.UINT),
                        ctypes.POINTER(wintypes.UINT)]
        if ask(find_monitor(wintypes.POINT(x, y), 2), 0, ctypes.byref(across), ctypes.byref(down)):
            return 1.0
        return across.value / 96
    except (AttributeError, OSError):
        return 1.0


def scale(hwnd: int) -> float:
    try:
        return (user.GetDpiForWindow(wintypes.HWND(hwnd)) or 96) / 96
    except AttributeError:  # before Windows 10 1607
        return 1.0


def tool_window(hwnd: int) -> None:
    """Keep a window off the taskbar and out of Alt+Tab."""
    style = user.GetWindowLongW(hwnd, -20)  # the extended style
    user.SetWindowLongW(hwnd, -20, (style | 0x80) & ~0x40000)


def place(hwnd: int, x: int, y: int, width: int, height: int) -> None:
    user.SetWindowPos(hwnd, None, x, y, width, height, 0x14)  # keep the order and focus
    _clip(hwnd)


def move(hwnd: int, x: int, y: int) -> None:
    user.SetWindowPos(hwnd, None, x, y, 0, 0, 0x15)  # position only


def on_top(hwnd: int) -> None:
    """Above every other window, without taking the keyboard."""
    user.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x13)


def _dwm_round(hwnd: int) -> bool:
    preference = ctypes.c_int(2)  # DWMWCP_ROUND; Windows 11 only
    return ctypes.windll.dwmapi.DwmSetWindowAttribute(
        wintypes.HWND(hwnd), 33, ctypes.byref(preference), ctypes.sizeof(preference)) == 0


def round_corners(hwnd: int) -> None:
    if not _dwm_round(hwnd):
        _clip(hwnd)


def _clip(hwnd: int) -> None:
    """Windows 10 has no rounded windows of its own: cut the corners off."""
    if _dwm_round(hwnd):
        return
    box = wintypes.RECT()
    user.GetWindowRect(hwnd, ctypes.byref(box))
    corner = round(16 * scale(hwnd))
    region = gdi.CreateRoundRectRgn(
        0, 0, box.right - box.left + 1, box.bottom - box.top + 1, corner, corner)
    user.SetWindowRgn(hwnd, region, True)
