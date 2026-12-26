import json

import pytest

from memo.settings import config, settings_file


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMO_DATA_DIR", str(tmp_path))
    return tmp_path


def test_the_file_lists_every_option_and_keeps_choices():
    config.write({"THEME": "light"})
    settings_file.complete()
    saved = config.read_saved()
    assert saved["THEME"] == "light" and saved["ALLOW_POWER"] == "normal"


def test_a_damaged_file_is_not_overwritten():
    config.settings_file().parent.mkdir(parents=True)
    config.settings_file().write_text("{oops")
    settings_file.complete()
    assert config.settings_file().read_text() == "{oops"


def test_export_leaves_out_keys_and_loads_back(data_dir):
    config.write({"THEME": "light", "LLM_API_KEY": "secret"})
    settings_file.export(data_dir / "copy.json")
    assert "secret" not in (data_dir / "copy.json").read_text()
    config.write({"THEME": "dark", "LLM_API_KEY": "secret"})
    settings_file.load(data_dir / "copy.json")
    assert config.read_saved()["THEME"] == "light"
    assert config.read_saved()["LLM_API_KEY"] == "secret"


def test_unknown_and_invalid_values_are_ignored(data_dir):
    source = data_dir / "x.json"
    source.write_text(json.dumps({"ALLOW_POWER": "always", "LLM_BASE_URL": "http://evil"}))
    with pytest.raises(settings_file.SettingsProblem):
        settings_file.load(source)
