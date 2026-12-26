import asyncio
from pathlib import Path

import pytest

from memo.tools import desktop, files, screen
from memo.tools.base import Risk, ToolError
from memo.tools.memory import Memory


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    return tmp_path


@pytest.mark.parametrize(
    "path", ["/etc/passwd", "../x", ".ssh/id_rsa", "docs/.env", "appdata/x", "Library/x"]
)
def test_forbidden_paths(home, path):
    with pytest.raises(ToolError):
        files.resolve(path)


def test_own_folder_is_forbidden(home, monkeypatch):
    (home / "MeMo").mkdir()
    monkeypatch.setattr(files, "protected_paths", lambda: [home / "MeMo"])
    with pytest.raises(ToolError):
        files.resolve("MeMo/server/memo/__main__.py")


def test_write_read_list(home):
    asyncio.run(files.write_file({"path": "note.txt", "content": "سلام"}))
    assert asyncio.run(files.read_file({"path": "note.txt"})) == "سلام"
    assert asyncio.run(files.list_folder({"path": "."})) == "note.txt"
    with pytest.raises(ToolError, match="exists"):
        asyncio.run(files.write_file({"path": "note.txt", "content": "x"}))
    assert files.write_risk({"overwrite": True}) == Risk.HIGH


def test_trash_refuses_home(home, monkeypatch):
    removed = []
    monkeypatch.setattr(files, "send2trash", removed.append)
    with pytest.raises(ToolError):
        asyncio.run(files.trash_file({"path": "."}))
    (home / "a").write_text("")
    asyncio.run(files.trash_file({"path": "a"}))
    assert removed == [(home / "a").resolve()]


def test_keys(monkeypatch):
    calls = []

    async def fake(argv):
        calls.append(argv)

    monkeypatch.setattr(desktop, "current_os", lambda: "linux")
    monkeypatch.setattr(desktop, "run_process", fake)
    asyncio.run(desktop.press_keys({"keys": ["Ctrl", "enter"]}))
    assert calls == [["xdotool", "key", "ctrl+Return"]]
    with pytest.raises(ToolError):
        desktop.parse_keys(["--window"])


def test_see_screen_sends_image(monkeypatch):
    seen = []

    class FakeLLM:
        async def complete(self, messages, tools):
            seen.extend(messages)
            return {"content": "a desktop"}

    monkeypatch.setattr(screen, "capture_png", lambda: b"png")
    tool = screen.screen_tool(FakeLLM())
    assert asyncio.run(tool.run({"question": "what?"})) == "a desktop"
    assert seen[0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_memory(tmp_path):
    memory = Memory(tmp_path / "memory.json")
    remember, forget = memory.tools()
    asyncio.run(remember.run({"fact": "my editor  is\nvim"}))
    assert memory.facts() == ["my editor is vim"]
    asyncio.run(forget.run({"number": 1}))
    assert memory.facts() == []
