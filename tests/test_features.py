import json
from types import SimpleNamespace

import pytest
from test_ui import TABLE

from memo.controller import Controller
from memo.features import clipboard as clipboard_feature
from memo.features.base import Store
from memo.system import clipboard, tts


@pytest.fixture
def app(monkeypatch, tmp_path):
    held = {"clipboard": "", "selection": ""}
    monkeypatch.setattr(
        clipboard, "read", lambda selection=False: held["selection" if selection else "clipboard"]
    )
    monkeypatch.setattr(clipboard, "write", lambda text: held.update(clipboard=text))
    found = Controller()
    found.held = held
    return found


def words(value, key=""):
    """Every fixed text of a page: what the window has to translate."""
    if isinstance(value, dict):
        for name, one in value.items():
            if name in ("label", "submit", "text", "empty", "confirm", "badge") and one:
                yield one
            elif name == "options":
                yield from (label for value_, label in one if value_ == label or "-" not in label)
            elif name not in ("items", "args", "value"):
                yield from words(one, name)
            elif name == "items":
                for item in one:
                    yield from words(item["buttons"])
                    if item["badge"]:
                        yield item["badge"]
    elif isinstance(value, (list, tuple)):
        for one in value:
            yield from words(one, key)


def test_every_page_draws_and_has_persian(app, monkeypatch):
    monkeypatch.setattr(tts, "voices", lambda: [])  # the names of this computer's voices
    missing = []
    for info in app.features():
        missing += [info[key] for key in ("title", "summary", "group") if info[key] not in TABLE]
        page = app.feature_page(info["id"])
        json.dumps(page)
        missing += [text for text in words(page) if text not in TABLE]
    assert missing == []


def test_unknown_actions_are_refused(app):
    assert app.feature("clipboard", "nothing")["ok"] is False
    assert app.feature("nothing", "clear")["ok"] is False
    assert app.feature_page("nothing") == []


def test_a_damaged_file_is_set_aside(tmp_path):
    path = tmp_path / "x.json"
    path.write_text("{oops")
    assert Store(path, []).load() == []
    assert (tmp_path / "x.bad").read_text() == "{oops"


def test_clipboard_history_is_opt_in_and_skips_secrets(app):
    feature = app._hub.features["clipboard"]
    app.held["clipboard"] = "سلام دنیا"
    feature.tick()
    assert feature._data().load()["entries"] == []
    app.feature("clipboard", "keep", {"on": True})
    for text in ("سلام دنیا", "P@ssw0rd-2024!", "token=abcdef123456", "https://a.example/x1"):
        app.held["clipboard"] = text
        feature._next = 0
        feature.tick()
    kept = [one["text"] for one in feature._data().load()["entries"]]
    assert kept == ["https://a.example/x1", "سلام دنیا"]
    assert not clipboard_feature.looks_secret("an ordinary sentence with 2 numbers")


def test_text_actions_use_the_selection_then_the_clipboard(app, monkeypatch):
    asked = []
    monkeypatch.setattr(app._hub, "ask", lambda system, text: asked.append((system, text)) or "ok")
    app.held.update(clipboard="copied", selection="picked")
    result = app.feature("text", "run", {"action": "translate", "language": "English"})
    assert result == {"ok": True, "output": "ok"}
    assert asked[0][1] == "picked" and "into English" in asked[0][0]
    app.held["selection"] = ""
    app.feature("text", "run", {"action": "summarize"})
    assert asked[1][1] == "copied"
    app.feature("text", "add", {"name": "haiku", "task": "Make it a haiku."})
    own = app._hub.features["text"].custom().load()[0]["id"]
    app.feature("text", "run", {"action": own, "text": "x"})
    assert asked[2][0].startswith("Make it a haiku.")
    assert app.feature("text", "run", {"action": "task", "text": "buy bread"})["ok"]
    assert app.tasks()[0]["title"] == "buy bread"


def test_asking_the_model_before_it_is_ready_says_so(app):
    result = app.feature("text", "run", {"action": "summarize", "text": "x"})
    assert result == {"ok": False, "message": "MeMo is not ready yet."}


def test_the_model_gets_no_tools_when_it_only_reads(app):
    import asyncio

    seen = []

    async def complete(messages, tools):
        seen.append(tools)
        return {"content": " done "}

    app._llm = SimpleNamespace(complete=complete)
    assert asyncio.run(app._hub.complete("s", "t")) == "done"
    assert seen == [[]]
