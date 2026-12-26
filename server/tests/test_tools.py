import asyncio
import sys
from pathlib import Path

import pytest

from memo.tools import all_tools, apps, files, system
from memo.tools.base import Risk, ToolError
from memo.tools.process import run_process

TOOLS = all_tools()


def test_risk_levels(monkeypatch):
    monkeypatch.setattr(apps, "current_os", lambda: "linux")
    assert TOOLS["open_app"].risk_for({"name": "firefox"}) == Risk.LOW
    assert TOOLS["open_app"].risk_for({"name": "poweroff"}) == Risk.HIGH
    assert TOOLS["power"].risk_for({"action": "shutdown"}) == Risk.HIGH
    assert TOOLS["run_command"].risk_for({"argv": ["ls"]}) == Risk.HIGH


@pytest.mark.parametrize(
    "name,args",
    [
        ("set_volume", {"percent": 101}),
        ("set_volume", {"percent": True}),
        ("set_volume", {}),
        ("power", {"action": "explode"}),
        ("run_command", {"argv": [1]}),
        ("open_url", {"url": "https://a.example", "extra": 1}),
    ],
)
def test_invalid_arguments(name, args):
    with pytest.raises(ToolError):
        TOOLS[name].validate(args)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "example"])
def test_open_url_rejects_other_schemes(url):
    with pytest.raises(ToolError):
        asyncio.run(apps.open_url({"url": url}))


def test_open_app_rejects_paths():
    with pytest.raises(ToolError):
        asyncio.run(apps.open_app({"name": "/bin/rm"}))


def test_set_volume_linux(monkeypatch):
    calls = []

    async def fake(argv):
        calls.append(argv)
        return ""

    monkeypatch.setattr(system, "current_os", lambda: "linux")
    monkeypatch.setattr(system, "run_process", fake)
    asyncio.run(system.set_volume({"percent": 30}))
    assert calls == [["pactl", "set-sink-volume", "@DEFAULT_SINK@", "30%"]]


def test_search_skips_hidden(tmp_path: Path, monkeypatch):
    (tmp_path / "report.txt").write_text("")
    (tmp_path / ".secret").mkdir()
    (tmp_path / ".secret" / "report.key").write_text("")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = asyncio.run(files.search_files({"query": "report"}))
    assert result == str(tmp_path / "report.txt")


def test_process_timeout():
    with pytest.raises(ToolError, match="timed out"):
        asyncio.run(run_process([sys.executable, "-c", "import time; time.sleep(5)"], seconds=0.2))
