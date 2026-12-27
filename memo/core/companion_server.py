"""The phone's way in: a small HTTPS page on the local network.

Off unless the user turns it on. A phone is paired once with a short code shown on the
computer and then keeps its own token, which the computer can revoke. Only addresses
of a private network are answered. Nothing here can approve a risky action: those
questions are answered on the computer.
"""

import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import ssl
import sys
import threading
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8738
MAX_BODY = 16384
PER_MINUTE = 120  # requests of one address
CODE_SECONDS = 300
CODE_TRIES = 5


def lan_address() -> str:
    """This computer's address on the local network. Nothing is sent to find it."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def certificate(folder: Path, address: str) -> tuple[Path, Path, str]:
    """The computer's own certificate and its fingerprint, made once per address."""
    # Loaded only when the companion is used, so MeMo starts no slower without it.
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    cert_path, key_path = folder / "companion.crt", folder / "companion.key"
    try:
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        usable = (key_path.is_file()
                  and ipaddress.ip_address(address) in names.get_values_for_type(x509.IPAddress)
                  and cert.not_valid_after_utc > datetime.now(UTC))
    except (OSError, ValueError, x509.ExtensionNotFound):
        usable = False
    if not usable:
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MeMo")])
        now = datetime.now(UTC)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(days=1))
                .not_valid_after(now + timedelta(days=825))
                .add_extension(x509.SubjectAlternativeName(
                    [x509.IPAddress(ipaddress.ip_address(address))]), critical=False)
                .sign(key, hashes.SHA256()))
        folder.mkdir(parents=True, exist_ok=True)
        key_path.unlink(missing_ok=True)
        handle = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "wb") as out:
            out.write(key.private_bytes(serialization.Encoding.PEM,
                                        serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()))
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    digest = cert.fingerprint(hashes.SHA256()).hex().upper()
    return cert_path, key_path, ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


class Pairing:
    """One code at a time: used once, short-lived, and dropped after a few wrong tries."""

    def __init__(self) -> None:
        self._code, self._until, self._tries = "", 0.0, 0
        self._lock = threading.Lock()

    def new(self) -> str:
        with self._lock:
            self._code = f"{secrets.randbelow(10**8):08d}"
            self._until, self._tries = time.monotonic() + CODE_SECONDS, 0
            return self._code

    def current(self) -> str:
        with self._lock:
            return self._code if time.monotonic() < self._until else ""

    def take(self, code: str) -> bool:
        with self._lock:
            if not self._code or time.monotonic() >= self._until:
                return False
            if hmac.compare_digest(code.encode("utf-8", "replace"), self._code.encode()):
                self._code = ""
                return True
            self._tries += 1
            if self._tries >= CODE_TRIES:
                self._code = ""
            return False


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"

    def handle_error(self, request, client_address) -> None:
        pass  # a phone that leaves, or refuses the certificate, is not an error


class CompanionServer:
    def __init__(self, folder: Path, app, host: str = "0.0.0.0", port: int = PORT) -> None:
        """app has pair(code, name), device(token) and request(device, method, path, data)."""
        self._app = app
        self._recent: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self.address = lan_address()
        cert, key, self.fingerprint = certificate(folder, self.address)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
        server = self

        class Handler(BaseHTTPRequestHandler):
            timeout = 15

            def do_GET(self) -> None:
                server._handle(self, "GET")

            def do_POST(self) -> None:
                server._handle(self, "POST")

            def log_message(self, format: str, *args: object) -> None:
                pass  # commands are private

        self._server = _Server((host, port), Handler)
        # The handshake happens in the request's own thread, so a slow phone blocks no one.
        self._server.socket = context.wrap_socket(
            self._server.socket, server_side=True, do_handshake_on_connect=False)
        self.port = self._server.server_address[1]
        self.url = f"https://{self.address}:{self.port}/"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def _allowed_now(self, address: str) -> bool:
        with self._lock:
            now = time.monotonic()
            recent = self._recent.setdefault(address, deque())
            while recent and now - recent[0] > 60:
                recent.popleft()
            if len(recent) >= PER_MINUTE:
                return False
            recent.append(now)
            return True

    def _handle(self, request: BaseHTTPRequestHandler, method: str) -> None:
        try:
            if method == "GET" and request.path == "/":
                status, body, kind = 200, PAGE.encode(), "text/html; charset=utf-8"
            else:
                status, answer = self._answer(request, method)
                body, kind = json.dumps(answer).encode(), "application/json"
            request.send_response(status)
            request.send_header("Content-Type", kind)
            request.send_header("Content-Length", str(len(body)))
            request.send_header("Cache-Control", "no-store")
            request.send_header("X-Content-Type-Options", "nosniff")
            request.send_header("X-Frame-Options", "DENY")
            request.send_header("Referrer-Policy", "no-referrer")
            request.end_headers()
            request.wfile.write(body)
        except OSError:
            pass  # the phone went away

    def _answer(self, request: BaseHTTPRequestHandler, method: str) -> tuple[int, dict]:
        address = request.client_address[0]
        if not ipaddress.ip_address(address).is_private:
            return 403, {"error": "Only the local network is answered."}
        if not self._allowed_now(address):
            return 429, {"error": "Too many requests. Wait a minute."}
        length = request.headers.get("Content-Length", "0")
        if not length.isdecimal() or int(length) > MAX_BODY:
            return 413, {"error": "The request is too large."}
        raw = request.rfile.read(int(length))
        origin = request.headers.get("Origin")
        if origin and origin != f"https://{request.headers.get('Host')}":
            return 403, {"error": "Requests from other web pages are not accepted."}
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return 400, {"error": "The request is not understood."}
        if method == "POST" and request.path == "/pair":
            token = self._app.pair(str(data.get("code", "")), str(data.get("name", "")))
            if token:
                return 200, {"token": token}
            return 401, {"error": "The code is wrong or has expired."}
        given = request.headers.get("Authorization", "").removeprefix("Bearer ")
        device = self._app.device(given) if given else ""
        if not device:
            return 401, {"error": "This phone is not paired."}
        return self._app.request(device, method, request.path, data)


# The phone's page. Everything it shows is set as text, never as HTML.
PAGE = """<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MeMo</title><style>
body{font-family:system-ui,sans-serif;background:#0f1117;color:#e8eaf0;margin:0;padding:16px;
max-width:560px;margin-inline:auto}h1{font-size:1.3rem}h2{font-size:1rem;color:#9aa3b8}
.card{background:#181c26;border:1px solid #2a3040;border-radius:14px;padding:14px;margin:12px 0}
input,textarea{width:100%;box-sizing:border-box;background:#0f1117;color:inherit;font:inherit;
border:1px solid #2a3040;border-radius:10px;padding:10px;margin:4px 0}
button{background:#6c8cff;color:#fff;border:0;border-radius:10px;padding:10px 16px;font:inherit}
p{white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0}#note{color:#ffd27d}
</style></head><body><h1>MeMo</h1><p id="note"></p>
<div class="card" id="pair" hidden><h2>اتصال به کامپیوتر</h2>
<input id="code" inputmode="numeric" placeholder="کد ۸ رقمی روی کامپیوتر">
<input id="name" placeholder="نام این گوشی"><button id="join">اتصال</button></div>
<div id="main" hidden>
<div class="card"><h2>فرمان</h2><textarea id="command" rows="2" dir="auto"></textarea>
<button id="run">اجرا روی کامپیوتر</button></div>
<div class="card"><h2>ارسال متن یا لینک</h2><textarea id="text" rows="2" dir="auto"></textarea>
<button id="send">ارسال</button></div>
<div class="card"><h2>در حال اجرا</h2><div id="running"></div></div>
<div class="card"><h2>کارهای تمام‌شده</h2><div id="done"></div></div>
<div class="card"><h2>فهرست کارها</h2><div id="tasks"></div></div>
<button id="leave">قطع اتصال این گوشی</button></div>
<script>
const $ = id => document.getElementById(id);
let token = localStorage.getItem("memo") || "", last = null;
function show(){ $("pair").hidden = !!token; $("main").hidden = !token; }
async function call(path, data){
  const response = await fetch(path, {method: data ? "POST" : "GET",
    headers: {Authorization: "Bearer " + token}, body: data ? JSON.stringify(data) : null});
  const answer = await response.json();
  if (response.status === 401 && path !== "/pair"){
    token = ""; localStorage.removeItem("memo"); show(); }
  if (!response.ok) throw new Error(answer.error);
  return answer;
}
function fill(id, lines, empty){
  $(id).replaceChildren(...(lines.length ? lines : [empty]).map(line => {
    const p = document.createElement("p"); p.dir = "auto"; p.textContent = line; return p; }));
}
function say(text){ $("note").textContent = text; }
function act(button, work){ $(button).onclick = () => work().catch(e => say(e.message)); }
act("join", async () => {
  token = (await call("/pair", {code: $("code").value.trim(), name: $("name").value})).token;
  localStorage.setItem("memo", token); say(""); show();
  if (window.Notification) Notification.requestPermission(); });
act("run", async () => { await call("/command", {text: $("command").value});
  $("command").value = ""; say("فرمان فرستاده شد."); });
act("send", async () => { await call("/send", {text: $("text").value});
  $("text").value = ""; say("در کلیپ‌بورد کامپیوتر گذاشته شد."); });
act("leave", async () => { await call("/disconnect", {});
  token = ""; localStorage.removeItem("memo"); show(); });
async function refresh(){
  if (!token || document.hidden) return;
  const now = await call("/status");
  fill("running", now.running, "کاری در حال اجرا نیست.");
  fill("done", now.done.map(one =>
    (one.ok ? "✅ " : "❌ ") + one.command + "\\n" + one.reply), "—");
  fill("tasks", now.tasks, "—");
  const newest = now.done.length ? now.done[0].number : 0;
  if (last !== null && newest > last){
    say("تمام شد: " + now.done[0].command);
    if (navigator.vibrate) navigator.vibrate(200);
    try { new Notification("MeMo", {body: now.done[0].command}); } catch (e) {}
  }
  last = newest;
}
show(); setInterval(() => refresh().catch(e => say(e.message)), 3000);
</script></body></html>"""
