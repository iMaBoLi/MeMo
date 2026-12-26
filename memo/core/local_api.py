"""Lets other programs on this computer send MeMo a command.

Off unless the user turns it on. It listens on this computer only, wants a secret
token, refuses requests made by web pages, and accepts a limited number per minute.
A command goes the same way as a typed one, so permissions and confirmations apply,
and nothing here can approve them.
"""

import hmac
import json
import os
import secrets
import sys
import threading
import time
from collections import deque
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8737
PER_MINUTE = 30
MAX_BODY = 8192


def read_token(path: Path, new: bool = False) -> str:
    """The saved token, made first if there is none or a new one was asked for."""
    if not new:
        try:
            if token := path.read_text(encoding="ascii").strip():
                return token
        except (OSError, UnicodeDecodeError):
            pass
    token = secrets.token_urlsafe(32)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="ascii") as file:
        file.write(token)
    return token


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this would let a second program take the same port.
    allow_reuse_address = sys.platform != "win32"


class LocalApi:
    def __init__(
        self,
        token: Callable[[], str],
        command: Callable[[str], bool],
        status: Callable[[], str],
        port: int = PORT,
    ) -> None:
        """command returns False when MeMo cannot take one yet."""
        self._token, self._command, self._status = token, command, status
        self._recent: deque[float] = deque()
        self._lock = threading.Lock()
        api = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 10

            def do_GET(self) -> None:
                api._handle(self, "GET")

            def do_POST(self) -> None:
                api._handle(self, "POST")

            def log_message(self, format: str, *args: object) -> None:
                pass  # commands are private, and a windowed app has no console

        self._server = _Server(("127.0.0.1", port), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def _allowed_now(self) -> bool:
        with self._lock:
            now = time.monotonic()
            while self._recent and now - self._recent[0] > 60:
                self._recent.popleft()
            if len(self._recent) >= PER_MINUTE:
                return False
            self._recent.append(now)
            return True

    def _handle(self, request: BaseHTTPRequestHandler, method: str) -> None:
        try:
            status, answer = self._answer(request, method)
            body = json.dumps(answer).encode()
            request.send_response(status)
            request.send_header("Content-Type", "application/json")
            request.send_header("Content-Length", str(len(body)))
            request.end_headers()
            request.wfile.write(body)
        except OSError:
            pass  # the caller went away

    def _answer(self, request: BaseHTTPRequestHandler, method: str) -> tuple[int, dict]:
        length = request.headers.get("Content-Length", "0")
        if not length.isdecimal() or int(length) > MAX_BODY:
            return 413, {"error": "The request is too large."}
        body = request.rfile.read(int(length))
        hosts = (f"127.0.0.1:{self.port}", f"localhost:{self.port}")
        # Browsers send Origin; another Host means a web page is using a name that points here.
        if request.headers.get("Origin") or request.headers.get("Host") not in hosts:
            return 403, {"error": "Requests from web pages are not accepted."}
        if not self._allowed_now():
            return 429, {"error": "Too many requests. Wait a minute."}
        given = request.headers.get("Authorization", "").encode("utf-8", "replace")
        if not hmac.compare_digest(given, f"Bearer {self._token()}".encode()):
            return 401, {"error": "The token is missing or wrong."}
        if method == "GET" and request.path == "/status":
            return 200, {"status": self._status()}
        if method != "POST" or request.path != "/command":
            return 404, {"error": "There is GET /status and POST /command."}
        try:
            text = json.loads(body)["text"].strip()
        except (ValueError, KeyError, TypeError, AttributeError):
            text = ""
        if not text:
            return 400, {"error": 'Send JSON like {"text": "open the calculator"}.'}
        if not self._command(text):
            return 409, {"error": "MeMo is not ready yet."}
        return 202, {"accepted": True}
