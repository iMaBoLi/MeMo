"""Open the MeMo window."""

import logging
import os
import sys
from pathlib import Path

from memo.config import data_folder

UI = Path(__file__).resolve().parent / "ui" / "index.html"


def is_admin() -> bool:
    if sys.platform == "win32":
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def alert(message: str) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "MeMo", 0x10)
    print(message)


def set_up_logging() -> None:
    folder = data_folder()
    folder.mkdir(parents=True, exist_ok=True)
    # A windowed .exe has no console; anything printed goes to the log.
    if sys.stdout is None or sys.stderr is None:
        sys.stdout = sys.stderr = (folder / "memo.log").open("a", encoding="utf-8", buffering=1)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")


def main() -> None:
    set_up_logging()
    if "--selftest" in sys.argv:
        from memo.selftest import run

        sys.exit(run(UI))
    if is_admin():
        alert("Do not run MeMo as administrator/root.")
        sys.exit(1)

    import webview

    from memo import preferences
    from memo.background import SingleInstance, add_tray, show
    from memo.controller import Controller

    instance = SingleInstance()
    if not instance.first:
        return  # the running MeMo has been asked to show itself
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

    def pick_paths(folder: bool) -> list[str]:
        kind = webview.FileDialog.FOLDER if folder else webview.FileDialog.OPEN
        return list(window.create_file_dialog(kind, allow_multiple=not folder) or [])

    controller.pick_paths = pick_paths
    controller.open()
    add_tray(window, controller, lambda: preferences.load()["CLOSE_TO_TRAY"] == "on", reveal)
    try:
        webview.start()
    finally:
        controller.close()
        instance.close()


if __name__ == "__main__":
    main()
