import json
import os
import urllib.error
import urllib.request

import pytest

from memo.controller import Controller
from memo.core import local_api


@pytest.fixture
def server():
    received = []
    ready = [True]

    def command(text):
        if ready[0]:
            received.append(text)
        return ready[0]

    api = local_api.LocalApi(lambda: "secret", command, lambda: "ready", port=0)
    api.received, api.ready = received, ready
    yield api
    api.close()


def call(api, path, body=None, token="secret", **headers):
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        f"http://127.0.0.1:{api.port}{path}", data=body, headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def test_a_command_with_the_token_is_accepted(server):
    body = json.dumps({"text": "ماشین حساب را باز کن"}).encode()
    assert call(server, "/command", body) == (202, {"accepted": True})
    assert server.received == ["ماشین حساب را باز کن"]
    assert call(server, "/status") == (200, {"status": "ready"})
    server.ready[0] = False
    assert call(server, "/command", body)[0] == 409


def test_strangers_and_web_pages_are_refused(server):
    body = b'{"text": "mute"}'
    assert call(server, "/command", body, token="")[0] == 401
    assert call(server, "/command", body, token="wrong")[0] == 401
    assert call(server, "/command", body, Origin="https://example.com")[0] == 403
    assert call(server, "/command", body, Host="evil.example")[0] == 403
    assert call(server, "/command", b"not json")[0] == 400
    assert call(server, "/command", b'{"text": 5}')[0] == 400
    try:
        assert call(server, "/command", b"x" * 9000)[0] == 413
    except (ConnectionError, urllib.error.URLError):
        assert os.name == "nt"  # Windows drops the connection, as the body is never read
    assert call(server, "/other")[0] == 404
    assert server.received == []


def test_only_so_many_requests_a_minute(server):
    codes = [call(server, "/status")[0] for _ in range(local_api.PER_MINUTE + 1)]
    assert codes[-2:] == [200, 429]


def test_the_token_is_kept_private_and_can_be_renewed(tmp_path):
    path = tmp_path / "config" / "api_token"
    token = local_api.read_token(path)
    assert len(token) > 30 and local_api.read_token(path) == token
    assert local_api.read_token(path, new=True) != token
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600


def test_it_is_off_until_the_user_turns_it_on(monkeypatch):
    monkeypatch.setattr("memo.controller.PORT", 0)
    real = local_api.LocalApi
    monkeypatch.setattr("memo.controller.LocalApi", lambda *a: real(*a, port=0))
    app = Controller()
    assert app.local_api()["running"] is False
    app.set_preference("LOCAL_API", "on")
    try:
        info = app.local_api()
        assert info["running"] and info["token"]
        app.new_api_token()
        assert app.local_api()["token"] != info["token"]
    finally:
        app.set_preference("LOCAL_API", "off")
    assert app.local_api()["running"] is False


def test_commands_reach_the_assistant_only_when_ready():
    from types import SimpleNamespace

    heard = []
    app = Controller()
    assert app._api_command("mute") is False
    app._phase, app._assistant = "ready", SimpleNamespace(command=heard.append)
    assert app._api_command("mute") is True
    assert heard == ["mute"]
