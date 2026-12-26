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
