from memo import setup
from memo.api.auth import DeviceStore
from memo.config import load_settings


def test_write_env_keeps_other_lines(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# note\nLLM_API_KEY=\nMEMO_PORT=9000\n")
    setup.write_env(env, {"LLM_API_KEY": "k", "LLM_MODEL": "m"})
    assert env.read_text() == "# note\nLLM_API_KEY=k\nMEMO_PORT=9000\nLLM_MODEL=m\n"


def test_pair_shows_tailnet_link(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(setup, "tailscale_address", lambda port: "https://pc.example.ts.net")
    store = DeviceStore(tmp_path / "devices.json")
    setup.pair(load_settings(), store, "phone")
    output = capsys.readouterr().out
    token = output.strip().rsplit("#token=", 1)[1]
    assert store.verify(token) == "phone"
