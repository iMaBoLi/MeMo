import asyncio
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from memo.controller import Controller
from memo.features import browser, websearch
from memo.features.base import FeatureError
from memo.tools.base import Risk, Tool, obj

PAGE = b"""<title>Shop</title><p id=out>nothing yet</p>
<input placeholder="Your name"><input type=password placeholder=Secret>
<button onclick="out.textContent='hello '+document.querySelector('input').value">Greet</button>
<button>Buy now</button>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, *args):
        pass


def chromium() -> str:
    found = sorted(Path.home().glob(".cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
    return browser.find_browser() or (str(found[-1]) if found else "")


@pytest.mark.skipif(not chromium(), reason="no browser installed")
def test_the_browser_agent_reads_fills_and_clicks(monkeypatch):
    monkeypatch.setenv("MEMO_BROWSER", chromium())
    monkeypatch.setenv("MEMO_BROWSER_HEADLESS", "1")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    feature = Controller()._hub.features["browser"]
    try:
        assert "nothing yet" in feature.open(f"http://127.0.0.1:{server.server_port}/")
        labels = [one["label"] for one in feature.seen["elements"]]
        name, greet = labels.index("Your name") + 1, labels.index("Greet") + 1
        feature.fill(name, "مریم")
        assert "hello مریم" in feature.click(greet)
        with pytest.raises(FeatureError):
            feature.fill(labels.index("Secret") + 1, "x")
        assert feature._click_risk({"number": labels.index("Buy now") + 1}) == Risk.HIGH
    finally:
        feature.close()
        server.shutdown()


def test_only_web_addresses_are_opened():
    assert browser.web_address("example.com") == "https://example.com"
    for bad in ("file:///etc/passwd", "javascript://x", "chrome://settings"):
        with pytest.raises(FeatureError):
            browser.web_address(bad)


def test_search_results_and_answers_carry_sources(monkeypatch):
    page = ('<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fa.example%2Fx">'
            'A title</a><a class="result__snippet">A snippet</a>')
    assert websearch.parse_results(page) == [
        {"url": "https://a.example/x", "title": "A title", "snippet": "A snippet"}]
    assert websearch.page_text("<script>x()</script><p>Hello</p>") == "Hello"
    monkeypatch.setattr(websearch, "search", lambda q: websearch.parse_results(page))
    monkeypatch.setattr(websearch, "read_page", lambda url: "body text")
    app = Controller()
    monkeypatch.setattr(app._hub, "ask", lambda system, text: "It is so [1].")
    assert app.feature("websearch", "ask", {"query": "why"})["ok"]
    drawn = str(app.feature_page("websearch"))
    assert "It is so [1]." in drawn and "https://a.example/x" in drawn


def test_agents_share_results_and_only_get_harmless_tools():
    offered, asked = [], []

    async def complete(messages, tools):
        offered.append([t["function"]["name"] for t in tools])
        asked.append(messages[1]["content"])
        return {"content": f"result {len(asked)}"}

    async def nothing(args):
        return ""

    tools = {
        "read_file": Tool("read_file", "", obj(), Risk.LOW, nothing),
        "list_folder": Tool("list_folder", "", obj(), Risk.MEDIUM, nothing),
        "write_file": Tool("write_file", "", obj(), Risk.LOW, nothing),
    }
    team = Controller()._hub.features["agents"]
    report = asyncio.run(team.work(
        ["files: look", "then", "writer: write it up"], SimpleNamespace(complete=complete), tools))
    assert offered == [["read_file"], []]
    assert "result 1" in asked[1] and "writer (done): result 2" in report
    with pytest.raises(FeatureError):
        asyncio.run(team.work(["nobody: x"], SimpleNamespace(complete=complete), tools))


def test_projects_track_progress_and_late_work():
    app = Controller()
    projects = app._hub.features["projects"]
    app.feature("projects", "create", {"name": "Site"})
    app.feature("projects", "step", {"project": "Site", "title": "Design", "due": "2000-01-01"})
    app.feature("projects", "step", {"project": "Site", "title": "Build"})
    assert projects.late() == [("Site", "Design")]
    app.feature("projects", "finish", {"project": "Site", "number": 0})
    assert projects.progress(projects._data().load()[0]) == 50 and projects.late() == []
