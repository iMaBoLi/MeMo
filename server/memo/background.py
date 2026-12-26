"""Keep MeMo running after its window is closed, and only once.

On Windows, closing the window hides it next to the clock (the system tray);
MeMo keeps listening there until Quit is chosen.
"""

import logging
import socket
import sys
import threading
from collections.abc import Callable

log = logging.getLogger(__name__)

PORT = 47653  # on this computer only; marks that MeMo is running
SHOW = b"show"


class SingleInstance:
    """Starting MeMo again shows the running one instead of listening twice."""

    def __init__(self, port: int = PORT) -> None:
        self.on_show: Callable[[], None] = lambda: None
        self._server = socket.socket()
        if sys.platform != "win32":  # on Windows this option would let two bind
            self._server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self._server.bind(("127.0.0.1", port))
            self._server.listen()
        except OSError:
            self._server.close()
            self.first = False
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=2) as other:
                    other.sendall(SHOW)
            except OSError:
                log.warning("Port %s is taken but MeMo does not answer", port)
            return
        self.first = True
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self._server.accept()
            except OSError:
                return  # closed
            with connection:
                connection.settimeout(2)
                try:
                    if connection.recv(len(SHOW)) == SHOW:
                        self.on_show()
                except Exception:
                    log.warning("Could not show the window", exc_info=True)

    def close(self) -> None:
        self._server.close()


def show(window) -> None:
    window.show()
    window.restore()


def add_tray(
    window, controller, close_to_tray: Callable[[], bool], reveal: Callable[[], None]
) -> None:
    """Close to the tray. Only Windows; elsewhere closing the window quits."""
    if sys.platform != "win32":
        return
    import pystray
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    draw.ellipse((2, 2, 62, 62), fill=(124, 108, 255))
    draw.ellipse((20, 20, 44, 44), fill=(255, 255, 255))
    quitting = threading.Event()

    def quit_app() -> None:
        quitting.set()
        icon.stop()
        window.destroy()

    icon = pystray.Icon(
        "MeMo",
        image,
        "MeMo",
        pystray.Menu(
            pystray.MenuItem("Open MeMo", lambda: reveal(), default=True),
            pystray.MenuItem(
                "Microphone",
                lambda: controller.listen(not controller.listening),
                checked=lambda _: controller.listening,
            ),
            pystray.MenuItem("Quit", quit_app),
        ),
    )

    def closing() -> bool:
        if quitting.is_set() or not close_to_tray():
            return True
        window.hide()
        controller.visible = False
        return False  # cancel closing

    window.events.closing += closing
    window.events.closed += icon.stop
    icon.run_detached()
