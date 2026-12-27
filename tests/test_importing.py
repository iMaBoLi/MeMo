import pytest

from memo.ai import custom_models, importing, models


@pytest.fixture
def catalog(monkeypatch):
    def model(id, files):
        return models.Model(id, "llm", id, f"x/{id}", "r", files, 4, "")

    entries = {
        "a": model("a", (("weights.gguf", 40), ("vocab.json", 5))),
        "b": model("b", (("other.gguf", 60), ("vocab.json", 5))),
    }
    monkeypatch.setattr(importing, "CATALOG", entries)
    monkeypatch.setattr(custom_models, "CATALOG", entries)
    monkeypatch.setattr(custom_models, "BUILT_IN", frozenset(entries))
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


def test_another_conversion_is_accepted(tmp_path, catalog, monkeypatch):
    monkeypatch.setattr(importing, "OTHER_SIZES", {"weights.gguf": 39})
    (tmp_path / "weights.gguf").write_bytes(b"w" * 39)
    found = importing.find([tmp_path / "weights.gguf"], tmp_path / "data")
    assert [item.model.id for item in found] == ["a"]


def test_says_why_nothing_was_added(tmp_path, catalog):
    data = tmp_path / "data"
    source = tmp_path / "weights.gguf"
    source.write_bytes(b"w" * 38)
    assert "No usable model" in importing.why_nothing([source], data)
    source.write_bytes(b"w" * 40)
    importing.install(importing.find([source], data)[0], data, lambda _: None)
    assert importing.why_nothing([source], data) == "a is already in MeMo."
    source.unlink()
    assert "No usable model" in importing.why_nothing([tmp_path / "none"], data)


def gguf(path, architecture, padding):
    def text(value):
        return len(value).to_bytes(8, "little") + value.encode()

    header = b"GGUF" + (3).to_bytes(4, "little") + bytes(8) + (1).to_bytes(8, "little")
    kind = (8).to_bytes(4, "little")
    path.write_bytes(header + text("general.architecture") + kind + text(architecture)
                     + bytes(padding))


def test_any_command_model_can_be_added(tmp_path, catalog):
    folder, data = tmp_path / "downloads", tmp_path / "data"
    folder.mkdir()
    gguf(folder / "Other-9B-Q4_K_M.gguf", "qwen35", 20)
    gguf(folder / "mmproj-Other-9B-f16.gguf", "clip", 8)
    gguf(folder / "speech.gguf", "whisper", 30)
    (folder / "broken.gguf").write_bytes(b"not a model")

    found = importing.find([folder / "Other-9B-Q4_K_M.gguf"], data)  # the mmproj is beside it
    assert [item.model.id for item in found] == ["custom:local/Other-9B-Q4_K_M"]
    assert [name for _, name in found[0].files] == [
        "Other-9B-Q4_K_M.gguf", "mmproj-Other-9B-f16.gguf"]
    assert found[0].model.id not in importing.CATALOG  # not listed until it is brought in

    listed = tmp_path / "custom.json"
    found = importing.find([folder], data)
    assert len(found) == 1
    importing.install(found[0], data, lambda _: None)
    custom_models.remember(listed, found[0].entry)
    model = importing.CATALOG[found[0].model.id]
    assert model.kind == "llm" and not model.missing(data)
    assert importing.find([folder], data) == []
    assert "already in MeMo" in importing.why_nothing([folder], data)
