"""Show the window in a browser, backed by the real controller. For developing the UI.

    uv run python scripts/preview.py [--ready]

Listens on 127.0.0.1:8765 only. Data goes to a temporary folder unless MEMO_DATA_DIR
is set. --ready shows the Home page without loading any model.
"""

import json
import os
import sys
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("MEMO_DATA_DIR", tempfile.mkdtemp(prefix="memo-preview-"))

from memo.controller import Controller  # noqa: E402

PORT = int(os.environ.get("MEMO_PREVIEW_PORT", "8765"))
# What pywebview would inject: every public method as an async function.
BRIDGE = """<script>
window.pywebview = {api: new Proxy({}, {get: (_, name) => name === "then" ? undefined :
  async (...args) => (await (await fetch("/api/" + name,
    {method: "POST", headers: {"Content-Type": "application/json"},
     body: JSON.stringify(args)})).json()).result})};
addEventListener("load", () => dispatchEvent(new Event("pywebviewready")));
</script>"""
controller = Controller()
ORIGINS = (f"127.0.0.1:{PORT}", f"localhost:{PORT}")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE / "memo" / "ui"), **kwargs)

    def log_message(self, *_):
        pass

    def reply(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] in ("/", "/index.html"):
            page = (HERE / "memo" / "ui" / "index.html").read_text(encoding="utf-8")
            page = page.replace("</body>", f"{BRIDGE}\n</body>")
            return self.reply(page.encode(), "text/html; charset=utf-8")
        super().do_GET()

    def do_POST(self):
        name = self.path.removeprefix("/api/")
        method = None if name.startswith("_") else getattr(controller, name, None)
        if name == "window_view":  # what a desktop window draws: overlay.html#orb and so on
            method = controller._hub.features["desktop"].window_view
        # Only this page may call: another site cannot send JSON without permission.
        if (
            self.headers.get("Host") not in ORIGINS
            or self.headers.get("Content-Type") != "application/json"
            or not callable(method)
        ):
            return self.send_error(403)
        args = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.reply(json.dumps({"result": method(*args)}).encode(), "application/json")


if __name__ == "__main__":
    if "--ready" in sys.argv:
        controller._phase = "ready"
    print(f"MeMo preview: http://127.0.0.1:{PORT}  (data in {os.environ['MEMO_DATA_DIR']})")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
