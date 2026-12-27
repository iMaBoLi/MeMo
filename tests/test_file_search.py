import asyncio
import os
import time
import zipfile
from pathlib import Path

import pytest

from memo.tools import files
from memo.tools.base import ToolError


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(files, "protected_paths", list)
    (tmp_path / "Docs").mkdir()
    (tmp_path / "Docs" / "plan.txt").write_text("first\nبودجه پروژه زیاد است\n", encoding="utf-8")
    (tmp_path / "old.md").write_text("budget")
    os.utime(tmp_path / "old.md", (time.time() - 90 * 86400,) * 2)
    with zipfile.ZipFile(tmp_path / "Docs" / "letter.docx", "w") as made:
        made.writestr("word/document.xml", "<w:p><w:t>Budget &amp; costs</w:t></w:p>")
    (tmp_path / ".secret").write_text("budget")
    return tmp_path


def run(tool, **args):
    return asyncio.run(tool(args))


def test_names_can_be_filtered_by_type_age_and_folder():
    assert "old.md" in run(files.find_files, type="md")
    assert run(files.find_files, type=".md", days=7) == "No matching files."
    assert "old.md" not in run(files.find_files, query="l", folder="Docs")
    with pytest.raises(ToolError):
        run(files.find_files, query="  ")


def test_contents_are_searched_in_text_and_word_files_but_not_hidden_ones():
    found = run(files.find_files, contents=True, query="budget")
    assert "letter.docx (line 1): Budget & costs" in found
    assert "old.md" in found and ".secret" not in found
    assert "plan.txt (line 2)" in run(files.find_files, contents=True, query="بودجه")


def test_word_documents_can_be_read():
    assert run(files.read_file, path="Docs/letter.docx").strip() == "Budget & costs"


def test_searching_outside_the_home_folder_is_refused():
    with pytest.raises(ToolError):
        run(files.find_files, contents=True, query="x", folder="..")
