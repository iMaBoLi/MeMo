import asyncio
from pathlib import Path

import pytest

from memo.core import undo
from memo.tools import files
from memo.tools.base import ToolError


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    monkeypatch.setattr(files, "protected_paths", list)
    monkeypatch.setattr(files, "send2trash", lambda path: Path(path).unlink())
    (tmp_path / "home").mkdir()
    return tmp_path / "home"


def run(tool, **args):
    return asyncio.run(tool(args))


def undo_last():
    return asyncio.run(files.undo_last())


def test_new_replaced_and_trashed_files_can_all_be_taken_back(home):
    note = home / "a.txt"
    run(files.write_file, path="a.txt", content="one")
    run(files.write_file, path="a.txt", content="two", overwrite=True)
    run(files.trash, path="a.txt")
    undo_last()
    assert note.read_text() == "two"
    undo_last()
    assert note.read_text() == "one"
    undo_last()
    assert not note.exists()
    with pytest.raises(ToolError):
        undo_last()


def test_later_edits_by_the_user_are_never_overwritten(home):
    run(files.write_file, path="a.txt", content="mine")
    (home / "a.txt").write_text("edited by hand")
    with pytest.raises(ToolError, match="changed since"):
        undo_last()
    assert (home / "a.txt").read_text() == "edited by hand"


def test_only_the_newest_copies_are_kept(home, monkeypatch):
    monkeypatch.setattr(undo, "KEPT", 3)
    for number in range(5):
        run(files.write_file, path="a.txt", content=str(number), overwrite=True)
    assert len(files.journal().entries()) == 3
    folder = files.data_folder() / "data" / "undo"
    assert len(list(folder.glob("*.bak"))) == 3


def test_the_window_lists_and_undoes_changes(home):
    from memo.controller import Controller

    run(files.write_file, path="a.txt", content="x")
    app = Controller()
    change = app.changes()[0]
    assert change["kind"] == "created"
    assert app.undo(change["id"]) == {"ok": True, "text": "Removed a.txt."}
    assert app.undo(change["id"])["ok"] is False
