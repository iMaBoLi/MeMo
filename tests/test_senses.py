import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import wave

import pytest

from memo.controller import Controller
from memo.features import meeting, notices, smartfiles, translate
from memo.features.base import FeatureError
from memo.system import elements
from memo.tools import risk
from memo.tools.base import Risk
from memo.voice.speech import tidy


def test_more_destructive_commands_are_recognised():
    for command in ("git push --force", "git reset --hard", "vssadmin delete shadows",
                    "net user x /add", "chmod -R 777 /"):
        assert risk.typing(command, "notepad\nx")[0] == Risk.HIGH, command
    assert risk.typing("git status", "notepad\nx")[0] == Risk.LOW
    assert risk.click("ok", "mmc\nWindows Firewall")[0] == Risk.HIGH


def test_persian_letters_are_tidied_but_arabic_is_left():
    assert tidy("مي‌خواهم فايل را باز کنی") == "می‌خواهم فایل را باز کنی"
    assert tidy("مرحبا يا صديقي") == "مرحبا يا صديقي"


def test_files_are_found_by_related_words(monkeypatch, tmp_path):
    (tmp_path / "a.txt").write_text("invoice for the electricity قبض برق")
    (tmp_path / "b.txt").write_text("a poem")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))  # what Windows reads
    terms = smartfiles.terms_of('Here: ["invoice", "قبض"]', "power bill")
    assert [p.name for _, p in smartfiles.rank(terms, tmp_path)] == ["a.txt"]
    app = Controller()
    monkeypatch.setattr(app._hub, "ask", lambda system, text: "short")
    assert app.feature("smartfiles", "summary", {"path": str(tmp_path / "b.txt")})["output"] == \
        "short"


def test_a_meeting_becomes_text_summary_and_tasks(tmp_path):
    path = tmp_path / "m.wav"
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(meeting.RATE)
        file.writeframes(b"\0\0" * meeting.RATE * 70)
    app = Controller()
    feature = app._hub.features["meetings"]
    key = feature.add("plan", path)
    said = []

    async def transcribe(piece, language):
        said.append(piece)
        return f"part {len(said)}"

    async def complete(system, text):
        return 'We agreed.\nTASKS: ["send the file"]'

    asyncio.run(feature.process(key, transcribe, complete, "English"))
    assert app.feature("meetings", "show", {"id": key})["output"] == \
        "[00:00] part 1\n[00:30] part 2\n[01:00] part 3"
    app.feature("meetings", "tasks", {"id": key})
    assert app.tasks()[0]["title"] == "send the file"
    assert app.feature("meetings", "record", {"agreed": False})["ok"] is False
    app.feature("meetings", "delete", {"id": key})
    assert path.exists()  # not MeMo's recording, so it stays


def test_language_is_told_by_its_letters():
    assert translate.detect("چطوری") == "Persian"
    assert translate.detect("hello") == "English"
    assert translate.detect("Straße") == "German"


def test_notifications_are_parsed_and_sorted():
    lines = ["method call ... member=Notify\n", '   string "Telegram"\n', "   uint32 0\n",
             '   string ""\n', '   string "Ali"\n', '   string "salam"\n']
    assert list(notices.parse(lines)) == [("Telegram", "Ali", "salam")]
    assert notices.category("Telegram", "Ali") == "Messages"
    assert notices.category("x", "your login code") == "Security"


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("dbus-daemon")
                    or not shutil.which("dbus-send"), reason="needs a session bus")
def test_real_notifications_are_read(monkeypatch):
    bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"],
                           stdout=subprocess.PIPE, text=True)
    feature = Controller()._hub.features["notices"]
    try:
        monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", bus.stdout.readline().strip())
        feature.start()
        time.sleep(1)
        # There is no notification service here, so the call fails after being seen.
        subprocess.run(
            ["dbus-send", "--session", "--dest=org.freedesktop.Notifications",
             "/org/freedesktop/Notifications", "org.freedesktop.Notifications.Notify",
             "string:Signal", "uint32:0", "string:", "string:hi", "string:there",
             "array:string:", "dict:string:string:", "int32:-1"],
            timeout=10, capture_output=True)
        for _ in range(50):
            if feature.found:
                break
            time.sleep(0.1)
        assert feature.found[0]["title"] == "hi" and feature.found[0]["kind"] == "Messages"
    finally:
        feature.close()
        bus.kill()


def test_elements_are_numbered_and_pressed(monkeypatch):
    calls = []

    def call(verb, title, number=0, value=""):
        calls.append((verb, number))
        return json.dumps([{"role": "button", "name": "Delete all"}]) if verb == "list" else ""

    monkeypatch.setattr(elements, "call", call)
    feature = Controller()._hub.features["appsense"]
    assert "1. button Delete all" in feature.read("Editor")
    assert feature._press_risk({"number": 1}) == Risk.HIGH
    assert "Done" in feature.act_on("press", 1)
    assert ("press", 1) in calls
    with pytest.raises(FeatureError):
        feature.act_on("press", 9)
    assert os.path.exists(elements.HELPER)


def test_a_reply_is_typed_only_with_permission(monkeypatch):
    app = Controller()
    feature = app._hub.features["notices"]
    monkeypatch.setattr(app._hub, "ask", lambda system, text: "on my way")
    monkeypatch.setattr(notices.clipboard, "write", lambda text: None)
    typed = []

    async def type_text(args):
        typed.append(args["text"])

    async def press_keys(args):
        typed.append(args["keys"])

    monkeypatch.setattr(notices.desktop, "type_text", type_text)
    monkeypatch.setattr(notices.desktop, "press_keys", press_keys)
    monkeypatch.setattr(notices.windows, "listed",
                        lambda: [{"id": 7, "title": "Ali - Telegram", "path": ""}])
    monkeypatch.setattr(notices.windows, "activate", lambda window: None)
    monkeypatch.setattr(notices.control, "active_window", lambda: "telegram\nali - telegram")
    monkeypatch.setattr(notices.time, "sleep", lambda seconds: None)

    app.feature("notices", "reply", {"app": "Telegram", "title": "Ali", "kind": "Messages"})
    assert app.feature("notices", "send", {"text": "on my way"})["ok"] is False and not typed
    sent = {"text": "on my way", "allowed": True, "enter": True}
    assert app.feature("notices", "send", sent)["ok"]
    assert typed == ["on my way", ["enter"]]

    # Nothing is typed when another window stays in front, or for sign-in notices.
    app.feature("notices", "reply", {"app": "Telegram", "title": "Ali", "kind": "Messages"})
    monkeypatch.setattr(notices.control, "active_window", lambda: "bank\nbank")
    assert app.feature("notices", "send", {"text": "x", "allowed": True})["ok"] is False
    feature.draft = {}
    app.feature("notices", "reply", {"app": "Telegram", "title": "code", "kind": "Security"})
    assert not feature.draft and len(typed) == 2
