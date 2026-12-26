import build_exe


def test_rebuilding_keeps_what_the_user_has(tmp_path):
    built, target = tmp_path / "built", tmp_path / "MeMo"
    (built / "_internal").mkdir(parents=True)
    (built / "_internal" / "new").write_text("")
    (built / build_exe.PROGRAM).write_text("new")
    (target / "_internal").mkdir(parents=True)
    (target / "_internal" / "old").write_text("")
    (target / "models").mkdir()
    build_exe.install(built, target)
    assert [p.name for p in (target / "_internal").iterdir()] == ["new"]
    assert (target / "models").is_dir() and (target / build_exe.PROGRAM).read_text() == "new"


def test_self_test_runs_without_a_desktop_and_as_root(monkeypatch):
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(build_exe.os, "geteuid", lambda: 0, raising=False)
    env = build_exe.check_environment("linux")
    assert env["QT_QPA_PLATFORM"] == "offscreen" and env["QTWEBENGINE_DISABLE_SANDBOX"] == "1"
    monkeypatch.setenv("DISPLAY", ":0")
    monkeypatch.setattr(build_exe.os, "geteuid", lambda: 1000, raising=False)
    env = build_exe.check_environment("linux")
    assert "QT_QPA_PLATFORM" not in env and "QTWEBENGINE_DISABLE_SANDBOX" not in env
