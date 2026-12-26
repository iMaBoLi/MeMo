import pytest

from memo.ai import importing, models


@pytest.fixture
def catalog(monkeypatch):
    def model(id, files):
        return models.Model(id, "llm", id, f"x/{id}", "r", files, 4, "")

    entries = {
        "a": model("a", (("weights.gguf", 40), ("vocab.json", 5))),
        "b": model("b", (("other.gguf", 60), ("vocab.json", 5))),
    }
    monkeypatch.setattr(importing, "CATALOG", entries)
    monkeypatch.setattr(importing, "LARGE", 10)
    return entries


def test_files_are_matched_and_brought_in(tmp_path, catalog):
    downloads = tmp_path / "downloads" / "deep"
    downloads.mkdir(parents=True)
    (downloads / "renamed.gguf").write_bytes(b"w" * 40)
    (downloads / "vocab.json").write_bytes(b"v" * 5)
    (downloads / "unrelated.gguf").write_bytes(b"u" * 41)
    data = tmp_path / "data"

    found = importing.find([tmp_path / "downloads"], data)
    assert [item.model.id for item in found] == ["a"]  # not "b": its weights are absent
    counted = []
    importing.install(found[0], data, counted.append)
    assert not catalog["a"].missing(data)
    assert sum(counted) == 45
    assert (downloads / "renamed.gguf").exists()
    assert importing.find([tmp_path / "downloads"], data) == []


def test_small_files_need_the_right_name(tmp_path, catalog):
    (tmp_path / "w.gguf").write_bytes(b"w" * 40)
    (tmp_path / "wrong.json").write_bytes(b"v" * 5)
    found = importing.find([tmp_path / "w.gguf", tmp_path / "wrong.json"], tmp_path / "data")
    assert [name for _, name in found[0].files] == ["weights.gguf"]
