"""Open the MeMo window."""

import logging
import os
import subprocess
import sys
from pathlib import Path

from memo.ai.download import DownloadError
from memo.core.audit import keep_small
from memo.settings.config import data_folder, migrate

UI = Path(__file__).resolve().parent / "ui" / "index.html"


def is_admin() -> bool:
    if sys.platform == "win32":
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def window_icon(ui: Path) -> str:
    """The icon of the window. Windows accepts only an .ico file and crashes on any other."""
    return str(ui.with_name("icon.ico" if sys.platform == "win32" else "icon.png"))


def alert(message: str, icon: int = 0x10) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "MeMo", icon)
    print(message)


def notify(message: str) -> None:
    alert(message, 0x40)  # the information icon


def prepare_window() -> bool:
    """On Windows, get the component that draws the window if it is not there."""
    if sys.platform != "win32":
        return True
    from memo.system import windows_runtime

    if windows_runtime.has_webview2():
        return True
    notify(
        "MeMo needs Microsoft Edge WebView2 to show its window. "
        "Press OK to download and install it; MeMo then opens by itself."
    )
    try:
        windows_runtime.install_webview2(data_folder() / "data")
    except (DownloadError, OSError, subprocess.SubprocessError):
        logging.exception("Could not install WebView2")
    return windows_runtime.has_webview2()


def set_up_logging() -> None:
    folder = data_folder() / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    # A windowed .exe has no console; anything printed goes to the log.
    if sys.stdout is None or sys.stderr is None:
        sys.stdout = sys.stderr = (folder / "memo.log").open("a", encoding="utf-8", buffering=1)
    keep_small(folder / "memo.log", 2_000_000)
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if getattr(sys.stderr, "name", "") != str(folder / "memo.log"):  # not already going there
        handlers.append(logging.FileHandler(folder / "memo.log", encoding="utf-8"))
    logging.basicConfig(level=logging.WARNING, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    try:
        set_up_logging()
    except OSError:
        alert("MeMo keeps its files next to itself. Move it to a folder you can write to.")
        sys.exit(1)
    if "--selftest" in sys.argv:
        from memo.selftest import run

        sys.exit(run(UI))
    if is_admin():
        alert("Do not run MeMo as administrator/root.")
        sys.exit(1)

    import webview

    from memo.controller import Controller
    from memo.settings import migration, preferences, settings_file
    from memo.system.background import SingleInstance, add_tray, show
    from memo.system.overlays import Overlays

    instance = SingleInstance()
    if not instance.first:
        return  # the running MeMo has been asked to show itself
    if not prepare_window():
        alert("Could not install WebView2. Check your internet connection and start MeMo again.")
        instance.close()
        sys.exit(1)
    if "MEMO_DATA_DIR" not in os.environ:
        try:
            migrate(Path.home() / ".memo", data_folder())
        except OSError:
            logging.warning("Could not move the files of the earlier MeMo", exc_info=True)
    try:
        migration.run(data_folder())
    except OSError:
        logging.warning("Could not update the files of an earlier version", exc_info=True)
    try:
        settings_file.complete()
    except OSError:
        logging.warning("Could not write the settings file", exc_info=True)
    controller = Controller()
    hidden = "--background" in sys.argv and sys.platform == "win32"
    window = webview.create_window(
        "MeMo",
        str(UI),
        js_api=controller,
        width=1080,
        height=740,
        min_size=(420, 560),
        hidden=hidden,
        text_select=True,  # without it nothing in the window can be selected or copied
    )

    def reveal() -> None:
        controller.visible = True
        show(window)

    def minimized() -> None:
        controller.visible = False

    def restored() -> None:
        controller.visible = True

    controller.visible = not hidden
    window.events.minimized += minimized
    window.events.restored += restored
    instance.on_show = controller.on_attention = reveal
    controller.on_control = window.minimize

    def pick_paths(folder: bool) -> list[str]:
        kind = webview.FileDialog.FOLDER if folder else webview.FileDialog.OPEN
        return list(window.create_file_dialog(kind, allow_multiple=not folder) or [])

    def pick_save(name: str) -> str:
        chosen = window.create_file_dialog(webview.FileDialog.SAVE, save_filename=name)
        if not chosen:
            return ""
        return chosen if isinstance(chosen, str) else chosen[0]

    overlays = Overlays(controller, webview)

    def closing() -> bool:
        # With something on the desktop, closing the window only hides it (Windows has
        # the tray for this). "Open MeMo" on the floating assistant brings it back.
        if sys.platform == "win32" or not overlays.active():
            return True
        if preferences.load()["CLOSE_TO_TRAY"] != "on":
            return True
        window.hide()
        controller.visible = False
        return False

    window.events.closing += closing
    window.events.closed += overlays.close

    controller.pick_paths = pick_paths
    controller.pick_save = pick_save
    controller.open()
    add_tray(window, controller, lambda: preferences.load()["CLOSE_TO_TRAY"] == "on", reveal)
    try:
        # The window keeps its own files (cache, recent commands) here too.
        storage = str(data_folder() / "data" / "webview")
        # Linux ships with the Qt window; asking for it skips a failing try of GTK.
        gui = "qt" if sys.platform == "linux" else None
        webview.start(overlays.start, gui=gui, private_mode=False, storage_path=storage,
                      icon=window_icon(UI))
    finally:
        overlays.close()
        controller.close()
        instance.close()


if __name__ == "__main__":
    main()
