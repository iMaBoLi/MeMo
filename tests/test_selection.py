import sys

import pytest
from PIL import Image

from memo.controller import Controller
from memo.features import region as region_feature
from memo.system import clipboard, pointer


@pytest.fixture
def app(monkeypatch):
    held = {"clipboard": "", "selection": "old"}
    monkeypatch.setattr(clipboard, "read",
                        lambda selection=False: held["selection" if selection else "clipboard"])
    monkeypatch.setattr(clipboard, "write", lambda text: held.update(clipboard=text))
    monkeypatch.setattr(pointer, "position", lambda: (500, 300))
    found = Controller()
    found.held = held
    return found


@pytest.mark.skipif(sys.platform != "linux", reason="the selection is read on Linux")
def test_a_new_selection_brings_the_toolbar(app, monkeypatch):
    feature = app._hub.features["selection"]
    feature.look()
    assert feature.windows() == {}  # off until asked for
    feature.run("save", {"on": True, "language": "English", "use-summarize": True,
                         "use-note": True})
    feature.look()
    assert feature.windows() == {}  # what was already selected is not news
    app.held["selection"] = "a long report"
    feature.look()
    assert feature.windows()["selection"]["y"] == 318
    assert [key for key, _ in feature.window_view("selection")["actions"]] == ["summarize", "note"]
    monkeypatch.setattr(app._hub, "ask", lambda system, text: f"short: {text}")
    feature.window_act("selection", "run", "summarize")
    assert feature.window_view("selection")["result"] == "short: a long report"
    feature.window_act("selection", "copy")
    assert app.held["clipboard"] == "short: a long report"
    feature.window_act("selection", "run", "note")
    assert feature.windows() == {}
    assert "a long report" in (app._hub.data_dir / "data" / "notes.txt").read_text("utf-8")


def test_a_marked_part_is_cropped_asked_about_and_kept(app, monkeypatch):
    feature = app._hub.features["region"]
    screen = {"left": 0, "top": 0, "width": 200, "height": 100}
    monkeypatch.setattr(region_feature, "grab",
                        lambda monitor: (Image.new("RGB", (200, 100), "red"), screen))
    monkeypatch.setattr(region_feature, "under_pointer", lambda: 0)
    feature.capture()
    assert feature.windows()["region"]["solid"]
    with pytest.raises(Exception, match="Mark a part"):
        feature.select("0.5,0.5,0.5,0.5")
    feature.window_act("region", "select", "0.75,0.5,0.25,0.1")
    assert feature.picked.size == (100, 40) and list(feature.windows()) == ["regionask"]
    asked = []
    monkeypatch.setattr(app._hub, "look", lambda q, url: asked.append((q, url)) or "a button")
    feature.window_act("regionask", "elements")
    assert feature.answer == "a button" and asked[0][1].startswith("data:image/png")
    feature.window_act("regionask", "keep", "price")
    feature.window_act("regionask", "hide")
    assert feature.windows() == {}
    feature.run("use", {"name": "price"})
    assert feature.picked.size == (100, 40)
