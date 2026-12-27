from memo.settings import migration


def test_a_fresh_installation_is_marked_as_current(tmp_path):
    assert migration.run(tmp_path) == migration.CURRENT
    assert migration.version_of(tmp_path) == migration.CURRENT


def test_old_settings_are_copied_before_they_change(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.json").write_text("{}", encoding="utf-8")
    migration.run(tmp_path)
    assert list((tmp_path / "data" / "backups").glob("*.zip"))
