from memo import setup
from memo.api.auth import DeviceStore
from memo.config import load_settings


def test_write_env_keeps_other_lines(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# note\nLLM_API_KEY=\nMEMO_PORT=9000\n")
    setup.write_env(env, {"LLM_API_KEY": "k", "LLM_MODEL": "m"})
    assert env.read_text() == "# note\nLLM_API_KEY=k\nMEMO_PORT=9000\nLLM_MODEL=m\n"


def test_pair_shows_home_network_link(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(setup, "lan_addresses", lambda: ["192.168.1.10"])
    store = DeviceStore(tmp_path / "devices.json")
    setup.pair(load_settings(), store, "phone")
    output = capsys.readouterr().out
    token = output.split("https://192.168.1.10:8000/#token=")[1].split()[0]
    assert store.verify(token) == "phone"


def test_qr_is_shown_until_a_phone_connects(tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(setup, "pair", lambda settings, store, name: shown.append(store.pair(name)))
    monkeypatch.setattr(setup, "prepare_local", lambda settings: None)
    store = DeviceStore(tmp_path / "devices.json")
    setup.run_setup(store)
    setup.run_setup(store)  # never connected, for example the window was closed
    assert len(shown) == 2
    store.mark_connected("phone")
    setup.run_setup(store)
    assert len(shown) == 2


def test_several_keys_are_saved(tmp_path, monkeypatch):
    answers = iter(["one", "bad", "two", "one", ""])
    monkeypatch.setattr(setup.getpass, "getpass", lambda prompt: next(answers))
    monkeypatch.setattr(setup, "check_key", lambda url, key: "no" if key == "bad" else None)
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setenv("LLM_API_KEY", "")
    setup.ask_api_keys(load_settings())
    assert (tmp_path / ".env").read_text() == "LLM_API_KEY=one,two\n"


def test_local_models_are_the_default(monkeypatch):
    monkeypatch.delenv("MEMO_AI", raising=False)
    monkeypatch.setenv("LLM_MODEL", "gemini-helium")  # left over from the online setup
    settings = load_settings()
    assert settings.local
    assert not settings.llm_base_url  # set when the local engine starts
    assert settings.llm_model == "memo-assistant"
