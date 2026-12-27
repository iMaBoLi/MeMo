import pytest

from memo.controller import Controller
from memo.system import overlays, windows


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(windows, "fullscreen_active", lambda: False)
    made = Controller()
    made._prefs["STATUS_BAR"] = "off"  # the status box is a window of its own, on by default
    return made


@pytest.fixture
def desktop(app):
    return app._hub.features["desktop"]


def test_nothing_is_on_the_desktop_until_asked_for(desktop):
    assert desktop.windows() == {}
    desktop.toggle("orb")
    assert list(desktop.windows()) == ["orb"]


def test_places_are_kept_within_limits(desktop):
    desktop.update("hud", on=True, width=5, height=5000, opacity=1, x="120")
    place = desktop.windows()["hud"]
    assert (place["width"], place["height"], place["opacity"], place["x"]) == (80, 900, 20, 120)
    assert desktop.run("place", {"name": "nothing", "on": True})["ok"] is False


def test_full_screen_programs_hide_everything(desktop, monkeypatch):
    desktop.toggle("orb")
    monkeypatch.setattr(windows, "fullscreen_active", lambda: True)
    assert desktop.windows() == {}
    desktop.change(hide_fullscreen=False)
    assert "orb" in desktop.windows()


def test_the_state_follows_what_the_assistant_does(app, desktop):
    for kind, data, state in [
        ("wake", {}, "listening"), ("busy", {}, "thinking"),
        ("action", {"tool": "open_app"}, "working"),
        ("confirm", {"id": "1", "tool": "power", "risk": "high"}, "waiting"),
        ("reply", {"text": "Opened."}, "success"), ("error", {"text": "No."}, "error"),
        ("stopped", {}, "idle"),
    ]:
        app._emit(kind, **data)
        assert desktop.state() == state, kind
    assert desktop.window_view("orb")["bubble"] == "No."


def test_a_critical_action_is_not_approved_from_the_orb(app, desktop, monkeypatch):
    answers, shown = [], []
    monkeypatch.setattr(app, "answer", lambda *a: answers.append(a))
    app.on_attention = lambda: shown.append(True)
    app._emit("confirm", id="7", tool="power", risk="high")
    desktop.window_act("orb", "approve")
    assert answers == [] and shown
    desktop.window_act("orb", "deny")
    assert answers == [("7", False)]


def test_widgets_show_and_change_real_data(app, desktop):
    desktop.window_act("notes", "note", "buy milk")
    assert "buy milk" in desktop.window_view("notes")["notes"][0]
    desktop.window_act("tasks", "task", "write report")
    task = desktop.window_view("tasks")["tasks"][0]
    assert task["title"] == "write report"
    desktop.window_act("tasks", "done", task["id"])
    assert desktop.window_view("tasks")["tasks"] == []
    system = desktop.window_view("system")["system"]
    assert 0 <= system["ram"] <= 100


def test_own_widgets(desktop):
    assert desktop.run("add", {"title": "x", "kind": "countdown", "content": "soon"})["ok"] is False
    assert desktop.run("add", {"title": "Trip", "kind": "countdown",
                               "content": "2999-01-01"})["ok"]
    name = desktop.settings()["custom"][0]["id"]
    assert desktop.window_view(name)["custom"]["days"] > 0 and name in desktop.windows()
    desktop.run("remove", {"id": name})
    assert desktop.windows() == {}


class FakeWindow:
    def __init__(self, **options):
        self.options, self.alive, self.size, self.at = options, True, None, None

    def destroy(self):
        self.alive = False

    def resize(self, width, height):
        self.size = (width, height)

    def move(self, x, y):
        self.at = (x, y)


class FakeWebview:
    def __init__(self):
        self.made = []

    def create_window(self, title, url, **options):
        self.made.append(FakeWindow(**options))
        return self.made[-1]


def test_windows_follow_the_settings(app, desktop):
    view = FakeWebview()
    manager = overlays.Overlays(app, view)
    desktop.toggle("orb")
    manager.sync()
    manager.sync()
    assert len(view.made) == 1 and view.made[0].options["on_top"]
    api = manager.open["orb"]
    api.expand(True)
    assert view.made[0].size == overlays.EXPANDED
    api.move(10, -5)
    api.dropped()
    assert (desktop.place("orb")["x"], desktop.place("orb")["y"]) == view.made[0].at
    assert api.view()["state"] == "idle"
    desktop.toggle("orb")
    manager.sync()
    assert not view.made[0].alive and not manager.active()
