import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from memo.api.app import create_app
from memo.api.auth import DeviceStore
from memo.core.audit import AuditLog
from memo.tools.base import Risk, Tool, obj

CALL = {
    "content": None,
    "tool_calls": [
        {"id": "1", "type": "function", "function": {"name": "act", "arguments": json.dumps({})}}
    ],
}


class FakeLLM:
    async def transcribe(self, data, language):
        return "" if data.endswith("quiet") else f"heard {language}"

    async def complete(self, messages, tools):
        return {"content": "done"} if messages[-1]["role"] == "tool" else CALL


@pytest.fixture
def setup(tmp_path):
    ran = []

    async def run(args):
        ran.append(args)
        return "ok"

    store = DeviceStore(tmp_path / "devices.json")
    tools = {"act": Tool("act", "test", obj(), Risk.HIGH, run)}
    app = create_app(store, FakeLLM(), tools, AuditLog(tmp_path / "log"))
    return TestClient(app, client=("192.168.1.20", 5000)), store, ran


def login(socket, token):
    socket.send_json({"type": "auth", "token": token})
    assert socket.receive_json() == {"type": "ready"}


def test_rejects_bad_token(setup):
    client, _, _ = setup
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "auth", "token": "nope"})
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
    assert closed.value.code == 4401


@pytest.mark.parametrize("approved,runs", [(True, 1), (False, 0)])
def test_confirmation(setup, approved, runs):
    client, store, ran = setup
    with client.websocket_connect("/ws") as socket:
        login(socket, store.pair("phone"))
        assert store.has_connected_phone()
        socket.send_json({"type": "command", "text": "do it"})
        request = socket.receive_json()
        assert request["type"] == "confirm" and request["risk"] == "high"
        socket.send_json({"type": "confirm_reply", "id": request["id"], "approved": approved})
        while (message := socket.receive_json())["type"] != "reply":
            pass
        assert message["text"] == "done"
    assert len(ran) == runs


def test_stop_cancels_pending_action(setup):
    client, store, ran = setup
    with client.websocket_connect("/ws") as socket:
        login(socket, store.pair("phone"))
        socket.send_json({"type": "command", "text": "do it"})
        assert socket.receive_json()["type"] == "confirm"
        socket.send_json({"type": "stop"})
        types = {socket.receive_json()["type"], socket.receive_json()["type"]}
    assert types == {"stopped", "confirm_closed"} and not ran


def test_revoke(setup):
    client, store, ran = setup
    with client.websocket_connect("/ws") as socket:
        login(socket, store.pair("phone"))
        assert store.revoke("phone")
        socket.send_json({"type": "command", "text": "do it"})
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
    assert not ran


def test_voice_command(setup):
    client, store, _ = setup
    with client.websocket_connect("/ws") as socket:
        login(socket, store.pair("phone"))
        socket.send_json({"type": "audio", "data": "UklGRquiet", "language": "fa-IR"})
        socket.send_json({"type": "audio", "data": "UklGRxx", "language": "fa-IR"})
        assert socket.receive_json() == {"type": "idle"}  # the silent recording
        assert socket.receive_json() == {"type": "transcript", "text": "heard Persian"}
        assert socket.receive_json()["type"] == "confirm"


def test_rejects_non_wav(setup):
    client, store, _ = setup
    with client.websocket_connect("/ws") as socket:
        login(socket, store.pair("phone"))
        socket.send_json({"type": "audio", "data": "AAAA"})
        assert socket.receive_json()["type"] == "error"


def test_rejects_clients_outside_home_network(setup):
    client, _, _ = setup
    outside = TestClient(client.app, client=("8.8.8.8", 5000))
    assert outside.get("/").status_code == 403
    with pytest.raises(WebSocketDisconnect):
        with outside.websocket_connect("/ws"):
            pass


def test_quick_action_needs_no_ai(tmp_path):
    ran = []

    async def run(args):
        ran.append(args)
        return "Screen locked."

    store = DeviceStore(tmp_path / "devices.json")
    tools = {"lock_screen": Tool("lock_screen", "t", obj(), Risk.LOW, run)}
    app = create_app(store, None, tools, AuditLog(tmp_path / "log"))
    client = TestClient(app, client=("127.0.0.1", 1))
    with client.websocket_connect("/ws") as socket:
        login(socket, store.pair("phone"))
        socket.send_json({"type": "quick", "name": "lock"})
        assert socket.receive_json() == {"type": "done", "text": "Screen locked."}
        socket.send_json({"type": "quick", "name": "power"})
        assert socket.receive_json()["type"] == "error"
    assert ran == [{}]
