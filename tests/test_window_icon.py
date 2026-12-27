from memo import __main__


def test_windows_gets_an_ico_window_icon(monkeypatch):
    monkeypatch.setattr(__main__.sys, "platform", "win32")
    icon = __main__.Path(__main__.window_icon(__main__.UI))
    assert icon.suffix == ".ico" and icon.read_bytes()[:4] == b"\x00\x00\x01\x00"
