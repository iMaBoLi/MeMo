import pytest


@pytest.fixture(autouse=True)
def own_data_folder(tmp_path_factory, monkeypatch):
    """No test writes into the real data folder. A test may still choose its own."""
    monkeypatch.setenv("MEMO_DATA_DIR", str(tmp_path_factory.mktemp("data")))
